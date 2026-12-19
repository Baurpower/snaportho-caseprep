"""A procedure from another body region is never a match.

Reported 2026-12-18: "Excision base of 5th metatarsal with peroneal tendon
transfer" served a Hand Tendon Transfer packet. The bare alias "tendon transfer"
carries no anatomy, the resolver never compared regions, and the region patterns
even counted "tendon transfer" as a hand word. The same gap sent shoulder and
radial head hemiarthroplasty to the hip packet and forearm/foot/hand fasciotomy
to the leg packet. An unresolved prompt is the right answer for all of these:
the v1.3 stream then builds an on-demand brief from the user's own words.

Run: python -m unittest tests.test_resolver_region_guard
"""

from __future__ import annotations

import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import procedure_registry  # noqa: E402
from procedure_registry import region_conflict, resolve_procedure  # noqa: E402


def resolve(prompt, client=None):
    # Pass a client explicitly so the GPT stage never reaches a real API.
    with redirect_stdout(io.StringIO()):
        return resolve_procedure(prompt, client if client is not None else _no_answer_client())


def _no_answer_client():
    client = MagicMock()
    client.chat.completions.create.side_effect = RuntimeError("no network in tests")
    return client


def _gpt_client(slug, confidence=0.95):
    client = MagicMock()
    message = MagicMock()
    message.content = '{"procedure_slug": "%s", "confidence": %s}' % (slug, confidence)
    client.chat.completions.create.return_value = MagicMock(choices=[MagicMock(message=message)])
    return client


class CrossRegionPromptsDoNotResolve(unittest.TestCase):
    WRONG = {
        # verbatim prompts from the 12-18 production log
        "Excision base of 5th metatarsal with peroneal tendon transfer": "tendon_transfer_hand",
        "5th metatarsal base excision and peroneal tendon transfer": "tendon_transfer_hand",
        "5th metatarsal base resection and peroneal nerve transfer": "tendon_transfer_hand",
        "posterior tibial tendon transfer for foot drop": "tendon_transfer_hand",
        "lower trapezius tendon transfer": "tendon_transfer_hand",
        "shoulder hemiarthroplasty": "hip_hemiarthroplasty",
        "radial head hemiarthroplasty": "hip_hemiarthroplasty",
        "forearm fasciotomy": "fasciotomy_leg",
        "thigh fasciotomy": "fasciotomy_leg",
        "foot fasciotomy": "fasciotomy_leg",
        "hand compartment release": "fasciotomy_leg",
    }

    def test_wrong_region_procedure_is_not_served(self):
        for prompt, wrong_slug in self.WRONG.items():
            with self.subTest(prompt=prompt):
                result = resolve(prompt)
                self.assertNotEqual(result["procedure_slug"], wrong_slug)
                self.assertIsNone(result["procedure_slug"])

    def test_wrong_region_procedure_is_not_suggested(self):
        result = resolve("Excision base of 5th metatarsal with peroneal tendon transfer")
        slugs = [m["slug"] for m in result["suggested_matches"]]
        self.assertNotIn("tendon_transfer_hand", slugs)

    def test_gpt_answer_from_another_region_is_rejected(self):
        prompt = "5th metatarsal base excision and peroneal tendon transfer"
        result = resolve(prompt, _gpt_client("tendon_transfer_hand"))
        self.assertIsNone(result["procedure_slug"])


class SameRegionPromptsStillResolve(unittest.TestCase):
    RIGHT = {
        "hemiarthroplasty": "hip_hemiarthroplasty",
        "hip hemiarthroplasty": "hip_hemiarthroplasty",
        "femoral neck fracture hemiarthroplasty": "hip_hemiarthroplasty",
        "bipolar hemi": "hip_hemiarthroplasty",
        "fasciotomy": "fasciotomy_leg",
        "leg fasciotomy": "fasciotomy_leg",
        "leg compartment syndrome fasciotomy": "fasciotomy_leg",
        "hand tendon transfer": "tendon_transfer_hand",
        "eip to epl transfer": "tendon_transfer_hand",
        "radial nerve palsy tendon transfer": "tendon_transfer_hand",
        "opponensplasty": "tendon_transfer_hand",
        "intertrochanteric fracture": "intertrochanteric_hip_fracture_orif",
        "ankle fracture orif": "ankle_fracture_orif",
        "distal biceps repair": "distal_biceps_tendon_repair",
        "tha": "tha_posterior",
    }

    def test_same_or_neighbouring_region_resolves(self):
        for prompt, slug in self.RIGHT.items():
            with self.subTest(prompt=prompt):
                self.assertEqual(resolve(prompt)["procedure_slug"], slug)


class RegionConflictHelper(unittest.TestCase):
    def test_prompt_without_region_is_never_a_conflict(self):
        self.assertFalse(region_conflict("tendon_transfer_hand", "tendon transfer"))

    def test_neighbouring_region_is_not_a_conflict(self):
        self.assertFalse(region_conflict("tendon_transfer_hand", "wrist level tendon transfer"))
        self.assertFalse(region_conflict("intertrochanteric_hip_fracture_orif", "hip fracture nail"))

    def test_distant_region_is_a_conflict(self):
        self.assertTrue(region_conflict("tendon_transfer_hand", "5th metatarsal peroneal tendon transfer"))
        self.assertTrue(region_conflict("hip_hemiarthroplasty", "shoulder hemiarthroplasty"))

    def test_every_registry_region_has_neighbours_defined(self):
        regions = {d.body_region for d in procedure_registry.REGISTRY}
        self.assertEqual(regions - set(procedure_registry._REGION_NEIGHBOURS), set())


if __name__ == "__main__":
    unittest.main()
