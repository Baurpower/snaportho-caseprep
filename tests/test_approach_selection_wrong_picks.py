"""2026-12-17 audit: prompts where the graph picker chose a clearly wrong approach.

Rows mirror the live approved graph (names, mapping statuses and conditions as served).
Each test names the wrong pick it guards against.
"""
import unittest

from caseprep.services.approach_graph_selection import select_graph_approach

AUTH = 'authored_packet'
LEGACY = 'legacy_review_required'
PENDING = 'authored_v3_agent_review_pending'
ALIAS = 'procedure_id_alias'


def _response(slug, rows):
    """rows: (approach_id, name, [(status, condition), ...][, aliases])"""
    return {'procedure_slug': slug, 'status': 'available', 'candidates': [{
        'approach_id': row[0], 'content_hash': 'h',
        'packet': {'approach_id': row[0], 'name': row[1], 'aliases': list(row[3]) if len(row) > 3 else []},
        'mappings': [{'mapping_status': st, 'condition': cond} for st, cond in row[2]],
    } for row in rows]}


def _pick(prompt, response):
    return select_graph_approach(prompt, response)[0]


def _ids(decision):
    return [a['approach_id'] for a in decision['approaches']]


SCH = _response('supracondylar_humerus_fracture_pediatric', [
    ('pediatric_distal_humerus_anterior_neurovascular', 'Pediatric anterior approach to the distal humerus',
     [(AUTH, 'A persistently dysvascular limb or defined nerve-entrapment needs exploration')]),
    ('pediatric_distal_humerus_medial', 'Pediatric medial approach to the distal humerus',
     [(AUTH, 'A mini-open exposure is chosen for safe medial crossed-pin placement')]),
])
REVISION = _response('revision_tha', [
    ('hip_extended_trochanteric_osteotomy', 'Extended trochanteric osteotomy (ETO) of the femur',
     [(AUTH, 'A well-fixed femoral stem or cement mantle must be removed')]),
    ('hip_periprosthetic_posterolateral', 'Posterolateral approach to the hip (periprosthetic)',
     [(AUTH, 'Revision hip arthroplasty is performed posteriorly')]),
    ('hip_trochanteric_osteotomy', 'Trochanteric osteotomy for hip exposure (periprosthetic)',
     [(AUTH, 'Improved acetabular and proximal femoral exposure is required')]),
])
DISTAL_RADIUS = _response('distal_radius_fracture_orif', [
    ('approach_wrist_dorsal', 'Dorsal distal forearm',
     [(PENDING, ''), (LEGACY, 'dorsal fragment or dorsal plate or dorsal comminution or dorsal approach indicated')]),
    ('approach_wrist_volar_distal_henry', 'Palmar / volar modified Henry (FCR)', [(PENDING, ''), (LEGACY, '')]),
    ('distal_radius_modified_henry', 'Modified Henry volar approach to the distal radius (FCR)',
     [(AUTH, 'Most volar-displaced or reducible distal-radius fractures requiring volar plating')]),
    ('distal_radius_ulnar_palmar', 'Ulnar-palmar approach to the distal radius',
     [(AUTH, 'A lunate-facet, sigmoid-notch, volar-ulnar, DRUJ fragment needs direct fixation')]),
])
TRIMAL = _response('trimalleolar_ankle_orif', [
    ('distal_tibia_posterolateral', 'Posterolateral approach to the distal tibia',
     [(AUTH, 'Posterior malleolus and fibula can be treated through one posterolateral incision')]),
    ('distal_tibia_posteromedial', 'Posteromedial approach to the distal tibia',
     [(AUTH, 'A posteromedial posterior-malleolus fragment requires direct reduction')]),
    ('malleolus_lateral_fibula', 'Lateral approach to the fibula and lateral malleolus',
     [(AUTH, 'A lateral-malleolar or high-fibular fracture is plated')]),
    ('malleolus_medial_anterior', 'Anterior medial approach to the medial malleolus',
     [(AUTH, 'A medial-malleolar fracture needs open reduction')]),
    ('malleolus_posterolateral_volkmann', 'Posterolateral approach to the Volkmann fragment',
     [(AUTH, 'A Volkmann posterior-malleolar fragment is reduced under direct vision')]),
])
HUMERAL_SHAFT = _response('humeral_shaft_fracture_orif', [
    ('approach_humerus_anterolateral_distal', 'Anterolateral humeral shaft (after Henry)', [(PENDING, ''), (LEGACY, '')]),
    ('humeral_shaft_antegrade_transdeltoid_entry', 'Anterolateral transdeltoid approach for antegrade humeral nailing',
     [(AUTH, 'A humeral shaft fracture is stabilized with an antegrade intramedullary nail')]),
    ('humeral_shaft_posterior_triceps_split', 'Posterior triceps-split approach to the humeral shaft',
     [(AUTH, 'A distal-half humeral shaft fracture is plated posteriorly')]),
])
PILON = _response('pilon_ankle_fracture_orif', [
    ('distal_tibia_anterolateral', 'Anterolateral approach to the distal tibia',
     [(AUTH, 'Anterior or anterolateral articular injury and lateral metaphyseal comminution')]),
    ('distal_tibia_anteromedial', 'Anteromedial approach to the distal tibia',
     [(AUTH, 'Medial and central plafond injury')]),
    ('distal_tibia_anteromedial_anterolateral', 'Anteromedial and anterolateral approaches to the distal tibia',
     [(AUTH, 'A tibial pilon fracture is best approached anteriorly, with both windows')]),
])
THA_POSTERIOR = _response('tha_posterior', [
    ('hip_periprosthetic_direct_anterior', 'Direct anterior approach to the hip (periprosthetic)', [(ALIAS, '')]),
])
THA_ANTERIOR = _response('tha_anterior', [
    ('hip_periprosthetic_direct_anterior', 'Direct anterior approach to the hip (periprosthetic)',
     [(AUTH, 'Total hip arthroplasty is performed through an anterior intermuscular interval')]),
])
FEMUR_NAIL = _response('femoral_shaft_im_nail', [
    ('femur_antegrade_piriformis_entry', 'Antegrade femoral nailing through a piriformis entry', [(AUTH, 'A piriformis start')]),
    ('femur_antegrade_trochanteric_entry', 'Antegrade femoral nailing through a trochanteric entry', [(AUTH, 'A trochanter start')]),
    ('femur_retrograde_nailing_entry', 'Retrograde nailing approach to the femur',
     [(AUTH, 'A femoral shaft or distal femoral fracture is stabilized with a retrograde nail')]),
])
ACETABULUM_POSTERIOR = _response('acetabulum_fracture_orif_posterior', [
    ('acetabulum_extended_iliofemoral', 'Extended iliofemoral approach to the acetabulum',
     [(AUTH, 'A complex pattern cannot be reduced through a less-extensile approach')]),
    ('acetabulum_trochanteric_flip_osteotomy', 'Trochanteric flip osteotomy for acetabular exposure',
     [(AUTH, 'Cranial, anterior, or intra-articular visualization exceeds the posterior exposure')]),
    ('approach_lower_ext_pelvis_acetabulum_posterior_kocher_langenbeck', 'Posterior acetabular approach (Kocher-Langenbeck)',
     [(LEGACY, ''), (AUTH, 'Posterior wall or posterior column exposure is required')]),
])
PERIPROSTHETIC = _response('periprosthetic_hip_fracture_orif', [
    ('hip_periprosthetic_kocher_langenbeck', 'Kocher-Langenbeck approach to the acetabulum (periprosthetic)',
     [(AUTH, 'A periprosthetic acetabular or posterior column fracture needs posterior exposure')],
     ['posterior approach to the acetabulum']),
    ('hip_periprosthetic_posterolateral', 'Posterolateral approach to the hip (periprosthetic)',
     [(AUTH, 'A periprosthetic femoral fracture or revision needs posterior exposure of the hip and femur')],
     ['posterior approach to the hip', 'Southern/Moore approach']),
])
DISTAL_HUMERUS = _response('distal_humerus_fracture_orif', [
    ('distal_humerus_posterior_paratricipital', 'Posterior paratricipital approach to the distal humerus',
     [(AUTH, 'An extra-articular or simple intra-articular distal-humerus fracture with the triceps left on')]),
    ('distal_humerus_posterior_triceps_split', 'Posterior triceps-splitting approach', [(AUTH, 'An open injury already splitting the triceps')]),
    ('distal_humerus_transolecranon', 'Transolecranon approach to the distal humerus',
     [(AUTH, 'A complex intra-articular fracture requires maximal direct visualization')]),
])


