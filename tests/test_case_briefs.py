from __future__ import annotations

import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

from caseprep.engines.v1_2_web_stream import stream_caseprep_packet_v1_2
from caseprep.schemas_v1_1_packet import sse_event
from caseprep.services import case_briefs

SLUG = "tibial_plateau_fracture_orif"
WEB_PROVENANCE = {"certified", "rag", "generated", "approach_library"}
WEB_CLAIM_SUPPORT = {"direct", "indirect", "unsupported"}


def _item(text, cite=("D1",)):
    return {"text": text, "cite": list(cite)}


BRIEF = {
    "slug": SLUG, "status": "ai_brief", "generated_at": "2026-12-08T00:00:00Z",
    "evidence": {"D1": {"text": "Evidence line one.", "kind": "draft:key_steps", "source": ["Orthobullets"]},
                 "F1": {"text": "Board fact.", "kind": "board_fact", "source": ["Board fact: x"]}},
    "common": {
        "plan": "Restore alignment, then reduce and buttress each column.",
        "indication": [_item("Articular step-off over 2 mm.")],
        "setup": [_item("Supine on a radiolucent table.", ["K"])],
        "approach": {"name": "Anterolateral approach", "incision": _item("Hockey-stick over Gerdy's tubercle.", ["K"]),
                     "intervals": [_item("Elevate tibialis anterior.")], "exposure": [_item("Submeniscal arthrotomy.")]},
        "steps": [{"title": "Reduce", "text": "Elevate the depressed fragment.", "cite": ["D1"]}],
        "decisions": [{"title": "Medial plate?", "text": "Add one for a posteromedial fragment.", "cite": ["F1"]}],
        "danger": [{"structure": "Common peroneal nerve", "when": "Lateral dissection", "protect": "Stay anterior.", "cite": ["D1"]}],
        "postop": {"immobilization": "Hinged brace", "weight_bearing": "TTWB 10-12 weeks", "motion": "Early ROM",
                   "dvt": "Chemoprophylaxis", "follow_up": "2, 6, 12 weeks", "red_flags": ["Compartment syndrome"],
                   "ask_attending": ["TTWB 10 or 12 weeks?"], "cite": ["D1"]},
        "must_know": [_item("Schatzker IV is a knee dislocation equivalent.", ["F1"])],
        "oral_questions": [{"q": "What is the posteromedial interval?", "a": "Pes anserinus and medial gastrocnemius.", "cite": ["F1"]}],
    },
    "variants": [
        {"id": "lateral", "label": "Lateral split-depression (Schatzker I-III)", "your_case": "Lateral plateau.",
         "match_terms": ["lateral", "schatzker ii", "split depression"], "is_default": True, "plan": "Raft and buttress.",
         "approach_name": "", "approach_notes": [], "critical_moments": [
             {"step": "Tamp the depression up.", "check": "Tangential AP congruent.", "mistake": "Blind reduction.", "cite": ["D1"]}],
         "decisions": [], "danger": [], "weight_bearing": "", "postop_notes": []},
        {"id": "bicondylar", "label": "Bicondylar (Schatzker V-VI)", "your_case": "Both condyles.",
         "match_terms": ["bicondylar", "schatzker vi"], "is_default": False, "plan": "Dual plating.",
         "approach_name": "Dual incision", "approach_notes": [_item("Posteromedial first.")], "critical_moments": [
             {"step": "Fix posteromedial first.", "check": "Slope restored.", "mistake": "Medial malreduction.", "cite": ["D1"]}],
         "decisions": [], "danger": [], "weight_bearing": "NWB 6 weeks", "postop_notes": []},
    ],
    "gaps": [],
}
BOARD = {
    "slug": SLUG,
    "practice": [{"fact_id": "f1", "stem": "A 45-year-old has a bicondylar plateau fracture. Best treatment?",
                  "choices": ["Cast", "Dual plating", "Lateral plate only", "Ex-fix only"], "answer": 1,
                  "why": "Both columns need buttress.", "trap": 2, "trap_why": "Misses the medial fragment.", "tested": 4}],
    "guidance": [{"id": "cpg:x:1", "statement": "Moderate evidence supports X.", "strength": "moderate",
                  "guideline": "Example CPG", "year": 2024, "url": "https://example.org"}],
}


def decode(frame: bytes):
    lines = frame.decode().splitlines()
    name = next(line[6:].strip() for line in lines if line.startswith("event:"))
    return name, json.loads(next(line[5:].strip() for line in lines if line.startswith("data:")))


