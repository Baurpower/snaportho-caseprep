"""A prompt that names two operations: which one is the case?

The answer is known from how each prompt is built ("{planned}, prior {other}"), so nobody has
to label it. New wording that goes wrong: add a template here.
"""
from __future__ import annotations

import unittest

from caseprep.services.case_briefs import load_brief, pick_variant, uncovered_notice
from tests.test_option_keeps_typed_text import resolve

OPERATIONS = {
    "tka": "TKA",
    "tha_posterior": "posterior THA",
    "rotator_cuff_repair": "rotator cuff repair",
    "reverse_shoulder_arthroplasty": "RSA",
    "total_shoulder_arthroplasty": "TSA",
    "acl_reconstruction": "ACL reconstruction",
    "meniscus_repair": "meniscus repair",
    "carpal_tunnel_release": "open carpal tunnel release",
    "trigger_finger_release": "trigger finger release",
    "distal_radius_fracture_orif": "distal radius ORIF",
    "hip_hemiarthroplasty": "hip hemiarthroplasty",
    "ankle_fracture_orif": "ankle ORIF",
    "tibial_plateau_fracture_orif": "tibial plateau ORIF",
    "acdf": "ACDF",
    "olecranon_fracture_orif": "olecranon ORIF",
    "patella_fracture_orif": "patella ORIF",
    "clavicle_fracture_orif": "clavicle ORIF",
    "lisfranc_orif": "lisfranc ORIF",
    "scaphoid_fracture_orif": "scaphoid ORIF",
    "pilon_ankle_fracture_orif": "pilon ORIF",
    "calcaneus_fracture_orif": "calcaneus ORIF",
    "hallux_valgus_correction": "bunionectomy",
    "proximal_humerus_fracture_orif": "proximal humerus ORIF",
    "tibial_shaft_im_nail": "tibial shaft IM nail",
    "intertrochanteric_hip_fracture_orif": "intertrochanteric ORIF",
}
# {p} is the case, {q} is not.
TEMPLATES = (
    "{p}, prior {q}",
    "{p}, history of {q}",
    "{p}, s/p {q} 2019",
    "{p}, contralateral {q} last year",
    "{p}, not {q}",
    "prior {q}, now {p}",
    "s/p {q}, here for {p}",
    "{p} after {q}",
    "{p} instead of {q}",
    "{p} for failed {q}",
    "68F for left {p}. PMH: {q} in 2015",
    "{p}. Had a {q} 3 years ago",
    "{p}, remote {q}",
    "{p}, old {q}",
    "{p}, PSH {q}",
    "{p} s/p ipsilateral {q}",
    "{p} status-post {q}",
    "{q} last year, {p} tomorrow",
    "{p} tomorrow, {q} next week",
    "{p} without {q}",
    "{p} (prior {q})",
    "{p}, prior {q}, prior {q} on the other side",
    "{p}, no plan for {q}",
    "{p}, underwent {q} in childhood",
    "{p}, previous left {q}",
    "{p}, {q} 2 yrs ago",
    "{p} after failed prior {q}",
    "right {p} hx {q}",
    "{p}, {q} as a teenager",
    "{p}. Already had {q}",
    "{p}. History significant for {q}.",
    "{p}, has done well since {q}",
    "{p} first case, {q} second case",
    "{p}, healed {q}",
    "{p}, {q} at outside hospital",
    "{p} ({q} 2011)",
    "72M {p}, PSHx: {q}",
    "{p}, {q} on the opposite side",
    "{p}, declined {q}",
    "{p} rather than a {q}",
    "{p} sp {q}",
    "{p} in patient with previous {q}",
    "{p} with a prior {q}",
)


class PlannedOperationTests(unittest.TestCase):
    def pairs(self, offset: int):
        items = list(OPERATIONS.items())
        for i, (slug, name) in enumerate(items):
            step = 1 + (offset + i) % (len(items) - 1)
            yield slug, name, items[(i + step) % len(items)][1]

    def test_the_planned_operation_wins(self):
        for offset, template in enumerate(TEMPLATES):
            for slug, planned, other in self.pairs(offset):
                prompt = template.format(p=planned, q=other)
                with self.subTest(prompt=prompt):
                    result = resolve(prompt)
                    self.assertEqual((result["procedure_slug"], result["requires_clarification"]), (slug, False))

    def test_a_comparison_is_asked_about(self):
        for offset in range(0, 24, 5):
            for _slug, one, two in self.pairs(offset):
                with self.subTest(one=one, two=two):
                    self.assertTrue(resolve(f"{one} vs {two}")["requires_clarification"])

    def test_context_that_is_not_a_second_case(self):
        for prompt, slug in (
            ("infection after TKA", "revision_tka"),
            ("manipulation after TKA", "tka"),
            ("hardware removal after ankle ORIF", "ankle_fracture_orif"),
            ("periprosthetic distal femur fracture, prior TKA", "distal_femur_periprosthetic_orif"),
            ("periprosthetic hip fracture after THA", "periprosthetic_hip_fracture_orif"),
            ("revision TKA after prior TKA", "revision_tka"),
            ("TKA after failed conservative treatment", "tka"),
            ("femoral neck fracture, hip hemi", "hip_hemiarthroplasty"),
            ("proximal humerus fracture, RSA", "reverse_shoulder_arthroplasty"),
            ("RSA for proximal humerus fracture", "reverse_shoulder_arthroplasty"),
            ("hip hemi for femoral neck fracture", "hip_hemiarthroplasty"),
            ("hemi for proximal humerus fracture", "proximal_humerus_fracture_orif"),
            ("ORIF for proximal humerus fracture", "proximal_humerus_fracture_orif"),
            ("failed hip hemi to THA", "tha_posterior"),
            ("ankle ORIF, not trimalleolar", "ankle_fracture_orif"),
            ("72 year old THA", "tha_posterior"),
            ("3 week old distal radius fracture ORIF", "distal_radius_fracture_orif"),
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual(resolve(prompt)["procedure_slug"], slug)

    def test_history_at_another_joint_gives_no_notice(self):
        brief = load_brief("tka")
        for prompt, expected in (("TKA, prior failed rotator cuff repair", False), ("TKA, history of revision ACDF", False),
                                 ("TKA for failed meniscus repair", True)):
            with self.subTest(prompt=prompt):
                self.assertEqual(bool(uncovered_notice(brief, pick_variant(brief, prompt)[0], prompt)), expected)


class ClassifierCallTests(unittest.TestCase):
    def test_a_tapped_approach_asks_the_classifier_once(self):
        from procedure_registry import resolve_procedure

        calls = []

        class Client:
            @property
            def chat(self):
                calls.append(1)
                raise RuntimeError("offline")

        import contextlib
        import io
        from unittest import mock
        for prompt, expected in (("zzz surgery using the Lateral approach", 1), ("zzz surgery", 1), ("TKA using the Medial approach", 0),
                                 ("TKA, prior zzz surgery", 0)):
            calls.clear()
            with self.subTest(prompt=prompt), contextlib.redirect_stdout(io.StringIO()), \
                    mock.patch("llm_client.make_llm_client", Client):
                resolve_procedure(prompt, openai_client=Client())
                self.assertEqual(len(calls), expected)


if __name__ == "__main__":
    unittest.main()
