"""A shoulder hemi going to reverse, and replacements that are revisions without saying so."""
from __future__ import annotations

import unittest

from tests.test_no_version_fits import case_brief, essentials_note
from tests.test_option_keeps_typed_text import _row, event, resolve, stream

RSA_ROWS = [_row("approach_shoulder_deltopectoral", "Deltopectoral")]


class ShoulderHemiTests(unittest.IsolatedAsyncioTestCase):
    async def test_failed_hemi_to_reverse_opens_the_revision_to_reverse_version(self):
        for prompt in ("failed hemi revision to reverse", "failed hemi to reverse", "hemi to reverse conversion",
                       "failed hemi to rTSA", "convert hemi to reverse total shoulder", "revision hemi to RSA",
                       "failed hemiarthroplasty, glenoid wear, reverse"):
            with self.subTest(prompt=prompt):
                events = await stream(prompt, RSA_ROWS)
                self.assertEqual(event(events, "header")["case"]["canonical_slug"], "reverse_shoulder_arthroplasty")
                self.assertEqual(case_brief(events)["selected_variant_id"], "revision_to_rsa")
                self.assertNotIn("does not cover", essentials_note(events))

    async def test_tapping_an_approach_keeps_the_revision_to_reverse(self):
        for approach in ("Deltopectoral approach to the proximal humerus", "Anterolateral / superolateral deltoid split"):
            with self.subTest(approach=approach):
                events = await stream(f"failed hemi revision to reverse using the {approach}", [_row("x", approach)])
                self.assertEqual(event(events, "header")["case"]["canonical_slug"], "reverse_shoulder_arthroplasty")
                self.assertEqual(case_brief(events)["selected_variant_id"], "revision_to_rsa")
        self.assertEqual(resolve("hemi for proximal humerus fracture")["procedure_slug"], "proximal_humerus_fracture_orif")

    async def test_a_stated_revision_outranks_the_tapped_approach(self):
        for prompt in ("failed hemi to rTSA", "hemi to reverse conversion", "failed TSA to reverse", "revision RSA",
                       "revision reverse shoulder", "RSA revision"):
            for approach in ("Deltopectoral approach to the proximal humerus", "Anterolateral / superolateral deltoid split"):
                with self.subTest(prompt=prompt, approach=approach):
                    payload = case_brief(await stream(f"{prompt} using the {approach}", [_row("x", approach)]))
                    self.assertEqual((payload["selected_variant_id"], payload["variant_matched"]), ("revision_to_rsa", True))

    async def test_primary_reverse_still_follows_the_approach(self):
        approach = "Anterolateral / superolateral deltoid split"
        for prompt in ("RSA", "RSA, not a revision", "RSA, prior revision ACL"):
            with self.subTest(prompt=prompt):
                payload = case_brief(await stream(f"{prompt} using the {approach}", [_row("x", approach)]))
                self.assertEqual(payload["selected_variant_id"], "superolateral")

    def test_hip_hemi_is_unchanged(self):
        for prompt in ("hemi", "hip hemi", "bipolar hemi", "failed hemi", "hemi for femoral neck fracture",
                       "hip hemi, reverse obliquity fracture", "cemented hemi reverse trendelenburg",
                       "failed hip hemi to THA"):
            with self.subTest(prompt=prompt):
                self.assertEqual(resolve(prompt)["procedure_slug"], "hip_hemiarthroplasty")


class ImpliedRevisionTests(unittest.IsolatedAsyncioTestCase):
    def test_the_implant_is_the_problem(self):
        for slug, prompts in {
            "revision_tha": ("THA loose stem", "THA stem is loose", "left THA stem loose", "loose THA", "loose THA stem", "THA loose cup", "aseptic loosening total hip",
                             "possible loose THA", "THA head and liner exchange", "THA liner exchange", "exchange THA stem",
                             "recurrent dislocation THA", "THA recurrent instability", "unstable THA", "THA poly wear",
                             "THA osteolysis", "THA trunnionosis", "THA stem subsidence", "THA cup revision",
                             "THA implant failure", "broken THA stem", "well fixed stem THA loose cup"),
            "revision_tka": ("loose TKA", "loose tibial component TKA", "TKA aseptic loosening", "TKA poly exchange",
                             "TKA polyethylene liner exchange", "TKA instability", "TKA instability poly exchange",
                             "TKA component malposition", "TKA reimplantation", "TKA DAIR"),
        }.items():
            for prompt in prompts:
                with self.subTest(prompt=prompt):
                    self.assertEqual(resolve(prompt)["procedure_slug"], slug)

    def test_primary_cases_with_similar_words_stay_primary(self):
        for slug, prompts in {
            "tha_posterior": ("THA for OA", "THA avoid loosening", "THA loose bodies", "THA after loose DHS",
                              "THA with loose screws from prior fixation", "THA risk of dislocation", "THA dislocation risk",
                              "THA high dislocation risk, spinal fusion", "THA dual mobility for instability",
                              "72F THA dysplasia with dislocated hip", "THA for chronic hip dislocation",
                              "THA in patient with patellar instability", "primary THA liner options", "THA stem options",
                              "THA prevent dislocation", "THA, no loosening", "THA instability precautions",
                              "THA loosening prevention", "THA acetabular osteolysis metastatic",
                              "THA, broken implant from IMN"),
            "tka": ("TKA with ligament instability", "TKA valgus unstable knee", "TKA unstable knee", "TKA loose bodies",
                    "TKA for unstable knee, MCL deficient", "TKA, prior ACL instability", "TKA polyethylene options",
                    "TKA contralateral loose TKA", "TKA for loose UKA", "stiff TKA",
                    "TKA component malposition avoidance", "TKA instability of patella", "TKA unstable MCL",
                    "TKA implant exchange options", "right TKA, left TKA loose"),
        }.items():
            for prompt in prompts:
                with self.subTest(prompt=prompt):
                    self.assertEqual(resolve(prompt)["procedure_slug"], slug)

    async def test_infected_hip_is_still_asked_about(self):
        # revision_tha has no infection version, so do not pass it off as one.
        for prompt in ("infected THA loose stem", "infected total hip explant"):
            with self.subTest(prompt=prompt):
                self.assertIsNotNone(event(await stream(prompt), "clarification"))

    async def test_the_matching_version_is_opened(self):
        for prompt, version in (("THA loose cup", "acetabulum_only"), ("THA head and liner exchange", "head_liner_exchange"),
                                ("recurrent dislocation THA", "recurrent_instability"), ("TKA instability", "instability"),
                                ("TKA aseptic loosening", "aseptic_loosening"), ("TKA DAIR", "acute_pji_dair")):
            with self.subTest(prompt=prompt):
                payload = case_brief(await stream(prompt))
                self.assertEqual((payload["selected_variant_id"], payload["variant_matched"]), (version, True))


if __name__ == "__main__":
    unittest.main()
