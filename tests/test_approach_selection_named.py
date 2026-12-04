"""Regression tests for the 2026-12 CasePrep audit: named approaches and payload gating."""
import json
from pathlib import Path

from caseprep.pipelines.approach_prep import build_approach_prep
from caseprep.services.approach_graph_selection import select_graph_approach
from caseprep.services.approach_payload_gate import gate_payload_to_approach

ROOT = Path(__file__).resolve().parents[1]


def _response(slug, rows):
    return {'procedure_slug': slug, 'status': 'available', 'candidates': [{
        'approach_id': approach_id, 'content_hash': 'h',
        'packet': {'approach_id': approach_id, 'name': name, 'aliases': list(aliases)},
        'mappings': [{'mapping_status': 'authored_packet', 'condition': ''}],
    } for approach_id, name, aliases in rows]}


DISTAL_RADIUS = _response('distal_radius_fracture_orif', [
    ('approach_wrist_dorsal', 'Dorsal approach to the wrist', ()),
    ('distal_radius_modified_henry', 'Modified Henry (FCR) volar approach', ('volar FCR approach',)),
    ('distal_radius_dorsal_spanning_plate', 'Dorsal spanning bridge plate', ()),
    ('distal_ulna_direct_ulnar', 'Direct ulnar approach to the distal ulna', ()),
])
FEMUR = _response('femoral_shaft_fracture_orif', [
    ('femur_antegrade_trochanteric_entry', 'Antegrade trochanteric entry nail', ()),
    ('pediatric_femoral_shaft_lateral_open', 'Pediatric lateral femoral shaft plating', ()),
    ('femoral_shaft_external_fixator_pin_locations', 'Femoral external fixator pin locations', ()),
    ('femur_retrograde_entry', 'Retrograde femoral nail entry', ()),
])
HEMI = _response('hip_hemiarthroplasty', [
    ('approach_lower_ext_hip_posterior_moore_southern', 'Posterior (Moore/Southern) approach', ()),
    ('hip_anterior_smith_petersen', 'Anterior (Smith-Petersen) approach', ('direct anterior approach',)),
    ('lateral_hardinge_hip', 'Direct lateral (Hardinge) approach', ()),
])


def _ids(decision):
    return [a['approach_id'] for a in decision['approaches']]


def test_partial_approach_words_select_or_narrow():
    decision, packets = select_graph_approach('volar plate ORIF distal radius', DISTAL_RADIUS)
    assert decision['selected_approach_id'] == 'distal_radius_modified_henry'
    assert packets and packets[0]['approach_id'] == 'distal_radius_modified_henry'
    decision, _ = select_graph_approach('antegrade IM nail femoral shaft fracture', FEMUR)
    assert decision['selected_approach_id'] == 'femur_antegrade_trochanteric_entry'


def test_contradicting_options_are_excluded():
    decision, _ = select_graph_approach('femoral shaft fracture ORIF', FEMUR)
    reasons = decision['exclusion_reasons']
    assert reasons['pediatric_femoral_shaft_lateral_open'] == 'pediatric_option_for_adult_case'
    assert reasons['femoral_shaft_external_fixator_pin_locations'] == 'pin_safe_zone_not_requested'
    decision, _ = select_graph_approach('distal radius ORIF', DISTAL_RADIUS)
    assert decision['exclusion_reasons']['distal_ulna_direct_ulnar'] == 'different_site'
    decision, _ = select_graph_approach('volar plate distal radius', DISTAL_RADIUS)
    assert 'approach_wrist_dorsal' in decision['exclusion_reasons']


