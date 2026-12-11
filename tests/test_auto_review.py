import unittest
from sidh.auto_review import classify_reply, op_confirmation, references, numeric_inputs, judge, mutation_plan, table_cells


def post(n, author, aid=None, text='', attachments=()):
    return {'n': n, 'author': author, 'author_id': aid if aid is not None else hash(author) % 10**6,
            'text': text, 'attachments': [{'attachment_id': a} for a in attachments]}


def snap(cells):
    out = {}
    for (sheet, addr), v in cells.items():
        out.setdefault(sheet, {})[addr] = v
    return {'sheets': out}


def num(v, formula=None, typ='n'):
    return {'type': typ, 'value': v, 'formula': None if formula is None else {'text': formula}, 'cache_present': True}


class ReplyTests(unittest.TestCase):
    def test_negated_success_is_not_confirmation(self):
        for text in ['This never worked for me.', "It hasn't worked yet.",
                     'It hasn’t really worked.', 'It is not solved.',
                     'This is not perfect.', 'That never actually worked']:
            with self.subTest(text=text):
                self.assertEqual(classify_reply(text)[0], 'negative')

    def test_round012_misses_are_not_confirmations(self):
        # Reply patterns that were auto-kept or mislabelled confirmed in the 500-pair screen.
        for text in ["Thanks, but I couldn't get it to work", "I tried it and it wouldn't work",
                     'Thanks for replying. the formula is nearly there.',
                     'almost perfect but Del Schedule under 4 Jan is error',
                     'Indeed it is working but when i extended the formula it shows GREEN, it should not reshow',
                     'your first option worked well, however the words with a space are not recognised',
                     'Your solution works for this example but in my case the codes can be in many columns']:
            with self.subTest(text=text):
                self.assertEqual(classify_reply(text)[0], 'negative')

    def test_counterfactual_praise_is_positive(self):
        self.assertEqual(classify_reply('Thanks a ton! I would have never solved this.. huge time saver!!')[0], 'positive')
        self.assertEqual(classify_reply("I'd never have worked that out, it works perfectly")[0], 'positive')

    def test_classification(self):
        self.assertEqual(classify_reply('Awesome, works perfectly. Thanks!')[0], 'positive')
        self.assertEqual(classify_reply('Thanks, but it gives #VALUE! here')[0], 'negative')
        self.assertEqual(classify_reply('Not working for me')[0], 'negative')
        self.assertEqual(classify_reply('I am getting an error, see screenshot')[0], 'negative')
        self.assertEqual(classify_reply('Thanks! The only bit it doesn\'t do is exclude fulfilled orders')[0], 'negative')
        self.assertEqual(classify_reply('ok')[0], 'neutral')
        # Follow-up questions and incidental words do not negate a confirmation.
        self.assertEqual(classify_reply('Works perfectly. What if I want it from another workbook?')[0], 'positive')
        self.assertEqual(classify_reply('Brilliant, problem solved, but I still have to study it')[0], 'positive')
        # Courtesy thanks, partial fixes and untested replies are not confirmations.
        self.assertEqual(classify_reply('Thankyou AliGW.')[0], 'thanks_only')
        self.assertEqual(classify_reply('This works partly, it averages the wrong dates')[0], 'negative')
        self.assertEqual(classify_reply("Thanks, I'll try your methodology")[0], 'negative')
        self.assertEqual(classify_reply('thanks, but when i pasted this it is giving "NA" error')[0], 'negative')
        self.assertEqual(classify_reply('Thank you for solution, but i need it in VBA.')[0], 'negative')


class OpConfirmationTests(unittest.TestCase):
    def thread(self, *posts):
        return {'posts': list(posts)}

    def test_confirmed_directly_after(self):
        t = self.thread(post(1, 'op', 1, 'help', [10]), post(2, 'helper', 2, 'see file', [11]), post(3, 'op', 1, 'Perfect, thank you!'))
        self.assertEqual(op_confirmation(t, 11)['label'], 'confirmed')

    def test_intervening_answer_needs_credit(self):
        t = self.thread(post(1, 'op', 1, 'help', [10]), post(2, 'helper', 2, 'file', [11]),
                        post(3, 'other', 3, 'try =SUM(A1:A3)'), post(4, 'op', 1, 'Thanks, that works'))
        self.assertEqual(op_confirmation(t, 11)['label'], 'unattributed')
        t['posts'][3]['text'] = 'Thanks Helper and Other, that works'
        self.assertEqual(op_confirmation(t, 11)['label'], 'confirmed')

    def test_rejections(self):
        base = [post(1, 'op', 1, 'help', [10]), post(2, 'helper', 2, 'file', [11])]
        self.assertEqual(op_confirmation(self.thread(*base), 11)['label'], 'no_op_reply')
        self.assertEqual(op_confirmation(self.thread(*base, post(3, 'op', 1, "It doesn't work")), 11)['label'], 'op_negative')
        self.assertEqual(op_confirmation(self.thread(*base), 10)['label'], 'op_is_candidate_author')
        self.assertEqual(op_confirmation(self.thread(*base), 99)['label'], 'candidate_post_missing')