def upstream_for(slug, *, certified=False, approach=False):
    async def upstream(*_args, **_kwargs):
        yield sse_event("meta", {"packet_id": "p1"})
        yield sse_event("header", {
            "case": {"requested_case": slug, "canonical_slug": slug, "canonical_name": slug},
            "header": {"display_name": slug, "certified": certified, "review_label": "Unreviewed"},
        })
        yield sse_event("section", {"section_id": "anatomy", "status": "complete", "source": "rag", "items": [
            {"id": "a1", "question": "Live anatomy", "answer": "Live", "source": "rag", "source_ids": ["pp-1"], "generated": False}]})
        if approach:
            yield sse_event("section", {"section_id": "approach_safety", "status": "complete", "source": "approach_library",
                                        "items": [{"id": "s1", "question": "Structure at risk", "answer": "Reviewed nerve",
                                                   "source_ids": ["ap-1"], "generated": False}]})
        yield sse_event("section", {"section_id": "pimp_questions", "status": "complete", "source": "rag", "items": [
            {"id": "rag-1", "question": "What is the posteromedial interval used for?", "answer": "dup", "source": "rag",
             "source_ids": ["pp-1"], "generated": False},
            {"id": "rag-2", "question": "Live unique question about meniscus?", "answer": "Live", "source": "rag",
             "source_ids": ["pp-1"], "generated": False}]})
        yield sse_event("done", {"pipeline_status": {}, "timing": {}, "warnings": []})
    return upstream


async def run(prompt=SLUG, **kwargs):
    with patch("caseprep.engines.v1_2_web_stream.stream_caseprep_packet", upstream_for(SLUG, **kwargs)), \
            patch.object(case_briefs, "load_brief", lambda slug: BRIEF if slug == SLUG else None), \
            patch.object(case_briefs, "load_board", lambda slug: BOARD if slug == SLUG else None):
        return [decode(f) async for f in stream_caseprep_packet_v1_2(prompt, openai_client=None, config=None, version="v1.3")]


def sections_of(events):
    return {data["section_id"]: data for name, data in events if name == "section"}


class VariantTests(unittest.TestCase):
    def test_prompt_picks_variant_with_word_boundaries(self):
        self.assertEqual(case_briefs.pick_variant(BRIEF, "bicondylar tibial plateau ORIF")[0]["id"], "bicondylar")
        self.assertEqual(case_briefs.pick_variant(BRIEF, "Schatzker VI plateau")[0]["id"], "bicondylar")
        variant, matched = case_briefs.pick_variant(BRIEF, "Schatzker III plateau")
        self.assertEqual((variant["id"], matched), ("lateral", False))  # "schatzker ii" must not match "iii"

    def test_default_variant_and_note(self):
        variant, matched = case_briefs.pick_variant(BRIEF, "tibial plateau ORIF")
        self.assertEqual((variant["id"], matched), ("lateral", False))
        note = case_briefs.other_variant_note(BRIEF, variant, matched)
        self.assertIn("Bicondylar", note)
        self.assertIn("'bicondylar'", note)

    def test_procedure_name_terms_do_not_outscore_the_named_variant(self):
        brief = {"slug": "carpal_tunnel_release", "variants": [
            {"id": "open", "is_default": True, "approach_name": "", "match_terms": ["open", "carpal tunnel"]},
            {"id": "endo", "is_default": False, "approach_name": "", "match_terms": ["endoscopic"]},
        ]}
        self.assertEqual(case_briefs.pick_variant(brief, "Endoscopic carpal tunnel release")[0]["id"], "endo")
        self.assertEqual(case_briefs.pick_variant(brief, "Open carpal tunnel release")[0]["id"], "open")
        self.assertEqual(case_briefs.pick_variant(brief, "carpal tunnel release"), (brief["variants"][0], False))

    def test_selected_approach_overrides_a_contradicting_default(self):
        brief = {"slug": "trimalleolar_ankle_orif", "variants": [
            {"id": "prone", "is_default": True, "approach_name": "Posterolateral approach (prone)", "match_terms": ["prone"]},
            {"id": "pm", "is_default": False, "approach_name": "Posteromedial approach plus separate lateral fibular approach",
             "match_terms": ["haraguchi 2"]},
            {"id": "supine", "is_default": False, "approach_name": "Lateral approach to fibula (supine) plus medial approach",
             "match_terms": ["supine"]},
        ]}
        prompt = "Trimalleolar ORIF using the Lateral approach to the fibula and lateral malleolus"
        variant, matched = case_briefs.pick_variant(brief, prompt, "Lateral approach to the fibula and lateral malleolus")
        self.assertEqual((variant["id"], matched), ("supine", True))
        # An approach the default agrees with keeps the default.
        variant, matched = case_briefs.pick_variant(brief, "Trimalleolar ORIF", "Posterolateral approach to the distal tibia")
        self.assertEqual((variant["id"], matched), ("prone", False))
        # A default with no named approach is never overridden.
        self.assertEqual(case_briefs.pick_variant(BRIEF, "tibial plateau ORIF", "Dual incision")[0]["id"], "lateral")

    def test_near_duplicate_questions(self):
        seen = [case_briefs._norm("What is the posteromedial interval?")]
        self.assertTrue(case_briefs.near_duplicate("What's the posteromedial interval used for?", seen))
        self.assertFalse(case_briefs.near_duplicate("How do you repair the meniscus?", seen))