def test_other_bone_region_is_excluded_unless_asked_for():
    plateau = _response('tibial_plateau_fracture_orif', [
        ('tibia_straight_lateral_proximal_fibula', 'Straight lateral approach to the proximal fibula', ()),
    ])
    decision, _ = select_graph_approach('lateral tibial plateau ORIF', plateau)
    assert decision['status'] == 'unavailable'
    assert decision['exclusion_reasons'] == {'tibia_straight_lateral_proximal_fibula': 'different_region'}
    decision, _ = select_graph_approach('lateral tibial plateau ORIF using tibia_straight_lateral_proximal_fibula', plateau)
    assert decision['selected_approach_id'] == 'tibia_straight_lateral_proximal_fibula'
    olecranon = _response('olecranon_fracture_orif', [
        ('proximal_forearm_posterior_ulna', 'Posterior approach to the proximal ulna', ()),
    ])
    assert _ids(select_graph_approach('olecranon fracture tension band wiring', olecranon)[0]) == ['proximal_forearm_posterior_ulna']


def test_negation_and_unnamed_prompts_never_auto_select():
    assert select_graph_approach('hemiarthroplasty not direct anterior', HEMI)[0]['status'] == 'choice_required'
    assert select_graph_approach('hip hemiarthroplasty', HEMI)[0]['status'] == 'choice_required'


def _hemi_payload():
    return json.loads((ROOT / 'data/caseprep/procedures/hip_hemiarthroplasty/certified_payload.json').read_text())


def test_hardinge_payload_withheld_for_another_approach():
    payload = _hemi_payload()
    prep = build_approach_prep('hemiarthroplasty femoral neck fracture direct anterior approach',
                               'hip_hemiarthroplasty', payload, graph_response=HEMI)
    assert prep['coverage']['approach_id'] == 'hip_anterior_smith_petersen'
    gated = gate_payload_to_approach(payload, prep)
    assert gated is not payload and gated['approach_gate']['status'] == 'withheld_other_approach'
    served = json.dumps({k: gated[k] for k in ('must_know_anatomy', 'surgical_approach_anatomy', 'structures_at_risk',
                                                'danger_zones', 'attending_pimp_questions', 'common_mistakes',
                                                'procedure_overview')}).lower()
    assert 'hardinge' not in served and 'gluteus medius' not in served
    assert gated['procedure_overview']  # The indication sentence survives.
    assert payload['attending_pimp_questions']  # Original payload untouched.


def test_payload_kept_for_its_own_or_unspecific_approach():
    payload = _hemi_payload()
    prep = build_approach_prep('hardinge hemiarthroplasty', 'hip_hemiarthroplasty', payload, graph_response=HEMI)
    assert prep['coverage']['approach_id'] == 'lateral_hardinge_hip'
    assert gate_payload_to_approach(payload, prep) is payload
    prep = build_approach_prep('hip hemiarthroplasty', 'hip_hemiarthroplasty', payload, graph_response=HEMI)
    assert gate_payload_to_approach(payload, prep) is payload  # Nothing selected yet.
    generic = {'approach_id': 'distal_radius_fracture_orif', 'approach_name': 'Distal Radius Fracture ORIF',
               'must_know_anatomy': ['x']}
    prep = build_approach_prep('volar plate ORIF distal radius', 'distal_radius_fracture_orif', generic,
                               graph_response=DISTAL_RADIUS)
    assert gate_payload_to_approach(generic, prep) is generic


import unittest  # noqa: E402  CI runs `python -m unittest discover`.


class NamedApproachSelectionTests(unittest.TestCase):
    def test_partial_approach_words_select_or_narrow(self):
        test_partial_approach_words_select_or_narrow()

    def test_contradicting_options_are_excluded(self):
        test_contradicting_options_are_excluded()

    def test_other_bone_region_is_excluded_unless_asked_for(self):
        test_other_bone_region_is_excluded_unless_asked_for()

    def test_negation_and_unnamed_prompts_never_auto_select(self):
        test_negation_and_unnamed_prompts_never_auto_select()

    def test_hardinge_payload_withheld_for_another_approach(self):
        test_hardinge_payload_withheld_for_another_approach()

    def test_payload_kept_for_its_own_or_unspecific_approach(self):
        test_payload_kept_for_its_own_or_unspecific_approach()
