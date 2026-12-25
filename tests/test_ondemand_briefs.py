"""On-demand briefs: the build pipeline (fake model client, no API spend) and the v1.3 stream."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from caseprep.engines.v1_2_web_stream import stream_caseprep_packet_v1_2
from caseprep.schemas_v1_1_packet import sse_event
from caseprep.services import case_briefs, ondemand_briefs, ondemand_corpus

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = json.loads((ROOT / "data/caseprep/briefs/generated/carpal_tunnel_release.json").read_text())
BRIEF_JSON = json.dumps({"common": TEMPLATE["common"], "variants": TEMPLATE["variants"], "gaps": []})
CLEAN_GRADE = {"verdict": "ship", "scores": {k: 4 for k in ("accuracy", "safety", "completeness", "variants", "oral_board")},
               "issues": [], "missing_variants": [], "summary": "ok"}


def ident(kind="new_procedure", **over):
    out = {"kind": kind, "existing_slug": "", "display_name": "Below-Knee Amputation", "slug": "below_knee_amputation",
           "aliases": ["bka", "below knee amputation", "transtibial amputation"], "population": "adult",
           "topics": ["amputations"], "search_queries": ["transtibial amputation posterior flap technique"],
           "approach_ids": []}
    out.update(over)
    return out


class FakeClient:
    """Answers identify / write / grade calls in order, recording each request."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **params):
        self.calls.append(params)
        text = self.replies.pop(0)
        return SimpleNamespace(stop_reason="end_turn", usage=SimpleNamespace(input_tokens=1000, output_tokens=500),
                               content=[SimpleNamespace(type="text", text=text if isinstance(text, str) else json.dumps(text))])


class RuntimeDirTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"CASEPREP_RUNTIME_DIR": self.tmp.name, "ANTHROPIC_API_KEY": "test",
                                           "CASEPREP_ONDEMAND_DAILY_CAP_USD": "5.00"})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()


