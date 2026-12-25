"""Say so when no brief fits: unsupported hip approaches, and revision/flap requests."""
from __future__ import annotations

import unittest

from caseprep.services import case_briefs
from tests.test_option_keeps_typed_text import CTR_ROWS, _row, event, resolve, stream

HIP_ROWS = [_row("approach_lower_ext_hip_posterior_moore_southern", "Posterolateral / posterior (Moore-Southern)")]
UNSUPPORTED = ("primary ABLE THA", "able tha", "THA, ABLE approach", "Watson-Jones total hip", "watson jones THA",
               "anterolateral total hip replacement", "68 yo THA via antero-lateral approach",
               "anterolateral approach for hip OA", "Watson-Jones THA in lateral decubitus")


def essentials_note(events):
    payload = next(d for n, d in events if n == "section" and d["section_id"] == "essentials")["payload"]
    return payload["indications"]["case_specific_note"]


def case_brief(events):
    return next(d for n, d in events if n == "section" and d["section_id"] == "case_brief")["payload"]


class HipApproachTests(unittest.IsolatedAsyncioTestCase):
    def test_unsupported_approach_asks(self):
        for prompt in UNSUPPORTED:
            with self.subTest(prompt=prompt):
                result = resolve(prompt)
                self.assertIsNone(result["procedure_slug"])
                self.assertTrue(result["requires_clarification"])
                self.assertIn("no brief", result["clarification_reason"].lower())
                self.assertEqual([m["slug"] for m in result["suggested_matches"]], ["tha_posterior", "tha_anterior"])
        self.assertIn("ABLE", resolve("able tha")["clarification_reason"])
        self.assertIn("Watson-Jones", resolve("watson jones THA")["clarification_reason"])

    def test_supported_and_plain_prompts_are_unchanged(self):
        for prompt, slug in {
            "THA": "tha_posterior", "primary THA": "tha_posterior", "posterior THA": "tha_posterior",
            "72 yo able to walk, THA tomorrow": "tha_posterior", "THA able to bear weight": "tha_posterior",
            "THA, not anterolateral": "tha_posterior", "direct anterior THA": "tha_anterior",
            "posterior THA after prior Watson-Jones fixation": "tha_posterior",
            "lateral THA": "tha_lateral", "revision total hip, Watson-Jones": "revision_tha",
            "hip hemiarthroplasty anterolateral": "hip_hemiarthroplasty",
        }.items():
            with self.subTest(prompt=prompt):
                self.assertEqual(resolve(prompt)["procedure_slug"], slug)

    async def test_able_is_asked_then_the_choice_is_served(self):
        for typed in ("primary ABLE THA", "anterolateral THA", "Watson-Jones THA",
                      "anterior-based muscle sparing ABLE THA"):
            events = await stream(typed, HIP_ROWS)
            self.assertIsNone(event(events, "header"))
            asked = event(events, "clarification")
            self.assertEqual(len(asked["options"]), 2)
            for option, slug in zip(asked["options"], ("tha_posterior", "tha_anterior")):
                with self.subTest(option=option["prompt"]):
                    served = await stream(option["prompt"], HIP_ROWS if slug == "tha_posterior" else ())
                    self.assertIsNone(event(served, "clarification"))
                    self.assertEqual(event(served, "header")["case"]["canonical_slug"], slug)


class UncoveredRequestTests(unittest.IsolatedAsyncioTestCase):
    async def test_revision_carpal_tunnel_gets_the_notice_first(self):
        events = await stream("revision open carpal tunnel release with fat pad flap", CTR_ROWS)
        note, brief = essentials_note(events), case_brief(events)
        first = note.split(". ")[0]
        self.assertIn("Open elective carpal tunnel release", first)
        self.assertIn("revision", note)
        self.assertIn("flap", note)
        self.assertFalse(brief["variant_matched"])
        # The brief view opens first on web and iOS and never shows the essentials note.
        for variant in brief["variants"]:
            self.assertIn("does not cover", variant["your_case"])
            self.assertIn(variant["label"], variant["your_case"])

    async def test_revision_tka_has_its_own_brief(self):
        events = await stream("Revision TKA")
        self.assertEqual(event(events, "header")["case"]["canonical_slug"], "revision_tka")
        self.assertNotIn("does not cover", essentials_note(events))
        self.assertFalse(any("does not cover" in v["your_case"] for v in case_brief(events)["variants"]))

    async def test_plain_prompt_has_no_notice_and_the_stored_brief_is_untouched(self):
        await stream("revision open carpal tunnel release", CTR_ROWS)
        events = await stream("open carpal tunnel release", CTR_ROWS)
        self.assertNotIn("does not cover", essentials_note(events))
        self.assertTrue(case_brief(events)["variant_matched"])

    def test_a_flap_tear_is_not_called_a_flap(self):
        brief = case_briefs.load_brief("meniscus_repair")
        variant, _ = case_briefs.pick_variant(brief, "meniscus repair, flap tear")
        self.assertIn("asked for a flap tear,", case_briefs.uncovered_notice(brief, variant, "meniscus repair, flap tear"))

    def uncovered(self, slug, prompt):
        brief = case_briefs.load_brief(slug)
        variant, _ = case_briefs.pick_variant(brief, prompt)
        return variant["id"], case_briefs.uncovered_words(brief, variant, prompt)

    def test_what_counts_as_covered(self):
        for slug, prompt, variant_id, words in (
            ("revision_tha", "revision THA for failed cup", None, []),
            ("cubital_tunnel_release", "revision cubital tunnel release", "revision", []),
            ("cubital_tunnel_release", "redo cubital tunnel, submuscular", "revision", []),
            ("cubital_tunnel_release", "redo cubital tunnel release", None, ["redo"]),
            ("reverse_shoulder_arthroplasty", "revision of failed TSA to reverse", "revision_to_rsa", []),
            ("tha_posterior", "THA after failed fixation", "conversion_failed_fixation", []),
            ("partial_meniscectomy", "partial meniscectomy flap tear", None, []),
            ("acl_reconstruction", "redo ACL reconstruction, failed graft", None, ["redo", "failed"]),
            ("acl_reconstruction", "ACL reconstruction, not a revision", None, []),
            ("acl_reconstruction", "ACL reconstruction, no prior revision", None, []),
            ("carpal_tunnel_release", "open carpal tunnel release without flap", None, []),
            ("carpal_tunnel_release", "open carpal tunnel release, failed conservative management", None, []),
            ("carpal_tunnel_release", "failed 6 weeks of splinting, open carpal tunnel release", None, []),
            ("carpal_tunnel_release", "failed open carpal tunnel release", None, ["failed"]),
        ):
            with self.subTest(prompt=prompt):
                picked, found = self.uncovered(slug, prompt)
                self.assertEqual(found, words)
                if variant_id:
                    self.assertEqual(picked, variant_id)


if __name__ == "__main__":
    unittest.main()
