"""Regression: "plate" normalizes to "plating", which used to send every
distal radius / radial head / shaft plating prompt to both-bone forearm."""

import unittest

import procedure_registry as registry

CASES = [
    ("volar plate ORIF distal radius", "distal_radius_fracture_orif"),
    ("distal radius volar plating", "distal_radius_fracture_orif"),
    ("volar locking plate distal radius", "distal_radius_fracture_orif"),
    ("distal radius fracture plate fixation", "distal_radius_fracture_orif"),
    ("radial head plate", "radial_head_fracture_orif"),
    ("olecranon plate", "olecranon_fracture_orif"),
    ("distal humerus plating", "distal_humerus_fracture_orif"),
    ("radial shaft plating", "radial_shaft_fracture_orif"),
    ("ulna shaft plate", "ulnar_shaft_fracture_orif"),
    ("both bone forearm plating", "both_bone_forearm_fracture_orif"),
    ("forearm plating", "both_bone_forearm_fracture_orif"),
    ("radius ulna plating", "both_bone_forearm_fracture_orif"),
    ("forearm nailing", "both_bone_forearm_fracture_orif"),
]


class ForearmPlatingRoutingTests(unittest.TestCase):
    def test_forearm_implant_shorthand_routes_to_named_site(self) -> None:
        for prompt, expected in CASES:
            with self.subTest(prompt=prompt):
                self.assertEqual(registry.resolve_procedure(prompt, None)["procedure_slug"], expected)

    def test_distal_ulna_plate_is_not_forced_onto_both_bone(self) -> None:
        result = registry.resolve_procedure("distal ulna plate", None)
        self.assertNotEqual(result["procedure_slug"], "both_bone_forearm_fracture_orif")


if __name__ == "__main__":
    unittest.main()
