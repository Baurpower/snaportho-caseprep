"""Brief pipeline v2: evidence cleanup, lint, review gate and mechanical repair.

Each test pins a failure found when the brief-v1 briefs were graded on 2026-12-10
(docs/caseprep-brief-grades.md). No API calls.
"""
from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from caseprep.services import case_briefs

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "briefs"))
import generate  # noqa: E402
import grade  # noqa: E402


def _item(text, cite=("D1",)):
    return {"text": text, "cite": list(cite)}


def _brief(status="ai_brief", **extra):
    return {
        "slug": "demo", "status": status, "generated_at": "2026-12-10T00:00:00Z", "evidence": {}, "gaps": ["Gap (F2)."],
        "common": {
            "plan": "Reattach the tendon to the ulnar tuberosity.",
            "indication": [_item("Complete rupture (D3, D4).")],
            "setup": [_item("Supine, arm board.", ["K"])],
            "approach": {"name": "Anterior", "incision": _item("Transverse at the crease.", ["K"]),
                         "intervals": [], "exposure": []},
            "steps": [{"title": "Reduce", "text": "Extend the proximal pole and flex the distal pole.", "cite": ["D2"]}],
            "decisions": [], "danger": [{"structure": "LABC nerve", "when": "Exposure", "protect": "Retract radially.",
                                         "cite": ["K"]}],
            "postop": {"immobilization": "", "weight_bearing": "", "motion": "", "dvt": "", "follow_up": "",
                       "red_flags": ["Numbness: neurapraxia per D18."], "ask_attending": [], "cite": ["D1"]},
            "must_know": [], "oral_questions": [],
        },
        "variants": [
            {"id": "a", "label": "A", "is_default": True, "match_terms": ["acute", "bennett"], "critical_moments": [
                {"step": "Dock on the ulnar tuberosity.", "check": "Supinated.", "mistake": "Anterior docking.",
                 "cite": ["D1"]}]},
            {"id": "b", "label": "B", "is_default": False, "match_terms": ["chronic", "bennett"], "critical_moments": []},
        ],
        **extra,
    }


class CleanTextTests(unittest.TestCase):
    def test_strips_leaked_ids_but_not_anatomy(self):
        self.assertEqual(case_briefs.clean_text("No better function (F4)."), "No better function.")
        self.assertEqual(case_briefs.clean_text("Sensory change (D23, D25)"), "Sensory change")
        self.assertEqual(case_briefs.clean_text("ED-ECRB per D18; EDC-ECRB per F14"), "ED-ECRB; EDC-ECRB")
        self.assertEqual(case_briefs.clean_text("A1 pulley, vitamin D3, C3-4"), "A1 pulley, vitamin D3, C3-4")

    def test_unwraps_repr_dict_strings(self):
        self.assertEqual(case_briefs.clean_text("{'text': 'Overcorrect to 8-10 degrees.', 'cite': ['D2', 'F7']}"),
                         "Overcorrect to 8-10 degrees.")
        self.assertEqual(case_briefs.clean_text("""{'text': "Don't flex.", 'cite': []}"""), "Don't flex.")


class ServingGateTests(unittest.TestCase):
    def _load(self, data):
        with patch.object(case_briefs, "_read", lambda directory, slug: data):
            return case_briefs.load_brief("demo")

    def test_needs_review_is_not_served(self):
        self.assertIsNone(self._load(_brief("needs_review")))

    def test_ai_brief_is_served_cleaned_with_ai_label(self):
        brief = self._load(_brief())
        self.assertEqual(brief["common"]["indication"][0]["text"], "Complete rupture.")
        self.assertEqual(brief["common"]["indication"][0]["cite"], ["D1"])  # cite arrays untouched
        self.assertEqual(brief["gaps"], ["Gap."])
        self.assertEqual(case_briefs.review_label(brief), case_briefs.REVIEW_LABEL)

    def test_human_reviewed_is_served_with_reviewer_label(self):
        brief = self._load(_brief("human_reviewed", reviewed_by="Dr. Baur"))
        self.assertIsNotNone(brief)
        self.assertEqual(case_briefs.review_label(brief), "Brief reviewed by Dr. Baur")