@unittest.skipUnless(ondemand_corpus.available(), "on-demand corpus not exported")
class BuildTests(RuntimeDirTest):
    def test_new_procedure_is_built_reviewed_and_served(self):
        topic = ondemand_corpus.topic_listing()[0]["key"]
        cli = FakeClient([ident(topics=[topic, "not-a-topic"]), BRIEF_JSON, CLEAN_GRADE])
        result = ondemand_briefs.build("BKA tomorrow", cli=cli)
        self.assertEqual(result["state"], "ready")
        self.assertEqual(result["slug"], "below_knee_amputation")
        brief = ondemand_briefs.load_brief("below_knee_amputation")
        self.assertEqual((brief["status"], brief["evidence_base"]), ("ai_brief", "ondemand"))
        self.assertTrue(any(r["kind"].startswith("book:") for r in brief["evidence"].values()))
        self.assertEqual(ondemand_briefs.load_board("below_knee_amputation")["topics"], [topic])
        # the writer sees book passages and board facts, and the on-demand evidence note
        write_msg = cli.calls[1]["messages"][0]["content"]
        self.assertIn("[book:rock]", write_msg)
        self.assertIn("B = textbook passages", write_msg)
        # curated loaders fall back to the runtime dir; label says built on demand
        served = case_briefs.load_brief("below_knee_amputation")
        self.assertIsNotNone(served)
        self.assertEqual(case_briefs.review_label(served), ondemand_briefs.REVIEW_LABEL)

    def test_grader_fixes_are_applied_then_regraded(self):
        moment = TEMPLATE["variants"][0]["critical_moments"][0]
        bad = {**CLEAN_GRADE, "verdict": "ship_after_fixes", "issues": [{
            "severity": "critical", "confidence": "high", "location": "variants[0].critical_moments[0]",
            "quote": moment["step"], "problem": "wrong", "fix": "Corrected step."}]}
        cli = FakeClient([ident(), BRIEF_JSON, bad, CLEAN_GRADE])
        result = ondemand_briefs.build("below knee amputation", cli=cli)
        self.assertEqual(result["state"], "ready")
        brief = ondemand_briefs.load_brief("below_knee_amputation")
        self.assertEqual(brief["variants"][0]["critical_moments"][0]["step"], "Corrected step.")
        self.assertEqual(len(brief["review"]["repair_rounds"]), 1)

    def test_medium_confidence_major_is_repaired_even_when_servable(self):
        line = TEMPLATE["common"]["must_know"][0]
        text = line["text"] if isinstance(line, dict) else line
        medium = {**CLEAN_GRADE, "verdict": "ship_after_fixes", "issues": [{
            "severity": "major", "confidence": "medium", "location": "common.must_know[0]",
            "quote": text, "problem": "overstated", "fix": "Nuanced line."}]}
        cli = FakeClient([ident(), BRIEF_JSON, medium, CLEAN_GRADE])
        self.assertEqual(ondemand_briefs.build("below knee amputation", cli=cli)["state"], "ready")
        brief = ondemand_briefs.load_brief("below_knee_amputation")
        got = brief["common"]["must_know"][0]
        self.assertEqual(got["text"] if isinstance(got, dict) else got, "Nuanced line.")
        self.assertEqual(len(cli.calls), 4)

    def test_brief_that_fails_review_is_kept_but_not_served(self):
        bad = {**CLEAN_GRADE, "verdict": "rework", "issues": []}
        cli = FakeClient([ident(), BRIEF_JSON, bad])
        result = ondemand_briefs.build("below knee amputation", cli=cli)
        self.assertEqual(result["state"], "failed")
        self.assertIsNone(ondemand_briefs.load_brief("below_knee_amputation"))
        self.assertEqual(ondemand_briefs.list_builds()[0]["status"], "needs_review")

    def test_existing_and_non_orthopaedic_prompts_spend_only_the_identify_call(self):
        cli = FakeClient([ident("existing_procedure", existing_slug="carpal_tunnel_release")])
        result = ondemand_briefs.build("ECTR", cli=cli)
        self.assertEqual((result["state"], result["existing_slug"]), ("existing", "carpal_tunnel_release"))
        cli = FakeClient([ident("not_an_orthopaedic_operation")])
        self.assertEqual(ondemand_briefs.build("lap chole", cli=cli)["state"], "rejected")
        self.assertEqual(len(cli.calls), 1)

    def test_known_procedure_from_another_region_is_not_offered(self):
        # Haiku says "Hand Tendon Transfer" for a foot case: neither offer it nor
        # build a brief under the hand name; stop after the identify call.
        cli = FakeClient([ident("existing_procedure", existing_slug="tendon_transfer_hand",
                                display_name="Hand Tendon Transfer", slug="hand_tendon_transfer")])
        result = ondemand_briefs.build("5th metatarsal base excision and peroneal tendon transfer", cli=cli)
        self.assertEqual(result["state"], "failed")
        self.assertNotIn("existing_slug", result)
        self.assertEqual(len(cli.calls), 1)

    def test_daily_cap_stops_before_the_expensive_calls(self):
        with patch.dict(os.environ, {"CASEPREP_ONDEMAND_DAILY_CAP_USD": "0.01"}):
            cli = FakeClient([ident(), BRIEF_JSON, CLEAN_GRADE])
            with self.assertRaises(ondemand_briefs._Capped):
                ondemand_briefs.build("below knee amputation", cli=cli)
            self.assertEqual(len(cli.calls), 0)
            self.assertEqual(ondemand_briefs.ensure("below knee amputation")["state"], "capped")

    def test_aliases_route_later_prompts_to_the_built_brief(self):
        cli = FakeClient([ident(), BRIEF_JSON, CLEAN_GRADE])
        ondemand_briefs._finish("bka", **ondemand_briefs.build("BKA", cli=cli))
        for prompt in ("BKA", "Transtibial amputation", "below knee amputation tomorrow"):
            self.assertEqual(ondemand_briefs.lookup(prompt)["state"], "ready", prompt)
        self.assertIsNone(ondemand_briefs.lookup("hip disarticulation for tumor"))

    def test_book_ids_are_stripped_from_resident_text(self):
        self.assertEqual(ondemand_briefs._strip_book_ids({"text": "Flap length 1.5x (B3, F2).", "cite": ["B3"]}),
                         {"text": "Flap length 1.5x.", "cite": ["B3"]})


