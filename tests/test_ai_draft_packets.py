from __future__ import annotations

import json
import os
import unittest
from unittest.mock import patch

from caseprep.engines.v1_2_web_stream import stream_caseprep_packet_v1_2
from caseprep.engines.v1_3_web_stream import stream_caseprep_packet_v1_3
from caseprep.schemas_v1_1_packet import sse_event
from caseprep.services import ai_draft_packets, case_briefs

SLUG = "bimalleolar_ankle_orif"
WEB_PROVENANCE = {"certified", "rag", "generated", "approach_library"}
WEB_CLAIM_SUPPORT = {"direct", "indirect", "unsupported"}
ESSENTIALS_KEYS = {"indications", "critical_portion", "postop_protocol", "citations", "verification"}


def decode(frame: bytes):
    lines = frame.decode().splitlines()
    name = next(line[6:].strip() for line in lines if line.startswith("event:"))
    data = json.loads(next(line[5:].strip() for line in lines if line.startswith("data:")))
    return name, data


def upstream_for(slug, *, certified=False, operative_flow=None):
    async def upstream(*_args, **_kwargs):
        yield sse_event("meta", {"packet_id": "p1"})
        yield sse_event("header", {
            "case": {"requested_case": slug, "canonical_slug": slug, "canonical_name": slug},
            "header": {"display_name": slug, "certified": certified, "review_label": "Unreviewed"},
        })
        yield sse_event("section", {"section_id": "pimp_questions", "status": "complete", "source": "rag", "items": [
            {"id": "rag-1", "question": "Live question?", "answer": "Live answer", "source": "rag",
             "source_ids": ["pp-1"], "generated": False},
        ]})
        if operative_flow:
            yield sse_event("section", {"section_id": "operative_flow", "status": "complete", "source": "curated",
                                        "items": operative_flow})
        yield sse_event("section", {"section_id": "sources", "status": "complete", "source": "mixed",
                                    "payload": {"sources": [{"source_id": "pp-1", "url": "", "title": "Q&A"}]}})
        yield sse_event("done", {"pipeline_status": {}, "timing": {}, "warnings": []})
    return upstream


async def run(slug, *, version="v1.3", **kwargs):
    with patch("caseprep.engines.v1_2_web_stream.stream_caseprep_packet", upstream_for(slug, **kwargs)):
        return [decode(f) async for f in stream_caseprep_packet_v1_2(slug, openai_client=None, config=None,
                                                                     version=version)]


def sections_of(events):
    return {data["section_id"]: data for name, data in events if name == "section"}


