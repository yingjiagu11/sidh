import unittest
from sidh.strict_pilot import audit_ok,edits_ok,reference,output_refs
class StrictTests(unittest.TestCase):
 def test_critical_issue_always_rejects(self):
  a={k:True for k in ['source_aligned','output_scope_correct','instruction_complete','no_answer_leakage']};a['critical_issues']=['Wrong column']
  self.assertFalse(audit_ok(a))
 def test_false_flag_rejects(self):
  self.assertFalse(audit_ok({'source_aligned':False,'critical_issues':[]}))
 def test_partial_edits_reject(self):
  self.assertFalse(edits_ok({'output_cells':output_refs()},{'edits':[{'sheet':'Sheet1','cell':'O5'}]}))
 def test_reference_blank_zero_and_last_row(self):
  a={'sheets':{'Sheet1':{'I20':{'value':0},'N5':{'value':0},'N6':{'value':999}}}}
  r=reference(a);self.assertEqual(r['O5'],'Repeat');self.assertEqual(r['O6'],'Unique');self.assertEqual(r['O7'],'')
 def test_numeric_evidence_representation(self):
  from sidh.strict_pilot import evidence_value_matches
  self.assertTrue(evidence_value_matches(15.0,'15'))
  self.assertFalse(evidence_value_matches(15.0,'16'))
  self.assertFalse(evidence_value_matches('015','15'))
