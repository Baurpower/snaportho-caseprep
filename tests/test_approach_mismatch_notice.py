"""The brief says so when it describes another approach than the selected one."""
from __future__ import annotations

import json
import unittest

from caseprep.approach_library import ApproachLibrary
from caseprep.services import case_briefs
from procedure_registry import REGISTRY
from tests.test_no_version_fits import case_brief, essentials_note
from tests.test_option_keeps_typed_text import CTR_ROWS, _row, stream

HEMI = [_row("lateral_hardinge_hip", "Direct lateral hip approach (Hardinge/transgluteal)"),
        _row("hip_anterolateral_watson_jones", "Anterolateral hip approach (Watson-Jones)")]
NAIL = [_row("proximal_femur_limited_lateral", "Limited lateral approach for implant insertion in the proximal femur"),
        _row("proximal_femur_cephalomedullary_nail_entry", "Approach for proximal femoral nailing")]
SERVING = {"authored_packet", "procedure_id_alias", "authored_v3_agent_review_pending"}


def case_text(payload, variant_id=None):
    wanted = variant_id or payload["selected_variant_id"]
    return next(v["your_case"] for v in payload["variants"] if v["id"] == wanted)


class MismatchNoticeTests(unittest.IsolatedAsyncioTestCase):
    async def test_watson_jones_hemi_says_the_brief_is_hardinge(self):
        events = await stream("hip hemi using the Anterolateral hip approach (Watson-Jones)", HEMI)
        text = case_text(case_brief(events))
        self.assertTrue(text.startswith('Heads up: the selected approach is "Anterolateral hip approach (Watson-Jones)"'), text)
        self.assertIn("Direct lateral (Hardinge)", text)
        self.assertIn("No version of this brief covers it", text)
        self.assertIn("the selected approach is", essentials_note(events))

    async def test_matching_approach_has_no_notice(self):
        events = await stream("hip hemi using the Direct lateral hip approach (Hardinge/transgluteal)", HEMI)
        payload = case_brief(events)
        self.assertNotIn("selected approach", case_text(payload))
        self.assertNotIn("selected approach", essentials_note(events))
        # Switching to the posterior version in the app shows the notice there.
        self.assertIn("selected approach", case_text(payload, "posterior_approach"))

    async def test_points_to_the_version_that_does_cover_it(self):
        payload = case_brief(await stream(
            "intertrochanteric ORIF using the Limited lateral approach for implant insertion in the proximal femur", NAIL))
        label = next(v["label"] for v in payload["variants"] if v["id"] == "shs")
        self.assertIn(f'Switch to the "{label}" version', case_text(payload))
        self.assertNotIn("selected approach", case_text(payload, "shs"))

    async def test_combines_with_the_revision_notice(self):
        payload = case_brief(await stream(
            "revision hip hemi using the Anterolateral hip approach (Watson-Jones)", HEMI))
        text = case_text(payload)
        self.assertIn("You asked for a revision", text)
        self.assertIn("selected approach is", text)
        self.assertEqual(text.count("Heads up"), 1)
        self.assertEqual(text.count("Confirm the plan with your attending"), 1)

    async def test_notice_is_also_sent_alone(self):
        payload = case_brief(await stream("hip hemi using the Anterolateral hip approach (Watson-Jones)", HEMI))
        stored = {v["id"]: v["your_case"] for v in case_briefs.load_brief("hip_hemiarthroplasty")["variants"]}
        for variant in payload["variants"]:
            self.assertEqual(variant["your_case"], f"{variant['notice']} {stored[variant['id']]}")
        payload = case_brief(await stream("hip hemi using the Direct lateral hip approach (Hardinge/transgluteal)", HEMI))
        self.assertNotIn("notice", next(v for v in payload["variants"] if v["id"] == "cemented"))

    async def test_stored_brief_is_untouched_and_no_approach_means_no_notice(self):
        await stream("hip hemi using the Anterolateral hip approach (Watson-Jones)", HEMI)
        brief = case_briefs.load_brief("hip_hemiarthroplasty")
        self.assertFalse(any("Heads up" in v["your_case"] for v in brief["variants"]))
        self.assertIsNone(case_briefs.approach_notice(brief, brief["variants"][0], None, None))
        self.assertIsNone(case_briefs.approach_notice(brief, brief["variants"][0], "not_reviewed", "New approach"))

    def test_brief_approach_names_are_not_cut_mid_bracket(self):
        for slug, rows in FitTableTests.table.items():
            brief = case_briefs.load_brief(slug)
            for variant in brief["variants"]:
                for approach_id in rows:
                    text = case_briefs.approach_notice(brief, variant, approach_id, "X") or ""
                    self.assertEqual(text.count("("), text.count(")"), text)

    async def test_carpal_tunnel_follows_the_technique(self):
        for prompt in ("open carpal tunnel release", "endoscopic carpal tunnel release"):
            self.assertNotIn("selected approach", case_text(case_brief(await stream(prompt, CTR_ROWS))))


class FitTableTests(unittest.TestCase):
    table = json.loads((case_briefs.ROOT / "approach_fit.json").read_text(encoding="utf-8"))["procedures"]

    def test_versions_exist(self):
        for slug, rows in self.table.items():
            known = {v["id"] for v in case_briefs.load_brief(slug)["variants"]} | {"*"}
            for approach_id, versions in rows.items():
                self.assertLessEqual(set(versions), known, f"{slug} {approach_id}")

    def test_every_selectable_library_approach_is_reviewed(self):
        library = ApproachLibrary()
        aliases, missing = library.procedure_id_alias_map(), []
        for definition in REGISTRY:
            slug = definition.slug
            if not case_briefs.load_brief(slug):
                continue
            ids = {slug, *aliases.get(slug, [])}
            for mapping in library.mappings():
                if mapping["procedure_id"] not in ids or mapping.get("mapping_status") not in SERVING:
                    continue
                packet = library.get(mapping["approach_id"]) or {}
                if packet.get("content_status") in (None, "source_indexed", "coverage_gap"):
                    continue
                if mapping["approach_id"] not in self.table.get(slug, {}):
                    missing.append((slug, mapping["approach_id"]))
        self.assertEqual(missing, [], "add these to approach_fit.json")


if __name__ == "__main__":
    unittest.main()
