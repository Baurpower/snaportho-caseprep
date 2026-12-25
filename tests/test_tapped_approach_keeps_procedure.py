"""Tapping an approach ("<prompt> using the <approach>") does not change the operation."""
from __future__ import annotations

import unittest

from tests.test_no_version_fits import case_brief
from tests.test_option_keeps_typed_text import _row, event, resolve, stream

DELTOPECTORAL = "Deltopectoral approach to the proximal humerus"


class TappedApproachTests(unittest.IsolatedAsyncioTestCase):
    def test_the_typed_operation_wins_over_words_in_the_approach_name(self):
        for prompt, approach, slug in (
            ("RSA", DELTOPECTORAL, "reverse_shoulder_arthroplasty"),
            ("rTSA", DELTOPECTORAL, "reverse_shoulder_arthroplasty"),
            ("TSA", DELTOPECTORAL, "total_shoulder_arthroplasty"),
            ("failed TSA to reverse", DELTOPECTORAL, "reverse_shoulder_arthroplasty"),
            ("hemi hip replacement", "Direct lateral hip approach (Hardinge/transgluteal)", "hip_hemiarthroplasty"),
            ("hemi hip replacement", "Anterior hip approach (Smith-Petersen)", "hip_hemiarthroplasty"),
            ("volar plate distal radius", "Dorsal distal forearm", "distal_radius_fracture_orif"),
            ("Monteggia Fracture ORIF", "Dorsal (Thompson) approach to the radial shaft", "monteggia_fracture_orif"),
            ("Distal Femur Fracture ORIF", "Medial approach to the distal femur (periprosthetic knee)", "distal_femur_fracture_orif"),
            ("it fracture orif", "Antegrade femoral nailing through a trochanteric entry", "intertrochanteric_hip_fracture_orif"),
            ("both column acetabulum", "Ilioinguinal approach to the acetabulum", "acetabulum_fracture_orif_anterior"),
        ):
            with self.subTest(prompt=prompt, approach=approach):
                result = resolve(f"{prompt} using the {approach}")
                self.assertEqual((result["procedure_slug"], result["requires_clarification"]), (slug, False))

    def test_an_approach_that_defines_the_brief_still_decides(self):
        for prompt, slug in (
            ("THA using the Direct anterior approach", "tha_anterior"),
            ("Femoral Shaft Fracture ORIF using the Antegrade femoral nailing through a trochanteric entry", "femoral_shaft_im_nail"),
            ("Humeral Shaft Fracture ORIF using the Retrograde nailing approach to the humeral shaft", "humerus_im_nail"),
            ("ankle ORIF not trimalleolar using the Lateral approach to the fibula and lateral malleolus", "ankle_fracture_orif"),
            ("Tibial Shaft Fracture ORIF using the Medial parapatellar approach for tibial nailing", "tibial_shaft_im_nail"),
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual(resolve(prompt)["procedure_slug"], slug)
        self.assertTrue(resolve("THA using the Watson-Jones approach")["requires_clarification"])

    async def test_the_reverse_shoulder_brief_opens(self):
        events = await stream(f"RSA using the {DELTOPECTORAL}", [_row("proximal_humerus_deltopectoral", DELTOPECTORAL)])
        self.assertEqual(event(events, "header")["case"]["canonical_slug"], "reverse_shoulder_arthroplasty")
        self.assertEqual(case_brief(events)["selected_variant_id"], "deltopectoral")


if __name__ == "__main__":
    unittest.main()