class ReferenceTests(unittest.TestCase):
    def test_cells_ranges_sheets_and_strings(self):
        s = snap({})
        cells, bad = references('SUM(A1:A3)+\'My Data\'!$B$2+Data!C1+LOG10(D4)+COUNTIF(E1,"X9")', 'S', s, {})
        self.assertEqual(set(cells), {('S', 'A1'), ('S', 'A2'), ('S', 'A3'), ('My Data', 'B2'), ('Data', 'C1'), ('S', 'D4'), ('S', 'E1')})
        self.assertEqual(bad, [])

    def test_whole_column_uses_present_cells(self):
        s = snap({('S', 'A1'): num(1.0), ('S', 'A7'): num(2.0), ('S', 'B1'): num(3.0)})
        cells, _ = references('SUM(A:A)', 'S', s, {})
        self.assertEqual(set(cells), {('S', 'A1'), ('S', 'A7')})

    def test_structured_reference(self):
        t = {'tbl': {'sheet': 'D', 'ref': 'A1:C4', 'header': 1, 'totals': 0, 'columns': ['Date', 'Name', 'Qty']}}
        cells, bad = references('SUMPRODUCT((Tbl[Name]<>"")*Tbl[[#Data],[Qty]])+Missing[X]', 'S', snap({}), t)
        self.assertEqual(set(cells), {('D', f'{c}{r}') for c in 'BC' for r in (2, 3, 4)})
        self.assertEqual(bad, ['Missing[X]'])
        self.assertEqual(table_cells(t['tbl'], '[Date]:[Name]'), [('D', f'{c}{r}') for c in 'AB' for r in (2, 3, 4)])

    def test_transitive_numeric_inputs(self):
        s = snap({('S', 'A1'): num(2.0), ('S', 'A2'): num('x', typ='s'), ('S', 'B1'): num(4.0, 'A1*2'),
                  ('S', 'C1'): num(5.0, 'B1+A3'), ('S', 'A3'): num(1.0)})
        inputs, _ = numeric_inputs(s, [('S', 'C1')], {})
        self.assertEqual(inputs, [('S', 'A1'), ('S', 'A3')])


class JudgeTests(unittest.TestCase):
    out = [('S', 'C1')]
    shipped = snap({('S', 'C1'): num(5.0, 'A1*2')})

    def test_error_alone_does_not_count_as_response(self):
        err = snap({('S', 'C1'): num('#VALUE!', 'A1*2', 'e')})
        result = judge(self.out, self.shipped, self.shipped,
                       [err, self.shipped, self.shipped], [], [])
        self.assertEqual(result['verdict'], 'reject')
        self.assertIn('insensitive_to_inputs', result['reasons'])
        self.assertEqual(result['error_free_variants'], 2)

    def test_other_output_error_disqualifies_variant(self):
        original = snap({('S', 'C1'): num(5.0, 'A1*2'), ('S', 'D1'): num(2.0, 'A1')})
        broken = snap({('S', 'C1'): num(6.0, 'A1*2'), ('S', 'D1'): num('#N/A', 'A1', 'e')})
        result = judge([('S','C1'),('S','D1')], original, original, [broken,original], [], [])
        self.assertEqual(result['verdict'], 'reject')
        self.assertIn('insensitive_to_inputs', result['reasons'])

    def test_existing_error_cannot_be_auto_kept(self):
        original = snap({('S', 'C1'): num('#VALUE!', 'A1*2', 'e')})
        changed = snap({('S', 'C1'): num(7.0, 'A1*2')})
        result = judge(self.out, original, original, [changed], [], [])
        self.assertEqual(result['verdict'], 'reject')
        self.assertIn('original_output_errors', result['reasons'])

    def test_pass_and_failures(self):
        changed = snap({('S', 'C1'): num(7.0, 'A1*2')})
        self.assertEqual(judge(self.out, self.shipped, self.shipped, [changed], [], [])['verdict'], 'pass')
        r = judge(self.out, self.shipped, snap({('S', 'C1'): num(6.0, 'A1*2')}), [changed], [], [])
        self.assertIn('reproduce_mismatch', r['reasons'])
        self.assertIn('insensitive_to_inputs', judge(self.out, self.shipped, self.shipped, [self.shipped], [], [])['reasons'])
        err = snap({('S', 'C1'): num('#VALUE!', 'A1*2', 'e')})
        self.assertIn('mutation_new_errors', judge(self.out, self.shipped, self.shipped, [err, err], [], [])['reasons'])
        some = judge(self.out, self.shipped, self.shipped, [err, changed], [], [])
        self.assertEqual(some['verdict'], 'pass')
        self.assertIn('mutation_errors_some_variants', some['flags'])
        self.assertIn('no_numeric_inputs', judge(self.out, self.shipped, self.shipped, None, [], [])['reasons'])

    def test_no_engine_and_no_outputs(self):
        self.assertEqual(judge(self.out, self.shipped, None, None, [], [])['verdict'], 'needs_engine')
        self.assertEqual(judge([], self.shipped, None, None, [], [])['reasons'], ['no_formula_outputs'])

    def test_mutation_plan_deterministic_and_changes_values(self):
        s = snap({('S', f'A{i}'): num(float(i)) for i in range(1, 11)})
        inputs = [('S', f'A{i}') for i in range(1, 11)]
        a, b = mutation_plan(s, inputs, 7), mutation_plan(s, inputs, 7)
        self.assertEqual(a, b)
        for plan in a:
            for addr, v in plan['S'].items():
                self.assertNotEqual(v, s['sheets']['S'][addr]['value'])


if __name__ == '__main__':
    unittest.main()
