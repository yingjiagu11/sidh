import unittest
from _fixtures import workbook
from sidh.grounded_harness import segments,resolve_evidence,audit_issues
from sidh.expanded_oracles import oracle
class GroundingTests(unittest.TestCase):
 def test_quotes_preserved_without_generation(self):
  text='[POST 1]\nHe said "A\\B" exactly.\n\n[POST 2]\nCopy down.';parts=segments(text)
  self.assertEqual(resolve_evidence(['S001'],parts),['He said "A\\B" exactly.'])
  self.assertTrue(all(p['text'] in text for p in parts))
 def test_fake_or_duplicate_id_rejected(self):
  for ids in [['S999'],['S001','S001'],[]]:
   with self.assertRaises(ValueError):resolve_evidence(ids,segments('Source'))
 def test_auditor_cannot_quote_private_contract_as_task(self):
  audit={'source_aligned':True,'no_answer_leakage':True,'critical_issues':[],'checks':[{'requirement_id':'R1','satisfied':True,'task_quote':'surname initial','reason':''}]}
  self.assertEqual(audit_issues(audit,{'instruction':'Look up each full name.'},[{'id':'R1'}]),['unsupported_audit_quote:R1'])
 def test_missing_check_blocks(self):
  audit={'source_aligned':True,'no_answer_leakage':True,'critical_issues':[],'checks':[]}
  self.assertIn('incomplete_or_duplicate_requirement_checks',audit_issues(audit,{'instruction':'x'},[{'id':'R1'}]))
 def test_arrears_exact_division_no_extra_payment(self):
  task={'sheet':'S','oracle':'arrears','rows':list(range(2,9))};book={'sheets':{'S':{'F1':{'value':12000},'F2':{'value':2000}}}}
  self.assertEqual(list(oracle(task,book)['S'].values()),[2000]*6+[''])
 def test_zero_and_negative_copy(self):
  task={'sheet':'S','oracle':'single_value','rows':[3,4]};book={'sheets':{'S':{'A3':{'value':-7},'C4':{'value':0}}}}
  self.assertEqual(oracle(task,book)['S'],{'D3':-7,'D4':0})
 def test_cumulative_tiers_at_boundary(self):
  t={'sheet':'S','oracle':'tiers'};v={'A9':51,'B3':'50','B4':'250','C3':100,'C4':50,'C5':25}
  self.assertEqual(oracle(t,{'sheets':{'S':{k:{'value':v} for k,v in v.items()}}})['S']['B9'],5050)
 def test_latest_nonmatching_test_never_falls_back(self):
  v={'C6':'X','D5':'A','B11':'A','C11':'X','D11':'C','B12':'A','C12':'X'}
  book={'sheets':{'S':{a:{'value':x} for a,x in v.items()}}}
  self.assertEqual(oracle({'sheet':'S','oracle':'latest_test_count'},book)['S']['E6'],1)
 def test_rolling_excludes_current_month(self):
  v={'B1':2}
  for i,c in enumerate('BCDEFGHIJKLM',1):v[c+'3']=i;v[c+'4']=i
  book={'sheets':{'S':{a:{'value':x} for a,x in v.items()}}}
  self.assertEqual(oracle({'sheet':'S','oracle':'rolling_three'},book)['S']['B6'],12)
 def test_wallet_requires_both_conditions_and_keeps_negative(self):
  v={'D3':'Claim Fulfilled','E3':'Reward Credit','I3':5000,'H3':6000,'D4':'Pending','E4':'Reward Credit','I4':100}
  book={'sheets':{'S':{a:{'value':x} for a,x in v.items()}}}
  self.assertEqual(oracle({'sheet':'S','oracle':'wallet','rows':[3,4]},book)['S'],{'G3':-1000,'G4':0})
 def test_repair_is_bounded_when_auditor_keeps_rejecting(self):
  import tempfile,shutil
  from pathlib import Path
  from sidh.grounded_harness import evaluate
  class FakeClient:
   def __init__(self):self.calls=0
   def call(self,role,payload,instructions,schema):
    self.calls+=1
    if role=='grounded_auditor':return {'source_aligned':False,'no_answer_leakage':True,'checks':[{'requirement_id':'OUTPUT_SCOPE','satisfied':False,'task_quote':'','reason':'missing'}],'critical_issues':['missing scope']}
    return {'admit':True,'instruction':'Do it.','reason':'','evidence_ids':['S001'],'output_cells':[{'sheet':'Sheet1','cell':'O5'}]}
  with tempfile.TemporaryDirectory() as temp:
   root=Path(temp);workbook(root/'initial.xlsx');task={'id':'bounded','initial':'initial.xlsx','source_text':'Check the number.','scope_note':'Output O5','contract':'Output O5','admissible':True,'sheet':'Sheet1','output_cells':[{'sheet':'Sheet1','cell':'O5'}]};client=FakeClient()
   row=evaluate(client,task,root,root/'run','unused-soffice')
   self.assertEqual(client.calls,4);self.assertEqual(len(row['attempts']),2);self.assertFalse(row['admitted'])
