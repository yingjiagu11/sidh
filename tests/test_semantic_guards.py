import tempfile,unittest
from pathlib import Path
from sidh.semantic_guards import explicit_issues
from sidh.guarded_interface import audit_task
class SemanticGuards(unittest.TestCase):
 def test_opposite_case_is_rejected(self):
  self.assertIn('explicit_case_sensitivity_contradiction',explicit_issues('comparisons case-insensitive.','comparisons case-sensitive.'))
 def test_correct_case_is_allowed(self):
  self.assertEqual([],explicit_issues('comparisons case-insensitive.','comparisons case-insensitive.'))
 def test_negation_not_mistaken_for_contradiction(self):
  self.assertEqual([],explicit_issues('comparisons case-insensitive.','Avoid comparisons case-sensitive.'))
 def test_mixed_contract_not_globally_judged(self):
  self.assertEqual([],explicit_issues('Name matching case-insensitive; ID matching case-sensitive.','ID matching case-sensitive.'))
 def test_subjects_not_conflated(self):
  self.assertEqual([],explicit_issues('role matching case-insensitive.','other matching case-sensitive.'))
 def test_arithmetic_formula_directive(self):
  self.assertIn('explicit_solution_formula_directive',explicit_issues('', 'Use =E5/(1-$I$5/100) in F5.'))
 def test_function_formula_directive(self):
  self.assertIn('explicit_solution_formula_directive',explicit_issues('', 'Enter the formula =SUM(A1:A3).'))
 def test_task_math_not_rejected(self):
  self.assertEqual([],explicit_issues('', 'Find price so (price-cost)/price equals the target margin.'))
 def test_no_model_call_on_local_rejection(self):
  def forbidden(*a):raise AssertionError('Should not call model')
  task={'contract':'comparisons case-insensitive.','output_cells':[]}
  with tempfile.TemporaryDirectory() as d:
   audit,issues,reqs=audit_task(forbidden,task,{}, {'instruction':'comparisons case-sensitive.'},Path(d))
   self.assertTrue(issues);self.assertTrue((Path(d)/'semantic-guard.json').exists())
if __name__=='__main__':unittest.main()
