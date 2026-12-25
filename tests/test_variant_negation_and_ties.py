"""Picking a brief version: negated words do not count, and a tie is not a match."""
from __future__ import annotations

import unittest

from caseprep.services import case_briefs


def pick(slug, prompt):
    variant, matched = case_briefs.pick_variant(case_briefs.load_brief(slug), prompt)
    return variant["id"], matched


def brief(*variants):
    return {"slug": "example", "variants": [
        {"id": vid, "is_default": default, "match_terms": terms} for vid, default, terms in variants]}


class NegationTests(unittest.TestCase):
    def test_non_comminuted_clavicle_is_the_plate_version(self):
        for prompt in ("clavicle ORIF, non comminuted displaced", "clavicle ORIF, non-comminuted displaced",
                       "clavicle ORIF, non-comminuted"):
            with self.subTest(prompt=prompt):
                self.assertEqual(pick("clavicle_fracture_orif", prompt)[0], "midshaft_plate")

    def test_comminuted_clavicle_is_still_mipo(self):
        self.assertEqual(pick("clavicle_fracture_orif", "comminuted clavicle ORIF"), ("midshaft_mipo", True))

    def test_each_negation_word(self):
        example = brief(("plain", True, []), ("flap", False, ["flap"]))
        for prompt in ("non flap", "non-flap", "not flap", "no flap", "without flap", "Without-flap"):
            with self.subTest(prompt=prompt):
                variant, matched = case_briefs.pick_variant(example, prompt)
                self.assertEqual((variant["id"], matched), ("plain", False))
        # Only the word right before the term negates it, and another plain mention still counts.
        for prompt in ("no infection flap", "piano flap", "no flap before, flap now"):
            with self.subTest(prompt=prompt):
                self.assertEqual(case_briefs.pick_variant(example, prompt)[0]["id"], "flap")

    def test_words_that_only_start_with_non_still_match(self):
        self.assertEqual(pick("clavicle_fracture_orif", "clavicle nonunion"), ("nonunion", True))
        self.assertEqual(pick("clavicle_fracture_orif", "clavicle after failed nonoperative care"), ("nonunion", True))
        # A term that itself begins with a negation word is a real term.
        self.assertEqual(pick("tha_lateral", "lateral THA, no fusion"), ("standard_primary", True))


class TieTests(unittest.TestCase):
    def test_tie_prefers_the_default_and_is_not_a_match(self):
        example = brief(("long", False, ["much longer term"]), ("default", True, ["short"]))
        variant, matched = case_briefs.pick_variant(example, "short much longer term")
        self.assertEqual((variant["id"], matched), ("default", False))

    def test_tie_without_the_default_is_not_a_match(self):
        example = brief(("default", True, ["other"]), ("a", False, ["short"]), ("b", False, ["longer"]))
        variant, matched = case_briefs.pick_variant(example, "short longer")
        self.assertEqual((variant["id"], matched), ("b", False))

    def test_note_does_not_call_a_non_default_version_the_most_common(self):
        example = brief(("default", True, ["other"]), ("a", False, ["short"]), ("b", False, ["longer"]))
        for variant in example["variants"]:
            variant["label"] = variant["id"].upper()
        note = case_briefs.other_variant_note(example, example["variants"][2], False)
        self.assertIn("B", note)
        self.assertNotIn("most common", note)


if __name__ == "__main__":
    unittest.main()
