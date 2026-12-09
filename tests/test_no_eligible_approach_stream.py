"""A procedure with no eligible approach must still get a packet, not a dead end.

Live bug (2026-12-08): "Lateral tibia plateau" resolved to tibial_plateau_fracture_orif,
whose only approach mappings are legacy_review_required. In approved_graph mode the
stream answered with a clarification carrying zero options, so iOS showed an empty
"Approach details unavailable" page with nothing to pick and no packet.
"""
from __future__ import annotations

import dataclasses
import json
import unittest
from unittest.mock import patch

from caseprep.config import CasePrepConfig
from caseprep.engines.v1_3_web_stream import stream_caseprep_packet_v1_3

PLATEAU = "tibial_plateau_fracture_orif"


def decode(frame: bytes):
    lines = frame.decode().splitlines()
    name = next(line[6:].strip() for line in lines if line.startswith("event:"))
    data = json.loads(next(line[5:].strip() for line in lines if line.startswith("data:")))
    return name, data


def _row(approach_id: str, name: str, mapping_status: str):
    return {
        "approach_id": approach_id,
        "content_hash": "0" * 64,
        "packet": {"approach_id": approach_id, "name": name, "aliases": []},
        "mappings": [{"mapping_status": mapping_status, "condition": ""}],
    }


class _FakeGraph:
    def __init__(self, response):
        self.response = response

    async def fetch(self, procedure_slug, approach_id=None):
        return {**self.response, "procedure_slug": procedure_slug, "duration_ms": 1}


async def _stream(prompt, slug, graph_response):
    resolved = {
        "procedure_slug": slug,
        "canonical_display_name": "Tibial Plateau Fracture ORIF",
        "match_method": "exact",
        "confidence": 1.0,
        "requires_clarification": False,
    }
    cfg = dataclasses.replace(CasePrepConfig.from_env(), approach_provider_mode="approved_graph",
                              approach_graph_pilot_procedures="")
    with patch(
        "caseprep.engines.v1_1_web_stream.procedure_resolver.resolve_procedure_safe", return_value=resolved,
    ), patch(
        "caseprep.engines.v1_1_web_stream.ai_fallback.refine_prompt",
        return_value={"search_text": prompt, "procedures": [slug]},
    ), patch(
        "caseprep.engines.v1_1_web_stream.retrieve_case_qas", return_value=[],
    ), patch(
        "caseprep.services.approach_graph_provider.get_graph_provider", return_value=_FakeGraph(graph_response),
    ), patch(
        "caseprep.services.essentials_v1_3.generate_essentials",
        return_value={"payload": None, "duration_ms": 1, "status": "failed"},
    ):
        return [decode(f) async for f in stream_caseprep_packet_v1_3(prompt, openai_client=None, config=cfg)]


class NoEligibleApproachStreamTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_eligible_approach_builds_packet_instead_of_empty_clarification(self):
        graph = {"status": "available", "candidates": [
            _row("approach_lower_ext_knee_lateral", "Lateral approach to the knee", "legacy_review_required"),
        ]}
        events = await _stream("Lateral tibia plateau", PLATEAU, graph)
        names = [name for name, _ in events]
        self.assertNotIn("clarification", names)
        self.assertIn("header", names)
        self.assertEqual(names[-1], "done")
        sections = {data["section_id"]: data for name, data in events if name == "section"}
        # The AI draft fills the packet body for this uncertified procedure.
        self.assertTrue(sections.get("pimp_questions", {}).get("items"))

    async def test_graph_with_no_candidates_also_builds_packet(self):
        events = await _stream("tibial plateau ORIF", PLATEAU, {"status": "available", "candidates": []})
        names = [name for name, _ in events]
        self.assertNotIn("clarification", names)
        self.assertIn("header", names)

    async def test_eligible_options_still_ask_the_user_to_choose(self):
        graph = {"status": "available", "candidates": [
            _row("tibia_infrapatellar_nail_entry", "Infrapatellar tibial nail entry approach", "authored_packet"),
            _row("tibial_shaft_lateral_parapatellar_nail", "Semi-extended lateral parapatellar approach",
                 "authored_packet"),
        ]}
        events = await _stream("tibial shaft IM nail", "tibial_shaft_im_nail", graph)
        clarification = next(data for name, data in events if name == "clarification")
        self.assertEqual(len(clarification["options"]), 2)
        self.assertNotIn("header", [name for name, _ in events])


if __name__ == "__main__":
    unittest.main()
