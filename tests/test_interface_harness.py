"""No-network checks for the round-013 audit interface fixes."""
import json, sys, tempfile, unittest
from pathlib import Path
from sidh import interface_harness as h

ROOT = Path(__file__).resolve().parents[1]
from _fixtures import TASKS, workbook


class ContractSplitTests(unittest.TestCase):
    def test_contracts_lose_exactly_the_three_conventions(self):
        for t in TASKS:
            semantic, conventions = h.split_contract(t['instruction'])
            with self.subTest(task=t['id']):
                self.assertEqual(set(conventions), h.CONVENTION_SENTENCES)
                self.assertTrue(semantic)
                ids = [r['id'] for r in h.requirements({'contract': t['instruction'], 'output_cells': t['output_cells']})]
                self.assertEqual(ids, [f'R{i + 1}' for i in range(len(semantic))] + ['OUTPUT_SCOPE'])

    def test_fallback_pattern_and_semantic_sentences(self):
        semantic, conventions = h.split_contract('Count blanks in A1:A9. Use canonical Excel formula syntax, comma-separated.')
        self.assertEqual(semantic, ['Count blanks in A1:A9.'])
        self.assertEqual(len(conventions), 1)

    def test_solver_prompt_carries_the_conventions(self):
        sys.path.insert(0, str(ROOT / 'scripts'))
        from run_pipeline011 import SOLVER_PROMPT
        for phrase in h.SOLVER_CONVENTION_PHRASES:
            self.assertIn(phrase, SOLVER_PROMPT)


class FeedbackTests(unittest.TestCase):
    def test_repair_feedback_carries_text_and_reason(self):
        reqs = [{'id': 'R1', 'text': 'Return 0 when nothing matches.'}, {'id': 'R2', 'text': 'Match case-insensitively.'}]
        audit = {'checks': [{'requirement_id': 'R1', 'satisfied': False, 'reason': 'no-match behaviour missing'},
                            {'requirement_id': 'R2', 'satisfied': True, 'reason': 'ok'}]}
        fb = h.repair_feedback(audit, ['unsatisfied:R1', 'source_mismatch'], reqs)
        self.assertEqual(fb['unsatisfied_requirements'], [{'requirement_id': 'R1', 'requirement': 'Return 0 when nothing matches.',
                                                           'auditor_reason': 'no-match behaviour missing'}])
        self.assertEqual(fb['other_issues'], ['source_mismatch'])


class EvaluateFlowTests(unittest.TestCase):
    """Drive evaluate() with a scripted model to check what each role is shown."""

    def run_flow(self, mode):
        task = next(t for t in TASKS if t['id'] == 'synthetic-ratings')
        task = {**task, 'contract': task['instruction'], 'source_text': '[POST 1]\nI need ratings by size.\n',
                'scope_note': 'bounded subtask'}
        semantic, _ = h.split_contract(task['contract'])
        seen = []
        drafts = iter(['Rate B1:B30 into C1:C30.', 'Rate each nonnegative integer in B1:B30 into C1:C30 using the bands.'])

        def call(folder, name, role, payload, instructions, schema):
            seen.append((role, payload, instructions))
            if role.endswith('curator') or role.endswith('repair'):
                return {'admit': True, 'instruction': next(drafts), 'reason': '', 'evidence_ids': ['S001'],
                        'output_cells': task['output_cells']}
            first = sum(r == 'fragment_auditor' for r, _, _ in seen) == 1
            ids = [r['id'] for r in payload['requirements']]
            return {'source_aligned': True, 'no_answer_leakage': True, 'critical_issues': [],
                    'checks': [{'requirement_id': i, 'satisfied': not (first and i == 'R1'), 'reason': 'bands not stated',
                                'instruction_fragment_ids': ['I001']} for i in ids]}

        def trial(task_, root, folder, instruction, soffice):
            seen.append(('solver', {'instruction': instruction}, ''))
            return {'solved': True, 'executions': [], 'edits_valid': True}

        with tempfile.TemporaryDirectory() as d:
            workbook(Path(d) / task['initial'])
            row = h.evaluate(call, trial, task, Path(d), Path(d) / task['id'], None, mode)
        return row, seen, semantic

    def test_repair_mode(self):
        row, seen, semantic = self.run_flow('repair')
        roles = [r for r, _, _ in seen]
        self.assertEqual(roles, ['interface_curator', 'fragment_auditor', 'interface_repair', 'fragment_auditor', 'solver'])
        self.assertNotIn('host_requirements', seen[0][1])
        audit_payload = seen[1][1]
        for c in h.CONVENTION_SENTENCES:
            self.assertNotIn(c, audit_payload['private_contract'])
            self.assertNotIn(c, json.dumps(audit_payload['requirements']))
        feedback = seen[2][1]['audit_feedback']['unsatisfied_requirements']
        self.assertEqual(feedback, [{'requirement_id': 'R1', 'requirement': semantic[0], 'auditor_reason': 'bands not stated'}])
        self.assertNotIn('private_contract', seen[2][1])
        self.assertEqual(set(seen[4][1]), {'instruction'})
        self.assertTrue(row['admitted'] and row['solved'])

    def test_upfront_mode_shows_semantic_requirements_only(self):
        _, seen, semantic = self.run_flow('upfront')
        shown = [r['text'] for r in seen[0][1]['host_requirements']]
        self.assertEqual(shown, semantic)
        self.assertIn(h.CURATOR_UPFRONT, seen[0][2])


if __name__ == '__main__':
    unittest.main()
