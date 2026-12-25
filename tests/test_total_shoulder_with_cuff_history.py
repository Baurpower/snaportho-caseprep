"""A total shoulder with an earlier cuff repair is a total shoulder, not a cuff repair."""
from __future__ import annotations

import unittest

from caseprep.services.case_briefs import load_brief, pick_variant, uncovered_notice
from tests.test_no_version_fits import case_brief
from tests.test_option_keeps_typed_text import _row, event, resolve, stream

TSA, CUFF, RSA = "total_shoulder_arthroplasty", "rotator_cuff_repair", "reverse_shoulder_arthroplasty"


class TotalShoulderWithCuffTests(unittest.IsolatedAsyncioTestCase):
    def test_total_shoulder_is_the_operation(self):
        for prompt in ("TSA for OA, prior rotator cuff repair", "TSA with rotator cuff repair", "TSA after cuff repair",
                       "TSA after failed cuff repair", "anatomic TSA, prior RCR", "aTSA prior rotator cuff repair",
                       "total shoulder after rotator cuff repair", "TSA rotator cuff intact", "TSA, small rotator cuff tear",
                       "68F left TSA, prior rotator cuff repair", "right TSA, left cuff repair 2019",
                       "revision TSA, prior cuff repair", "OA with prior rotator cuff repair, TSA",
                       "glenohumeral arthritis prior cuff repair TSA", "shoulder replacement prior cuff repair",
                       "TSA for OA, prior rotator cuff repair using the Deltopectoral approach to the proximal humerus"):
            with self.subTest(prompt=prompt):
                self.assertEqual(resolve(prompt)["procedure_slug"], TSA)

    def test_cuff_repair_stays_when_the_replacement_is_not_the_plan(self):
        for prompt in ("rotator cuff repair after TSA", "rotator cuff repair, prior TSA", "rotator cuff tear after TSA",
                       "cuff repair, contralateral TSA", "rotator cuff repair, left TSA 2019", "cuff repair vs TSA",
                       "TSA vs cuff repair", "rotator cuff repair, not TSA", "rotator cuff repair to avoid TSA",
                       "cuff repair possible TSA", "rotator cuff repair, history of left total shoulder",
                       "rotator cuff repair, early OA, too young for TSA", "revision rotator cuff repair, prior cuff repair",
                       "rotator cuff repair, prior reverse TSA"):
            with self.subTest(prompt=prompt):
                self.assertEqual(resolve(prompt)["procedure_slug"], CUFF)

    def test_a_reverse_is_still_a_reverse(self):
        for prompt in ("reverse TSA, prior rotator cuff repair", "failed TSA rotator cuff tear to reverse",
                       "RSA for failed cuff repair"):
            with self.subTest(prompt=prompt):
                self.assertEqual(resolve(prompt)["procedure_slug"], RSA)

    def test_an_anatomic_replacement_is_not_assumed_without_a_cuff(self):
        for prompt in ("TSA rotator cuff deficient", "TSA irreparable rotator cuff tear"):
            with self.subTest(prompt=prompt):
                self.assertNotEqual(resolve(prompt)["procedure_slug"], TSA)

    def test_only_a_failed_replacement_gets_the_notice(self):
        brief = load_brief(TSA)
        for prompt, expected in (("TSA after failed cuff repair", False), ("TSA after revision rotator cuff repair", False),
                                 ("revision TSA, prior cuff repair", True), ("failed TSA, prior cuff repair", True)):
            with self.subTest(prompt=prompt):
                self.assertEqual(bool(uncovered_notice(brief, pick_variant(brief, prompt)[0], prompt)), expected)

    async def test_the_brief_opens(self):
        events = await stream("TSA for OA, prior rotator cuff repair", [_row("approach_shoulder_deltopectoral", "Deltopectoral")])
        self.assertEqual(event(events, "header")["case"]["canonical_slug"], TSA)
        self.assertNotIn("Heads up", case_brief(events)["variants"][0]["your_case"])


if __name__ == "__main__":
    unittest.main()