def unresolved_upstream(prompt):
    async def upstream(*_args, **_kwargs):
        yield sse_event("meta", {"packet_id": "p1"})
        yield sse_event("header", {
            "case": {"requested_case": prompt, "canonical_slug": None, "canonical_name": None, "resolver_method": "none"},
            "header": {"display_name": prompt, "certified": False, "review_label": "Unreviewed"},
        })
        yield sse_event("section", {"section_id": "pimp_questions", "status": "complete", "source": "rag", "items": [
            {"id": "rag-1", "question": "Where do blocking screws go for distal tibia nails?", "answer": "x",
             "source": "rag", "source_ids": ["pp-1"], "generated": False}]})
        yield sse_event("done", {"pipeline_status": {}, "timing": {}, "warnings": ["Essentials synthesis was unavailable."]})
    return upstream


def decode(frame: bytes):
    lines = frame.decode().splitlines()
    name = next(line[6:].strip() for line in lines if line.startswith("event:"))
    return name, json.loads(next(line[5:].strip() for line in lines if line.startswith("data:")))


class StreamTests(unittest.IsolatedAsyncioTestCase):
    async def run_stream(self, prompt, states):
        seq = list(states)

        def nxt(_prompt):
            return seq.pop(0) if len(seq) > 1 else seq[0]

        brief = {**TEMPLATE, "slug": "below_knee_amputation", "evidence_base": "ondemand", "status": "ai_brief"}
        with patch("caseprep.engines.v1_2_web_stream.stream_caseprep_packet", unresolved_upstream(prompt)), \
                patch.object(ondemand_briefs, "enabled", lambda: True), \
                patch.object(ondemand_briefs, "ensure", nxt), patch.object(ondemand_briefs, "lookup", nxt), \
                patch("caseprep.engines.v1_2_web_stream.ONDEMAND_POLL_S", 0.0), \
                patch.object(case_briefs, "load_brief", lambda s: brief if s == "below_knee_amputation" else None), \
                patch.object(case_briefs, "load_board", lambda s: None):
            return [decode(f) async for f in stream_caseprep_packet_v1_2(prompt, openai_client=None, config=None,
                                                                        version="v1.3")]

    async def test_ready_brief_is_served_as_a_full_packet(self):
        events = await self.run_stream("BKA", [{"state": "building"}, {"state": "ready", "slug": "below_knee_amputation",
                                                                         "name": "Below-Knee Amputation"}])
        names = [n for n, _ in events]
        self.assertIn("progress", names)
        header = next(d for n, d in events if n == "header")
        self.assertEqual(header["case"]["canonical_slug"], "below_knee_amputation")
        self.assertEqual(header["header"]["review_label"], ondemand_briefs.REVIEW_LABEL)
        sections = {d["section_id"]: d for n, d in events if n == "section"}
        self.assertIn("case_brief", sections)
        self.assertIn("essentials", sections)
        self.assertTrue(sections["operative_flow"]["items"])
        questions = [i["question"] for i in sections["pimp_questions"]["items"]]
        self.assertFalse(any("blocking screws" in q for q in questions))  # off-topic live retrieval dropped
        done = next(d for n, d in events if n == "done")
        self.assertFalse(any("Essentials synthesis" in w for w in done["warnings"]))

    async def test_still_building_after_the_hold_asks_to_check_again(self):
        with patch("caseprep.engines.v1_2_web_stream.ONDEMAND_HOLD_S", 0.0):
            events = await self.run_stream("BKA", [{"state": "building"}])
        clar = next(d for n, d in events if n == "clarification")
        self.assertIn("Building case prep", clar["clarification_reason"])
        self.assertEqual(clar["options"], [{"label": "Check again", "prompt": "BKA"}])
        self.assertNotIn("header", [n for n, _ in events])

    async def test_existing_procedure_offers_its_name(self):
        events = await self.run_stream("ECTR", [{"state": "existing", "name": "Carpal Tunnel Release"}])
        clar = next(d for n, d in events if n == "clarification")
        self.assertEqual(clar["options"], [{"label": "Carpal Tunnel Release",
                                            "prompt": "ECTR; planned procedure: Carpal Tunnel Release"}])

    async def test_rejected_prompt_keeps_the_old_behaviour(self):
        events = await self.run_stream("help", [{"state": "rejected"}])
        clar = next(d for n, d in events if n == "clarification")
        self.assertIn("add the", clar["clarification_reason"])


if __name__ == "__main__":
    unittest.main()