class EvidenceTests(unittest.TestCase):
    def test_structured_payload_items_are_readable_not_truncated_json(self):
        text = generate._flatten({"layer_name": "Deep", "what_user_should_know": "Identify the tendon layers.",
                                  "structures_at_risk": ["Saphenous branch"]})
        self.assertEqual(text, "Deep: Identify the tendon layers.; structures at risk: Saphenous branch")
        self.assertNotIn("{", text)

    def test_boilerplate_lines_are_dropped(self):
        rows = generate.build_evidence("quadriceps_tendon_repair")["rows"]
        texts = {r["text"].lower() for r in rows}
        self.assertFalse(texts & generate.BOILERPLATE)
        self.assertFalse([r for r in rows if r["kind"] == "certified:night_before_review_checklist"])

    def test_overrides_drop_and_replace(self):
        pelvis = generate.build_evidence("pelvis_ring_fracture_orif")
        self.assertFalse([r for r in pelvis["rows"] if "Kocher-Langenbeck (posterior approach)" in r["text"]])
        self.assertTrue(pelvis["dropped"])
        self.assertTrue([r for r in pelvis["rows"] if "corona mortis" in r["text"].lower()])  # shared content kept
        acetab = generate.build_evidence("acetabulum_fracture_orif_anterior")
        corrected = [r for r in acetab["rows"] if r["kind"].endswith("+corrected")]
        self.assertTrue(corrected)
        self.assertTrue(all("LFCN" in r["text"] for r in corrected))
        self.assertEqual(corrected[0]["source"], ["Reviewer correction"])

    def test_every_override_still_matches_its_evidence(self):
        """An override that matches nothing is a silent no-op; fail so it gets updated."""
        overrides = json.loads(generate.OVERRIDES.read_text())
        for slug, ov in overrides.items():
            if slug.startswith("_"):
                continue
            with self.subTest(slug=slug):
                self.assertTrue(ov.get("note"))
                ev = generate.build_evidence(slug)
                for match in ov.get("drop") or []:
                    self.assertTrue(any(match in d.lower() for d in ev["dropped"]), f"drop '{match}' matched nothing")
                corrected = {r["text"] for r in ev["rows"] if r["kind"].endswith("+corrected")}
                for rep in ov.get("replace") or []:  # one correction may fix duplicated evidence lines
                    self.assertIn(generate._clean(rep["text"]), corrected, f"replace '{rep['match']}' matched nothing")


class WriterOutputTests(unittest.TestCase):
    def test_object_where_string_belongs_is_unwrapped(self):
        schema = {"type": "string"}
        self.assertEqual(generate._coerce({"text": "Plan.", "cite": ["D2"]}, schema), "Plan.")

    def test_lint_strips_ids_and_flags_k_and_shared_terms(self):
        data, warnings = generate.lint({"common": _brief()["common"], "variants": _brief()["variants"]})
        self.assertEqual(data["common"]["postop"]["red_flags"][0], "Numbness: neurapraxia.")
        self.assertTrue(any("stripped evidence ids" in w for w in warnings))
        self.assertIn("common.danger[0]: K (writer's own knowledge) outside setup/approach/steps", warnings)
        self.assertFalse(any(w.startswith("common.setup") for w in warnings))
        self.assertIn("match term 'bennett' is in variants a and b", warnings)

    def test_new_briefs_start_unserved(self):
        self.assertIn('"status": "needs_review"', Path(generate.__file__).read_text())


def _issue(location, quote, fix, severity="critical", confidence="high"):
    return {"severity": severity, "confidence": confidence, "location": location, "quote": quote,
            "problem": "x", "fix": fix}


class RepairTests(unittest.TestCase):
    def test_status_gate(self):
        self.assertEqual(grade.status_from_grade({"verdict": "ship", "issues": []}), "ai_brief")
        self.assertEqual(grade.status_from_grade(
            {"verdict": "ship_after_fixes", "issues": [_issue("x", "q", "f", "major", "medium")]}), "ai_brief")
        self.assertEqual(grade.status_from_grade(
            {"verdict": "ship_after_fixes", "issues": [_issue("x", "q", "f", "major", "high")]}), "needs_review")
        self.assertEqual(grade.status_from_grade({"verdict": "ship", "issues": [_issue("x", "q", "f")]}),
                         "needs_review")
        self.assertEqual(grade.status_from_grade({"verdict": "rework", "issues": []}), "needs_review")

    def test_apply_fixes_by_field_type(self):
        brief = copy.deepcopy(_brief())
        result = {"issues": [
            _issue("common.plan", "ulnar tuberosity", "ulnar aspect of the radial tuberosity"),
            _issue("common.steps[0]", "Reduce: Extend the proximal pole and flex the distal pole",
                   "Flex the proximal pole and extend the distal pole"),
            _issue("variants[0].critical_moments[0]", "STEP: Dock on the ulnar tuberosity.",
                   "Dock on the ulnar aspect of the radial tuberosity."),
            _issue("variants[1].match_terms", "bennett", "", "major", "high"),
            _issue("variants[0].critical_moments[0]", "Supinated. | MISTAKE: Anterior", "x"),  # spans fields
            _issue("common.must_know[3]", "anything", "x"),  # bad location
            _issue("common.setup[0]", "Supine", "Prone", "minor", "high"),  # minor: not auto-applied
        ]}
        applied, skipped = grade.apply_fixes(brief, result)
        self.assertEqual(len(applied), 4)
        self.assertEqual(len(skipped), 2)
        self.assertEqual(brief["common"]["plan"], "Reattach the tendon to the ulnar aspect of the radial tuberosity.")
        self.assertEqual(brief["common"]["steps"][0]["text"], "Flex the proximal pole and extend the distal pole.")
        self.assertEqual(brief["variants"][0]["critical_moments"][0]["step"],
                         "Dock on the ulnar aspect of the radial tuberosity.")
        self.assertEqual(brief["variants"][1]["match_terms"], ["chronic"])
        self.assertEqual(brief["common"]["setup"][0]["text"], "Supine, arm board.")
        self.assertEqual(brief["variants"][0]["critical_moments"][0]["check"], "Supinated.")


if __name__ == "__main__":
    unittest.main()
