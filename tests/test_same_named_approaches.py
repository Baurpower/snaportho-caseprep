"""Two approaches with one name must never produce a question that cannot be answered."""
import unittest

from caseprep.services.approach_graph_selection import select_graph_approach
from tests.test_option_keeps_typed_text import _row, event, stream

AO = 'https://surgeryreference.aofoundation.org/proximal-femur/approach/'
NAILING = 'Approach for proximal femoral nailing'


def row(approach_id, name, aliases=(), sources=(), claims=0):
    made = _row(approach_id, name, aliases)
    made['packet'].update(sources=[{'url': AO + s} for s in sources], claims=[{}] * claims)
    return made


PLATE = row('proximal_femur_lateral', 'Lateral approach to the femur (thigh)', (), ('lateral',))
NAIL_A = row('proximal_femur_cephalomedullary_nail_entry', NAILING,
             ('cephalomedullary nail greater-trochanter entry',), ('nailing', 'trochanteric-entry'), 17)
NAIL_B = row('proximal_femur_nailing_entry', NAILING,
             ('trochanteric entry approach for cephalomedullary nailing',), ('nailing/', 'pin-placement'), 17)
OTHER_SOURCE = row('proximal_femur_other_nailing', NAILING, ('piriformis entry nailing',), ('piriformis',), 5)
PROMPTS = ('intertrochanteric nail', 'reverse obliquity intertroch long nail', 'intertrochanteric hip fracture ORIF')


def pick(prompt, *rows):
    return select_graph_approach(prompt, {'procedure_slug': 'intertrochanteric_hip_fracture_orif', 'candidates': list(rows)})[0]


class SameNamedApproachTests(unittest.IsolatedAsyncioTestCase):
    def test_one_approach_written_up_twice_is_offered_once(self):
        for rows in ((NAIL_A, NAIL_B, PLATE), (PLATE, NAIL_B, NAIL_A)):
            for prompt in PROMPTS[:2]:
                with self.subTest(prompt=prompt):
                    decision = pick(prompt, *rows)
                    self.assertEqual(decision['selected_approach_id'], 'proximal_femur_cephalomedullary_nail_entry')
                    self.assertEqual(decision['exclusion_reasons']['proximal_femur_nailing_entry'], 'duplicate_corridor')

    async def test_every_offered_choice_is_served(self):
        for rows in ([NAIL_A, NAIL_B, PLATE], [NAIL_A, OTHER_SOURCE, PLATE]):
            for prompt in PROMPTS:
                asked = event(await stream(prompt, rows), 'clarification')
                if asked is None:
                    continue
                labels = [o['label'] for o in asked['options']]
                self.assertEqual(len(labels), len(set(labels)))
                for option in asked['options']:
                    with self.subTest(option=option['prompt']):
                        events = await stream(option['prompt'], rows)
                        self.assertIsNone(event(events, 'clarification'))
                        coverage = event(events, 'header')['header']['approach_coverage']
                        self.assertTrue(option['label'].startswith(coverage['approach_name']))

    def test_different_approaches_that_share_a_name_get_their_own_labels(self):
        names = {a['approach_id']: a['name'] for a in pick('intertrochanteric nail', NAIL_A, OTHER_SOURCE)['approaches']}
        self.assertEqual(names['proximal_femur_other_nailing'], f'{NAILING} (piriformis entry nailing)')
        for approach_id, name in names.items():
            self.assertEqual(
                pick(f'intertrochanteric nail using the {name}', NAIL_A, OTHER_SOURCE)['selected_approach_id'], approach_id)


if __name__ == '__main__':
    unittest.main()