class WrongPickTests(unittest.TestCase):
    def test_routine_supracondylar_never_gets_the_neurovascular_exploration(self):
        decision = _pick('supracondylar humerus fracture', SCH)
        self.assertIsNone(decision['selected_approach_id'])
        self.assertEqual(decision['exclusion_reasons']['pediatric_distal_humerus_anterior_neurovascular'],
                         'unusual_corridor_not_requested')
        decision = _pick('pediatric supracondylar humerus fracture pulseless', SCH)
        self.assertEqual(decision['selected_approach_id'], 'pediatric_distal_humerus_anterior_neurovascular')

    def test_revision_tha_is_the_revision_corridor_not_an_eto(self):
        decision = _pick('revision THA for loosening', REVISION)
        self.assertEqual(decision['selected_approach_id'], 'hip_periprosthetic_posterolateral')
        # Naming the ETO makes it a real option, but not a silent pick over the corridor.
        decision = _pick('revision THA with ETO', REVISION)
        self.assertNotEqual(decision['selected_approach_id'], 'hip_trochanteric_osteotomy')
        self.assertIn('hip_extended_trochanteric_osteotomy', _ids(decision))

    def test_fracture_description_words_do_not_name_the_approach(self):
        decision = _pick('distal radius fracture with dorsal comminution', DISTAL_RADIUS)
        self.assertNotEqual(decision['selected_approach_id'], 'approach_wrist_dorsal')
        decision = _pick('dorsally angulated distal radius fracture volar plate', DISTAL_RADIUS)
        self.assertEqual(decision['selected_approach_id'], 'distal_radius_modified_henry')
        # The legacy restatement of the authored Henry packet is offered once.
        self.assertNotIn('approach_wrist_volar_distal_henry', _ids(_pick('distal radius ORIF', DISTAL_RADIUS)))

    def test_posterior_malleolus_narrows_instead_of_picking_posteromedial(self):
        decision = _pick('trimalleolar ankle fracture posterior malleolus fixation', TRIMAL)
        self.assertIsNone(decision['selected_approach_id'])
        self.assertEqual(sorted(_ids(decision)), [
            'distal_tibia_posterolateral', 'distal_tibia_posteromedial', 'malleolus_posterolateral_volkmann'])
        decision = _pick('trimalleolar ankle fracture posterolateral approach', TRIMAL)
        self.assertEqual(sorted(_ids(decision)), ['distal_tibia_posterolateral', 'malleolus_posterolateral_volkmann'])

    def test_named_corridor_beats_options_that_add_an_unrequested_technique(self):
        self.assertEqual(_pick('humeral shaft fracture anterolateral', HUMERAL_SHAFT)['selected_approach_id'],
                         'approach_humerus_anterolateral_distal')
        self.assertEqual(_pick('pilon fracture anterolateral approach', PILON)['selected_approach_id'],
                         'distal_tibia_anterolateral')
        self.assertEqual(_pick('pilon fracture anteromedial approach', PILON)['selected_approach_id'],
                         'distal_tibia_anteromedial')
        # Every option adds a technique: that is a real choice, not a tie-break.
        self.assertEqual(_pick('femoral shaft fracture IM nail', FEMUR_NAIL)['status'], 'choice_required')

    def test_lone_unusual_or_other_bone_option_is_not_auto_selected(self):
        perthes = _response('perthes_disease_surgery', [
            ('proximal_femur_surgical_hip_dislocation', 'Surgical hip dislocation (Ganz) approach',
             [(AUTH, 'Perthes disease with subluxation or hinging needs full femoral head access')]),
        ])
        self.assertIsNone(_pick('perthes disease', perthes)['selected_approach_id'])
        self.assertEqual(_pick('perthes surgical hip dislocation', perthes)['selected_approach_id'],
                         'proximal_femur_surgical_hip_dislocation')
        plateau = _response('tibial_plateau_fracture_orif', [
            ('tibia_straight_lateral_proximal_fibula', 'Straight lateral approach to the proximal fibula',
             [(AUTH, 'A proximal-fibular or proximal-tibiofibular injury needs direct exposure')]),
        ])
        decision = _pick('lateral tibial plateau with fibular head fracture', plateau)
        self.assertIsNone(decision['selected_approach_id'])
        self.assertEqual(decision['approaches'], [])

    def test_tha_side_comes_from_the_procedure(self):
        for prompt in ('THA', 'anterolateral THA', 'posterior THA'):
            self.assertIsNone(_pick(prompt, THA_POSTERIOR)['selected_approach_id'], prompt)
        self.assertEqual(_pick('direct anterior THA', THA_ANTERIOR)['selected_approach_id'],
                         'hip_periprosthetic_direct_anterior')

    def test_injury_descriptor_uses_reviewed_conditions(self):
        self.assertEqual(_pick('posterior wall acetabular fracture', ACETABULUM_POSTERIOR)['selected_approach_id'],
                         'approach_lower_ext_pelvis_acetabulum_posterior_kocher_langenbeck')

    def test_same_corridor_in_one_label_is_not_an_extra_side(self):
        # "Posterolateral" is not penalised as an extra side next to "posterior"; with nothing
        # else to tell the acetabular and femoral corridors apart, the resident chooses.
        self.assertNotEqual(_pick('periprosthetic hip fracture posterior approach', PERIPROSTHETIC)['selected_approach_id'],
                            'hip_periprosthetic_kocher_langenbeck')

    def test_eponym_and_technique_vocabulary(self):
        self.assertEqual(_pick('distal humerus fracture triceps split', DISTAL_HUMERUS)['selected_approach_id'],
                         'distal_humerus_posterior_triceps_split')
        self.assertEqual(_pick('distal humerus fracture olecranon osteotomy', DISTAL_HUMERUS)['selected_approach_id'],
                         'distal_humerus_transolecranon')
        self.assertEqual(_pick('distal humerus fracture triceps sparing', DISTAL_HUMERUS)['selected_approach_id'],
                         'distal_humerus_posterior_paratricipital')


