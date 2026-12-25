"""Revision, redo and failed hip or knee replacements open the revision brief."""
from __future__ import annotations

import unittest

from tests.test_no_version_fits import case_brief, essentials_note
from tests.test_option_keeps_typed_text import event, resolve, stream

REVISION_TKA = ("total knee revision", "TKA revision", "redo TKA", "re-do right TKA", "revise total knee",
                "failed TKA", "failed TKA loosening", "failed left total knee arthroplasty, stiff",
                "knee replacement revision", "TKA failed due to loosening", "revision of left total knee")
REVISION_THA = ("THA revision", "redo THA", "failed THA", "total hip revision", "revise THA loose cup",
                "redo anterior THA", "revision posterior THA", "lateral THA revision", "hip replacement redo",
                "failed THA posterior approach", "THA revision acetabular liner", "redo anterolateral THA")


class RevisionRoutingTests(unittest.IsolatedAsyncioTestCase):
    def test_the_replacement_itself_is_being_revised(self):
        for slug, prompts in (("revision_tka", REVISION_TKA), ("revision_tha", REVISION_THA)):
            for prompt in prompts:
                with self.subTest(prompt=prompt):
                    result = resolve(prompt)
                    self.assertEqual(result["procedure_slug"], slug)
                    self.assertFalse(result["requires_clarification"])

    def test_another_operation_failed_or_nothing_is_being_revised(self):
        for prompt, slug in {
            "TKA, not a revision": "tka", "THA not revision": "tha_posterior",
            "TKA after failed conservative management": "tka", "TKA failed injections": "tka",
            "72F TKA failed PT": "tka", "TKA failed bracing": "tka", "THA failed nonop": "tha_posterior",
            "TKA with prior failed ACL": "tka", "TKA, revision ACL years ago": "tka",
            "TKA after failed UKA": "tka", "failed uni conversion to TKA": "tka",
            "TKA, contralateral failed TKA": "tka", "THA after failed DHS": "tha_posterior",
            "THA for failed hip fracture fixation": "tha_posterior",
            "primary THA, possible revision instruments": "tha_posterior",
            "failed ORIF acetabulum THA": "tha_posterior", "conversion THA": "tha_posterior",
            "primary TKA": "tka", "direct anterior THA": "tha_anterior", "lateral THA": "tha_lateral",
        }.items():
            with self.subTest(prompt=prompt):
                self.assertEqual(resolve(prompt)["procedure_slug"], slug)

    def test_a_brief_the_resident_picked_is_kept(self):
        picked = "failed THA; planned procedure: Total Hip Arthroplasty (Posterior Approach)"
        self.assertEqual(resolve(picked)["procedure_slug"], "tha_posterior")

    async def test_the_revision_brief_is_served_without_a_warning(self):
        for prompt, slug, version in (("failed TKA loosening", "revision_tka", "aseptic_loosening"),
                                      ("revise THA loose cup", "revision_tha", "acetabulum_only"),
                                      ("failed total knee, instability", "revision_tka", "instability")):
            with self.subTest(prompt=prompt):
                events = await stream(prompt)
                self.assertEqual(event(events, "header")["case"]["canonical_slug"], slug)
                self.assertEqual(case_brief(events)["selected_variant_id"], version)
                self.assertNotIn("does not cover", essentials_note(events))


if __name__ == "__main__":
    unittest.main()