class BriefStreamTests(unittest.IsolatedAsyncioTestCase):
    async def test_uncertified_packet_is_brief_first(self):
        events = await run("bicondylar tibial plateau ORIF")
        names = [(n, d.get("section_id")) for n, d in events]
        header_at = next(i for i, (n, _) in enumerate(names) if n == "header")
        self.assertEqual(names[header_at + 1], ("section", "case_brief"))
        header = next(d for n, d in events if n == "header")["header"]
        self.assertEqual(header["review_label"], case_briefs.REVIEW_LABEL)
        self.assertEqual(header["case_variant"], "Bicondylar (Schatzker V-VI)")
        sections = sections_of(events)
        brief = sections["case_brief"]["payload"]
        self.assertEqual(brief["selected_variant_id"], "bicondylar")
        self.assertEqual(set(brief["evidence"]), {"D1", "F1"})
        self.assertEqual(brief["practice"][0]["answer"], 1)
        # The brief owns the clinical body: the live anatomy section is not sent over it.
        self.assertEqual(sections["anatomy"]["source"], "ai_brief")
        self.assertEqual(sections["anatomy"]["items"][0]["question"], "Common peroneal nerve")
        self.assertIn("Critical moments: Bicondylar", sections["essentials"]["payload"]["critical_portion"]["name"])
        self.assertEqual(sections["essentials"]["payload"]["postop_protocol"]["weight_bearing"], "NWB 6 weeks")
        # No approach was served, so the brief fills the Approach tab.
        self.assertEqual(sections["approach_quick_brief"]["items"][0]["answer"], "Dual incision")
        self.assertTrue(sections["approach_safety"]["items"])
        # Questions: brief oral first, near-duplicate live dropped, unique live kept, practice last.
        pimp = [entry["question"] for entry in sections["pimp_questions"]["items"]]
        self.assertEqual(pimp[0], "What is the posteromedial interval?")
        self.assertNotIn("What is the posteromedial interval used for?", pimp)
        self.assertIn("Live unique question about meniscus?", pimp)
        self.assertTrue(pimp[-1].startswith("A 45-year-old") and "B. Dual plating" in pimp[-1])
        self.assertEqual(sections["evidence"]["items"][0]["question"], "AAOS Example CPG (2024)")
        source_ids = {row["source_id"] for row in sections["sources"]["payload"]["sources"]}
        self.assertIn(f"aibrief:{SLUG}:D1", source_ids)
        self.assertIn(f"board:{SLUG}:cpg:x:1", source_ids)
        for section in sections.values():
            for entry in section.get("items") or []:
                self.assertIn(entry["provenance"], WEB_PROVENANCE)
                self.assertIn(entry["claim_support"], WEB_CLAIM_SUPPORT)

    async def test_certified_packet_keeps_reviewed_content(self):
        sections = sections_of(await run(certified=True, approach=True))
        self.assertEqual(sections["anatomy"]["source"], "rag")
        self.assertEqual(sections["approach_safety"]["source"], "approach_library")
        self.assertNotIn("approach_quick_brief", sections)
        pimp = sections["pimp_questions"]["items"]
        self.assertFalse(any(entry.get("source") == "ai_brief" for entry in pimp))
        self.assertEqual(pimp[-1]["category"], "practice_question")
        self.assertIn("case_brief", sections)

    async def test_kill_switch(self):
        with patch.dict(os.environ, {"CASEPREP_BRIEFS": "0"}), \
                patch("caseprep.engines.v1_2_web_stream.stream_caseprep_packet", upstream_for(SLUG)):
            events = [decode(f) async for f in stream_caseprep_packet_v1_2(SLUG, openai_client=None, config=None, version="v1.3")]
        self.assertNotIn("case_brief", sections_of(events))


class BriefDataTests(unittest.TestCase):
    def test_generated_briefs_are_well_formed(self):
        root = Path(case_briefs.BRIEF_DIR)
        files = sorted(root.glob("*.json"))
        self.assertTrue(files)
        for path in files:
            with self.subTest(slug=path.stem):
                data = json.loads(path.read_text())
                self.assertEqual(data["slug"], path.stem)
                self.assertIn(data["status"], {"ai_brief", "needs_review", "human_reviewed"})
                variants = data["variants"]
                self.assertTrue(1 <= len(variants) <= 5)
                self.assertEqual(sum(1 for v in variants if v["is_default"]), 1)
                self.assertTrue(all(v["critical_moments"] for v in variants))
                known = set(data["evidence"]) | {"K"}
                unknown = case_briefs._cited([data["common"], variants], set()) - known
                self.assertFalse(unknown, f"citations to missing evidence: {sorted(unknown)[:5]}")

    def test_board_content_covers_every_procedure(self):
        from procedure_registry import ALL_SLUGS
        for slug in ALL_SLUGS:
            with self.subTest(slug=slug):
                board = json.loads((Path(case_briefs.BOARD_DIR) / f"{slug}.json").read_text())
                self.assertTrue(board["practice"])
                for rep in board["practice"]:
                    self.assertTrue(0 <= rep["answer"] < len(rep["choices"]))


if __name__ == "__main__":
    unittest.main()
