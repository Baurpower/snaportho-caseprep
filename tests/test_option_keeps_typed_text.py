"""Tapping a clarification option must keep what the resident typed.

The option's prompt used to be only the option's name, so "revision ... with fat pad
flap" became a plain "Open Carpal Tunnel Release". The prompt now carries the typed
text plus the choice, and the choice alone decides the procedure or approach.
"""
from __future__ import annotations

import dataclasses
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from caseprep.config import CasePrepConfig
from caseprep.engines.v1_2_web_stream import _ondemand_clarification
from caseprep.engines.v1_3_web_stream import stream_caseprep_packet_v1_3
from caseprep.services.approach_graph_selection import select_graph_approach
from caseprep.services.case_identity_v1_1 import build_case_identity
from procedure_registry import resolve_procedure

TYPED = "revision carpal tunnel release with fat pad flap"


def _row(approach_id, name, aliases=()):
    return {
        "approach_id": approach_id, "content_hash": "0" * 64,
        "packet": {"approach_id": approach_id, "name": name, "aliases": list(aliases)},
        "mappings": [{"mapping_status": "authored_packet", "condition": ""}],
    }


CTR_ROWS = [
    _row("approach_wrist_carpal_tunnel", "Open carpal tunnel approach",
         ("open carpal tunnel release", "mini-open carpal tunnel release")),
    _row("approach_wrist_carpal_tunnel_endoscopic", "Endoscopic carpal tunnel approach",
         ("endoscopic carpal tunnel release",)),
]


class FakeGraph:
    def __init__(self, rows):
        self.rows = rows

    async def fetch(self, procedure_slug, approach_id=None):
        return {"status": "available", "candidates": self.rows, "procedure_slug": procedure_slug, "duration_ms": 1}


def decode(frame):
    lines = frame.decode().splitlines()
    return (next(line[6:].strip() for line in lines if line.startswith("event:")),
            json.loads(next(line[5:].strip() for line in lines if line.startswith("data:"))))


async def stream(prompt, rows=()):
    """The real resolver, approach selection and briefs; no network."""
    cfg = dataclasses.replace(CasePrepConfig.from_env(), approach_provider_mode="approved_graph",
                              approach_graph_pilot_procedures="")
    base = "caseprep.engines.v1_1_web_stream."
    with patch(base + "ai_fallback.refine_prompt", return_value={"search_text": prompt}), \
            patch(base + "retrieve_case_qas", return_value=[]), \
            patch("caseprep.engines.v1_2_web_stream.ondemand_briefs.enabled", return_value=False), \
            patch("caseprep.services.approach_graph_provider.get_graph_provider", return_value=FakeGraph(list(rows))), \
            redirect_stdout(io.StringIO()):
        return [decode(f) async for f in stream_caseprep_packet_v1_3(prompt, openai_client=object(), config=cfg)]


def resolve(prompt):
    with redirect_stdout(io.StringIO()):
        return resolve_procedure(prompt, openai_client=object())


def event(events, name):
    return next((data for n, data in events if n == name), None)


class ApproachChoiceTests(unittest.IsolatedAsyncioTestCase):
    async def options(self, prompt):
        return {o["label"]: o["prompt"] for o in event(await stream(prompt, CTR_ROWS), "clarification")["options"]}

    async def test_open_option_keeps_revision_and_flap(self):
        options = await self.options(TYPED)
        self.assertEqual(list(options), ["Open Carpal Tunnel Release", "Endoscopic Carpal Tunnel Release"])
        chosen = options["Open Carpal Tunnel Release"]
        self.assertIn("revision", chosen)
        self.assertIn("fat pad flap", chosen)
        events = await stream(chosen, CTR_ROWS)
        self.assertIsNone(event(events, "clarification"))
        header = event(events, "header")
        self.assertEqual(header["case"]["canonical_slug"], "carpal_tunnel_release")
        self.assertEqual(header["case"]["approach"], "open")
        self.assertEqual(header["header"]["approach_coverage"]["approach_id"], "approach_wrist_carpal_tunnel")

    async def test_endoscopic_option_selects_endoscopic(self):
        options = await self.options(TYPED)
        events = await stream(options["Endoscopic Carpal Tunnel Release"], CTR_ROWS)
        self.assertIsNone(event(events, "clarification"))
        self.assertEqual(event(events, "header")["header"]["approach_coverage"]["approach_id"],
                         "approach_wrist_carpal_tunnel_endoscopic")

    async def test_a_negation_in_the_typed_text_does_not_ask_again(self):
        options = await self.options("carpal tunnel release without tourniquet")
        self.assertIsNone(event(await stream(options["Open Carpal Tunnel Release"], CTR_ROWS), "clarification"))

    def test_named_approach_option_wins_over_typed_negation(self):
        response = {"procedure_slug": "tibial_shaft_im_nail", "candidates": [
            _row("infrapatellar", "Infrapatellar tibial nail entry approach"),
            _row("suprapatellar", "Suprapatellar tibial nail entry approach")]}
        prompt = "tibial shaft nail without traction table using the Suprapatellar tibial nail entry approach"
        self.assertEqual(select_graph_approach(prompt, response)[0]["selected_approach_id"], "suprapatellar")


class ProcedureChoiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_ambiguous_procedure_options_keep_text_and_decide(self):
        typed = "72 yo left cuff repair shoulder scope"
        first = event(await stream(typed), "clarification")
        self.assertGreaterEqual(len(first["options"]), 2)
        for option in first["options"]:
            with self.subTest(option=option["label"]):
                self.assertIn(typed, option["prompt"])
                result = resolve(option["prompt"])
                self.assertEqual(result["canonical_display_name"], option["label"])
                self.assertFalse(result["requires_clarification"])
                events = await stream(option["prompt"])
                self.assertIsNone(event(events, "clarification"))
                self.assertEqual(event(events, "header")["case"]["patient_age"], 72)

    def test_did_you_mean_keeps_age_and_side(self):
        typed = "68 yo right knee resurfacing with patellar button"
        asked = _ondemand_clarification({"state": "existing", "name": "Total Knee Arthroplasty"}, typed)
        option = asked["options"][0]
        self.assertEqual(option["label"], "Total Knee Arthroplasty")
        result = resolve(option["prompt"])
        self.assertEqual(result["procedure_slug"], "tka")
        self.assertFalse(result["requires_clarification"])
        identity = build_case_identity(option["prompt"], result, {})
        self.assertEqual((identity["patient_age"], identity["laterality"]), (68, "right"))

    def test_every_procedure_name_is_decisive_over_another_typed_procedure(self):
        from procedure_registry import REGISTRY
        for definition in REGISTRY:
            for typed in ("distal radius plating", "THA vs TKA"):
                asked = _ondemand_clarification({"state": "existing", "name": definition.display_name}, typed)
                with self.subTest(slug=definition.slug, typed=typed):
                    self.assertEqual(resolve(asked["options"][0]["prompt"])["procedure_slug"], definition.slug)

    def test_carpal_tunnel_choice_keeps_the_typed_approach(self):
        for typed, approach in (("ECTR", "endoscopic"), ("open median nerve decompression", "open")):
            asked = _ondemand_clarification({"state": "existing", "name": "Carpal Tunnel Release"}, typed)
            self.assertEqual(resolve(asked["options"][0]["prompt"])["requested_approach"], approach)


if __name__ == "__main__":
    unittest.main()
