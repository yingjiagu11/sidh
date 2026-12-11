import unittest
from sidh.multi_span_harness import instruction_fragments,audit_issues
class FragmentAuditTests(unittest.TestCase):
 def test_offsets_roundtrip(self):
  text=' First condition. Another condition.\n\nThird: use 0.5 and Sheet1!A1.'
  for p in instruction_fragments(text):self.assertEqual(text[p['start']:p['end']],p['text'])
 def test_nonadjacent_evidence_is_allowed(self):
  spec={'instruction':'Output A1. Preserve inputs. Return zero when no match.'}
  a={'source_aligned':True,'no_answer_leakage':True,'critical_issues':[],'checks':[{'requirement_id':'R1','satisfied':True,'instruction_fragment_ids':['I001','I003']}]}
  self.assertEqual(audit_issues(a,spec,[{'id':'R1'}]),[])
 def test_bad_ids_or_empty_evidence_reject(self):
  for ids in [['S001'],['I001','I001'],[]]:
   a={'source_aligned':True,'no_answer_leakage':True,'critical_issues':[],'checks':[{'requirement_id':'R1','satisfied':True,'instruction_fragment_ids':ids}]}
   self.assertTrue(audit_issues(a,{'instruction':'Output A1.'},[{'id':'R1'}]))
 def test_citing_real_fragment_does_not_override_false_check(self):
  a={'source_aligned':True,'no_answer_leakage':True,'critical_issues':[],'checks':[{'requirement_id':'R1','satisfied':False,'instruction_fragment_ids':['I001']}]}
  self.assertIn('unsatisfied:R1',audit_issues(a,{'instruction':'Output A1.'},[{'id':'R1'}]))
 def test_formula_leak_rejected_without_model(self):
  from sidh.multi_span_harness import audit_task
  import tempfile
  class NeverCall:
   def call(self,*args,**kwargs):raise AssertionError('Model should not be called')
  with tempfile.TemporaryDirectory() as d:
   a,issues=audit_task(NeverCall(),{}, {}, {'instruction':'Use =SUM(A1:A3).'},d)
   self.assertEqual(issues,['solution_formula_leakage'])
 def test_commission_threshold_and_exclusion(self):
  from sidh.expanded_oracles import oracle
  v={}
  for i in range(2,8):v['A'+str(i)]=100;v['B'+str(i)]=0
  v.update({'B2':50,'B3':100,'B4':100,'C4':'x'})
  b={'sheets':{'S':{a:{'value':x} for a,x in v.items()}}}
  self.assertEqual(oracle({'sheet':'S','oracle':'excluded_commission'},b)['S']['E10'],6.25)
 def test_average_weights_observations_and_zero(self):
  from sidh.expanded_oracles import oracle
  v={'I7':2018,'J7':2019}
  for i in range(8,32):v['C'+str(i)]=2020;v['D'+str(i)]=100
  v.update({'C8':2018,'D8':0,'C9':2018,'D9':6,'C10':2019,'D10':3})
  b={'sheets':{'S':{a:{'value':x} for a,x in v.items()}}}
  self.assertEqual(oracle({'sheet':'S','oracle':'year_average'},b)['S']['I9'],3)
 def test_ytd_january_boundary_keeps_prior_year_only_in_itd(self):
  from sidh.expanded_oracles import oracle
  from sidh.pair_audit import snapshot
  from pathlib import Path
  from datetime import datetime
  serial=lambda year,month,day:(datetime(year,month,day)-datetime(1899,12,30)).days
  values={'B3':serial(2026,1,31)}
  for row in range(7,21):values[f'B{row}']=serial(2027,1,1);values[f'C{row}']=0
  values.update({'B7':serial(2025,12,31),'C7':175,'B18':serial(2026,1,15),'C18':58})
  b={'sheets':{'Sheet1':{a:{'value':v} for a,v in values.items()}}};t={'sheet':'Sheet1','oracle':'ytd_itd'}
  self.assertEqual(oracle(t,b)['Sheet1'],{'F9':58,'G9':233})
  b['sheets']['Sheet1']['B3']['value']=46023;b['sheets']['Sheet1']['C18']['value']=0
  self.assertEqual(oracle(t,b)['Sheet1'],{'F9':0,'G9':175})
 def test_clears_dependency_cache_but_preserves_formula(self):
  from sidh.batch_native import invalidate_formula_caches
  from sidh.pair_audit import snapshot
  from pathlib import Path
  import tempfile
  from openpyxl import Workbook
  from _fixtures import cached_values
  with tempfile.TemporaryDirectory() as d:
   source=Path(d)/'source.xlsx';book=Workbook();sheet=book.active;sheet.title='Sheet1';sheet['B2']=100
   for row in range(2,8):sheet[f'D{row}']='=B2'
   book.save(source);book.close();cached_values(source,{f'D{row}':100 for row in range(2,8)})
   dst=Path(d)/'fresh.xlsx';count=invalidate_formula_caches(source,dst);before=snapshot(source);after=snapshot(dst)
   self.assertGreaterEqual(count,6)
   self.assertEqual(before['sheets']['Sheet1']['D2']['formula'],after['sheets']['Sheet1']['D2']['formula'])
   self.assertFalse(after['sheets']['Sheet1']['D2']['cache_present'])
   self.assertEqual(after['sheets']['Sheet1']['B2']['value'],100)
