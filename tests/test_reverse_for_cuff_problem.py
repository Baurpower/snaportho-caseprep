"""A reverse shoulder done because of the cuff is a reverse shoulder, not a cuff repair."""
from __future__ import annotations

import unittest

from caseprep.services.case_briefs import load_brief, pick_variant
from tests.test_no_version_fits import case_brief, essentials_note
from tests.test_option_keeps_typed_text import _row, event, resolve, stream

RSA, CUFF = "reverse_shoulder_arthroplasty", "rotator_cuff_repair"


class ReverseForCuffTests(unittest.IsolatedAsyncioTestCase):
    def test_reverse_is_the_operation(self):
        for prompt in ("RSA for failed cuff repair", "RSA for failed rotator cuff repair", "reverse for failed cuff repair",
                       "reverse shoulder for failed cuff repair", "reverse total shoulder, failed RCR",
                       "RSA for massive rotator cuff tear", "RSA after revision cuff repair", "RSA after prior RCR",
                       "failed RCR to reverse", "failed cuff repair to RSA", "failed rotator cuff repair, reverse",
                       "failed cuff repair, plan for RSA", "cuff arthropathy reverse", "reverse for cuff arthropathy",
                       "RSA rotator cuff deficient", "massive cuff tear, reverse", "left RSA, prior rotator cuff repair",
                       "failed rotator cuff repair conversion to reverse total shoulder",
                       "RSA for failed rotator cuff repair using the Deltopectoral approach to the proximal humerus"):
            with self.subTest(prompt=prompt):
                self.assertEqual(resolve(prompt)["procedure_slug"], RSA)

    def test_cuff_repair_stays_when_the_reverse_is_not_the_plan(self):
        for prompt in ("rotator cuff repair", "failed cuff repair", "revision rotator cuff repair", "cuff repair, not reverse",
                       "cuff repair vs reverse", "cuff repair, possible reverse",
                       "rotator cuff repair, prior contralateral RSA", "cuff repair, left RSA 2019",
                       "rotator cuff repair, reverse L tear", "rotator cuff repair after RSA", "cuff repair avoid reverse",
                       "rotator cuff repair, RSA backup", "rotator cuff repair, history of right reverse",
                       "revision cuff repair, too young for RSA", "failed cuff repair, not a candidate for RSA",
                       "failed cuff repair, revision repair instead of RSA", "massive rotator cuff repair, RSA if irreparable",
                       "rotator cuff repair, reverse hill sachs"):
            with self.subTest(prompt=prompt):
                self.assertEqual(resolve(prompt)["procedure_slug"], CUFF)
        for prompt in ("RCR vs rTSA", "rotator cuff repair vs RSA"):
            self.assertTrue(resolve(prompt)["requires_clarification"], prompt)

    async def test_no_false_notice_and_the_approach_picks_the_version(self):
        for approach, version in (("Deltopectoral approach to the proximal humerus", "deltopectoral"),
                                  ("Anterolateral / superolateral deltoid split", "superolateral")):
            for prompt in ("RSA for failed cuff repair", "RSA after revision rotator cuff repair", "failed RCR to reverse"):
                with self.subTest(prompt=prompt, approach=approach):
                    events = await stream(f"{prompt} using the {approach}", [_row("x", approach)])
                    self.assertEqual(event(events, "header")["case"]["canonical_slug"], RSA)
                    self.assertEqual(case_brief(events)["selected_variant_id"], version)
                    self.assertNotIn("does not cover", essentials_note(events))

    def test_a_revised_cuff_repair_is_not_a_revised_replacement(self):
        brief = load_brief(RSA)
        for prompt, version in (("RSA after revision cuff repair", "deltopectoral"), ("RSA for failed cuff repair", "deltopectoral"),
                                ("revision RSA, prior cuff repair", "revision_to_rsa"),
                                ("revision RSA after failed cuff repair", "revision_to_rsa")):
            with self.subTest(prompt=prompt):
                self.assertEqual(pick_variant(brief, prompt)[0]["id"], version)

    async def test_a_failed_replacement_still_opens_the_revision_version(self):
        approach = "Deltopectoral approach to the proximal humerus"
        events = await stream(f"failed hemi to RSA, prior cuff repair using the {approach}", [_row("x", approach)])
        self.assertEqual(case_brief(events)["selected_variant_id"], "revision_to_rsa")


if __name__ == "__main__":
    unittest.main()