class LocalPathWrongPickTests(unittest.TestCase):
    """Procedures outside the graph pilot use the local playbook path (2026-12-17 prod probe)."""

    def test_rotator_cuff_repair_never_defaults_to_the_reverse_arthroplasty_corridor(self):
        from caseprep.pipelines.approach_prep import build_approach_prep

        def decision(prompt):
            return build_approach_prep(prompt, 'rotator_cuff_repair', None)['decision']

        for prompt in ('rotator cuff repair', 'arthroscopic rotator cuff repair', 'RCR', 'massive rotator cuff tear'):
            d = decision(prompt)
            self.assertIsNone(d.get('selected_approach_id'), prompt)
            self.assertEqual(d.get('approaches'), [], prompt)
        self.assertEqual(decision('mini open rotator cuff repair')['selected_approach_id'],
                         'approach_shoulder_lateral_deltoid_split')
        self.assertEqual(decision('open rotator cuff repair with deltopectoral approach')['selected_approach_id'],
                         'approach_shoulder_deltopectoral')



class NamedSideNotOfferedTests(unittest.TestCase):
    """The only main option left must not be served when the prompt names a different side."""

    def test_revision_hip_with_a_side_the_graph_lacks_gets_no_approach(self):
        for prompt in ('redo anterolateral THA', 'redo anterior THA', 'revision THA anterolateral approach',
                       'lateral THA revision'):
            with self.subTest(prompt=prompt):
                decision = _pick(prompt, REVISION)
                self.assertIsNone(decision['selected_approach_id'])
                self.assertEqual(decision['approaches'], [])  # not a question made of add-ons only

    def test_matching_or_unnamed_side_still_picks_it(self):
        for prompt in ('revision THA', 'revision posterior THA', 'revision THA posterolateral'):
            with self.subTest(prompt=prompt):
                self.assertEqual(_pick(prompt, REVISION)['selected_approach_id'], 'hip_periprosthetic_posterolateral')

    def test_a_named_add_on_is_still_served(self):
        self.assertEqual(_pick('redo anterior THA using the Extended trochanteric osteotomy (ETO) of the femur',
                               REVISION)['selected_approach_id'], 'hip_extended_trochanteric_osteotomy')


if __name__ == '__main__':
    unittest.main()