class AiDraftStreamTests(unittest.IsolatedAsyncioTestCase):
    """The legacy draft path, used when a procedure has no case brief (briefs off here)."""

    def setUp(self):
        env = patch("caseprep.services.case_briefs.load_brief", return_value=None)
        env.start()
        self.addCleanup(env.stop)

    async def test_uncertified_v13_packet_is_filled_and_labelled(self):
        events = await run(SLUG)
        header = next(data for name, data in events if name == "header")["header"]
        self.assertEqual(header["review_label"], ai_draft_packets.REVIEW_LABEL)
        sections = sections_of(events)
        for section_id in ("operative_flow", "anatomy", "decision_points", "postop", "essentials"):
            self.assertIn(section_id, sections)
        for section_id in ("operative_flow", "anatomy", "decision_points", "postop", "pimp_questions"):
            for entry in sections[section_id]["items"]:
                self.assertIn(entry["provenance"], WEB_PROVENANCE)
                self.assertIn(entry["claim_support"], WEB_CLAIM_SUPPORT)
                self.assertTrue(entry["question"] and entry["answer"])
        drafted = [e for e in sections["operative_flow"]["items"]]
        self.assertTrue(all(e["generated"] and e["provenance"] == "generated" for e in drafted))
        pimp = sections["pimp_questions"]["items"]
        self.assertTrue(pimp[0]["generated"])
        self.assertIn("Live question?", [e["question"] for e in pimp])
        self.assertLessEqual(len(pimp), case_briefs.PIMP_LIMIT)
        essentials = sections["essentials"]["payload"]
        self.assertTrue(ESSENTIALS_KEYS <= set(essentials))
        self.assertFalse(essentials["verification"]["passed"])
        source_ids = {s["source_id"] for s in sections["sources"]["payload"]["sources"]}
        self.assertIn("pp-1", source_ids)
        cited = {s for e in drafted for s in e["source_ids"]}
        self.assertTrue(cited <= source_ids)
        core = next(data for name, data in events if name == "core_done")
        self.assertEqual(core["quality_gate"], "limited")
        self.assertTrue(core["has_clinical_body"])

    async def test_live_grounded_section_is_not_replaced(self):
        live = [{"id": "c1", "question": "Exposure", "answer": "Curated exposure", "source": "curated",
                 "source_ids": ["c-1"], "generated": False}]
        sections = sections_of(await run(SLUG, operative_flow=live))
        self.assertEqual([e["id"] for e in sections["operative_flow"]["items"]], ["c1"])
        self.assertIn("anatomy", sections)

    async def test_certified_packet_and_v12_are_untouched(self):
        for kwargs in ({"certified": True}, {"version": "v1.2"}):
            with self.subTest(**kwargs):
                events = await run(SLUG, **kwargs)
                header = next(data for name, data in events if name == "header")["header"]
                self.assertNotEqual(header.get("review_label"), ai_draft_packets.REVIEW_LABEL)
                self.assertNotIn("anatomy", sections_of(events))

    async def test_kill_switch(self):
        ai_draft_packets._load.cache_clear()
        with patch.dict(os.environ, {"CASEPREP_AI_DRAFTS": "0"}):
            self.assertNotIn("anatomy", sections_of(await run(SLUG)))

    async def test_full_v13_stream_uses_draft_essentials(self):
        with patch("caseprep.engines.v1_1_web_stream.retrieve_case_qas", return_value=[]):
            events = [decode(f) async for f in stream_caseprep_packet_v1_3(
                "bimalleolar ankle fracture ORIF", openai_client=None, config=None)]
        sections = sections_of(events)
        self.assertEqual(sections["essentials"]["source"], "ai_draft")
        done = next(data for name, data in events if name == "done")
        self.assertNotIn("Essentials synthesis was unavailable.", done["warnings"])
        self.assertTrue(sections["operative_flow"]["items"])


class AiDraftDataTests(unittest.TestCase):
    def test_drafts_cover_only_uncertified_slugs_and_carry_no_excerpts(self):
        import procedure_registry as reg

        files = sorted(ai_draft_packets.DRAFT_DIR.glob("*.json"))
        self.assertTrue(files)
        uncertified = set(reg.ALL_SLUGS) - set(reg.CERTIFIED_SLUGS)
        for path in files:
            data = json.loads(path.read_text())
            with self.subTest(slug=path.stem):
                self.assertEqual(data["slug"], path.stem)
                self.assertIn(path.stem, uncertified)
                self.assertEqual(data["status"], "ai_draft")
                for source in data["sources"].values():
                    self.assertEqual(set(source), {"title", "url"})
                rows = [r for v in data["sections"].values() for r in v] + data["pimp_questions"] + data["must_know"]
                for row in rows:
                    for cid in row["citations"]:
                        self.assertTrue(cid == "K" or cid in data["sources"], cid)
                self.assertTrue(ai_draft_packets.draft_essentials(data))

    def test_hip_disarticulation_fix_applied(self):
        data = ai_draft_packets._load("hip_disarticulation")
        text = json.dumps(data)
        self.assertNotIn("control vessels before dividing", text)
        self.assertNotIn("gluteal vessel stumps", text)
        self.assertNotIn("LEAP", text)

    def test_unsafe_slug_rejected(self):
        self.assertIsNone(ai_draft_packets.load_draft("../secrets"))


if __name__ == "__main__":
    unittest.main()
