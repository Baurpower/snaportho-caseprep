"""Both carpal tunnel techniques named, flaps the brief does cover, and nested match terms."""
from __future__ import annotations

import unittest

from caseprep.services import case_briefs
from tests.test_no_version_fits import case_brief, essentials_note
from tests.test_option_keeps_typed_text import CTR_ROWS, event, stream
from tests.test_variant_negation_and_ties import brief, pick

OPEN = ("Open carpal tunnel approach", "open_elective")
ENDOSCOPIC = ("Endoscopic carpal tunnel approach", "endoscopic")


class CarpalTunnelTechniqueTests(unittest.IsolatedAsyncioTestCase):
    async def served(self, prompt):
        events = await stream(prompt, CTR_ROWS)
        self.assertIsNone(event(events, "clarification"), prompt)
        header, body = event(events, "header"), case_brief(events)
        return (header["header"]["approach_coverage"]["approach_name"], body["selected_variant_id"]), body

    async def test_approach_and_brief_follow_the_operation_being_done(self):
        for prompt, expected in {
            "open carpal tunnel release, prior endoscopic": OPEN,
            "open carpal tunnel release after failed endoscopic release": OPEN,
            "failed endoscopic, open carpal tunnel release": OPEN,
            "endoscopic converted to open carpal tunnel release": OPEN,
            "open CTR after ECTR failed": OPEN,
            "revision open CTR, endoscopic done 2019": OPEN,
            "mini-open carpal tunnel release, previous endoscopic": OPEN,
            "endoscopic carpal tunnel release, prior open": ENDOSCOPIC,
            "endoscopic carpal tunnel release, convert to open if needed": ENDOSCOPIC,
            "endoscopic carpal tunnel release, possible conversion to open": ENDOSCOPIC,
            "not open, endoscopic carpal tunnel release": ENDOSCOPIC,
            "endoscopic carpal tunnel release, open palm wound": ENDOSCOPIC,
            "open carpal tunnel release": OPEN,
            "endoscopic carpal tunnel release": ENDOSCOPIC,
        }.items():
            with self.subTest(prompt=prompt):
                self.assertEqual((await self.served(prompt))[0], expected)

    async def test_unclear_technique_asks_and_either_choice_is_served(self):
        events = await stream("open vs endoscopic carpal tunnel release", CTR_ROWS)
        options = event(events, "clarification")["options"]
        self.assertEqual(len(options), 2)
        for option, expected in zip(options, (OPEN, ENDOSCOPIC)):
            with self.subTest(option=option["prompt"]):
                self.assertEqual((await self.served(option["prompt"]))[0], expected)

    async def test_revision_wording_still_gets_the_notice(self):
        _, body = await self.served("revision open carpal tunnel release, prior endoscopic")
        self.assertIn("does not cover", body["variants"][0]["your_case"])


class CoveredFlapTests(unittest.IsolatedAsyncioTestCase):
    async def test_hip_disarticulation_covers_its_own_posterior_flap(self):
        for prompt in ("hip disarticulation posterior flap", "hip disarticulation with gluteal flap",
                       "hip disarticulation with flap"):
            with self.subTest(prompt=prompt):
                self.assertNotIn("does not cover", essentials_note(await stream(prompt)))

    def test_a_different_flap_is_still_not_covered(self):
        for slug, prompt in (("hip_disarticulation", "hip disarticulation with free flap"),
                             ("hip_disarticulation", "hip disarticulation, posterior flap and free flap"),
                             ("revision_tka", "revision TKA with gastroc flap"),
                             ("patellar_tendon_repair", "patellar tendon repair with flap")):
            with self.subTest(prompt=prompt):
                data = case_briefs.load_brief(slug)
                variant, _ = case_briefs.pick_variant(data, prompt)
                self.assertEqual(case_briefs.uncovered_words(data, variant, prompt), ["flap"])


class NestedTermTests(unittest.TestCase):
    def test_pediatric_trigger_thumb_is_a_match(self):
        self.assertEqual(pick("trigger_finger_release", "pediatric trigger thumb"), ("pediatric_thumb", True))
        self.assertEqual(pick("trigger_finger_release", "trigger thumb release"), ("thumb", True))

    def test_only_a_term_containing_every_rival_term_breaks_a_tie(self):
        example = brief(("default", True, ["other"]), ("a", False, ["short"]), ("b", False, ["much longer short"]))
        self.assertEqual(case_briefs.pick_variant(example, "much longer short")[1], True)
        # The default version still wins any tie it is part of.
        example = brief(("default", True, ["short"]), ("b", False, ["much longer short"]))
        variant, matched = case_briefs.pick_variant(example, "much longer short")
        self.assertEqual((variant["id"], matched), ("default", False))


if __name__ == "__main__":
    unittest.main()
