"""The approach question offers the approaches a brief covers; the rest are behind "More approaches"."""
from __future__ import annotations

import unittest

from tests.test_option_keeps_typed_text import _row, event, stream

HEMI = [
    _row("hip_anterior_smith_petersen", "Anterior hip approach (Smith-Petersen)"),
    _row("hip_anterolateral_watson_jones", "Anterolateral hip approach (Watson-Jones)"),
    _row("lateral_hardinge_hip", "Direct lateral hip approach (Hardinge/transgluteal)"),
    _row("approach_lower_ext_hip_posterior_moore_southern", "Posterolateral / posterior (Moore-Southern)"),
]
COVERED = ["Direct lateral hip approach (Hardinge/transgluteal)", "Posterolateral / posterior (Moore-Southern)"]
MORE = "More approaches"


async def options(prompt, rows):
    asked = event(await stream(prompt, rows), "clarification")
    return {o["label"]: o["prompt"] for o in asked["options"]} if asked else None


class TrimmedOptionTests(unittest.IsolatedAsyncioTestCase):
    async def test_covered_first_and_the_rest_behind_more(self):
        self.assertEqual(list(await options("hip hemi", HEMI)), [*COVERED, MORE])

    async def test_more_lists_every_approach_and_leaves_no_trace(self):
        first = await options("hip hemi, dementia", HEMI)
        every = await options(first[MORE], HEMI)
        self.assertEqual(set(every), {r["packet"]["name"] for r in HEMI})
        self.assertEqual(list(every)[:2], COVERED)
        chosen = every["Anterolateral hip approach (Watson-Jones)"]
        self.assertEqual(chosen, "hip hemi, dementia using the Anterolateral hip approach (Watson-Jones)")
        header = event(await stream(chosen, HEMI), "header")
        self.assertEqual(header["header"]["approach_coverage"]["approach_id"], "hip_anterolateral_watson_jones")

    async def test_the_question_is_plain(self):
        asked = event(await stream("hip hemi", HEMI), "clarification")
        self.assertEqual(asked["clarification_reason"], "Which approach are you using?")

    async def test_one_hidden_approach_is_simply_listed(self):
        self.assertEqual(list(await options("hip hemi", HEMI[1:])), [*COVERED, "Anterolateral hip approach (Watson-Jones)"])

    async def test_a_single_covered_approach_is_not_singled_out(self):
        self.assertEqual(list(await options("hip hemi", HEMI[:3]))[0], COVERED[0])
        self.assertEqual(len(await options("hip hemi", HEMI[:3])), 3)

    async def test_nothing_covered_or_not_reviewed_is_not_hidden(self):
        self.assertEqual(len(await options("hip hemi", HEMI[:2])), 2)
        rows = [*HEMI, _row("new_approach", "Brand new hip approach")]
        self.assertIn("Brand new hip approach", await options("hip hemi", rows))

    async def test_a_nail_entry_that_opens_the_nailing_brief_stays_visible(self):
        rows = [_row("femoral_shaft_lateral_open", "Open direct lateral approach to the femoral shaft"),
                _row("femur_antegrade_trochanteric_entry", "Antegrade femoral nailing through a trochanteric entry"),
                _row("femoral_shaft_medial", "Medial approach to the femoral shaft"),
                _row("distal_femur_medial_parapatellar", "Medial parapatellar approach to the distal femur")]
        shown = await options("femoral shaft fracture ORIF", rows)
        if shown:
            self.assertIn("Antegrade femoral nailing through a trochanteric entry", shown)


if __name__ == "__main__":
    unittest.main()
