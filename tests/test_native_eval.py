import copy,json,tempfile,unittest
from pathlib import Path
from sidh.native_eval import compare_snapshot,compile_review

def c(v,formula=None,cache=True):return {'type':'n','value':v,'formula':formula,'cache_present':cache}
class NativeEvaluatorTests(unittest.TestCase):
 def setUp(self):
  self.a={'sheets':{'S':{'A1':c(2),'B1':c(0)}},'external_links':False,'macro_binary':False}
  self.m={'sheet_names':['S'],'checks':[{'sheet':'S','cell':'B1','expected':c(4),'require_formula':True}], 'mutable_cells':[{'sheet':'S','cell':'B1'}]}
  self.b=copy.deepcopy(self.a);self.b['sheets']['S']['B1']=c(4,{'text':'A1*2','attributes':{}})
 def test_matching_cache_is_never_final_score(self):
  r=compare_snapshot(self.b,self.a,self.m)
  self.assertTrue(r['cached_checks_pass']);self.assertIsNone(r['formal_score'])
 def test_hardcoded_answer_rejected(self):
  self.b['sheets']['S']['B1']=c(4)
  self.assertFalse(compare_snapshot(self.b,self.a,self.m)['cached_checks_pass'])
 def test_protected_input_rejected(self):
  self.b['sheets']['S']['A1']=c(99)
  self.assertFalse(compare_snapshot(self.b,self.a,self.m)['cached_checks_pass'])
 def test_missing_cache_rejected(self):
  self.b['sheets']['S']['B1']['cache_present']=False
  self.assertFalse(compare_snapshot(self.b,self.a,self.m)['cached_checks_pass'])
 def test_sheet_removal_rejected(self):
  self.b['sheets']={}
  self.assertFalse(compare_snapshot(self.b,self.a,self.m)['cached_checks_pass'])
 def test_pending_review_cannot_compile(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'review.json').write_text(json.dumps({'status':'pending'}))
   with self.assertRaisesRegex(ValueError,'not approved'):compile_review(p,p/'out')

class CompileTests(unittest.TestCase):
 def fixture(self,folder):
  import shutil
  from sidh.native_eval import filehash
  from openpyxl import Workbook
  from _fixtures import cached_values
  book=Workbook();sheet=book.active;sheet.title='Sheet1'
  sheet['A1']=2;sheet['A2']=3;sheet['B1']=0;book.save(folder/'1.xlsx')
  sheet['B1']='=A1+A2';book.save(folder/'2.xlsx');book.close()
  cached_values(folder/'2.xlsx',{'B1':5})
  source={'thread_id':'TEST_ONLY_SYNTHETIC','url':None,'candidate_pair':{'op':1,'candidate':2}}
  (folder/'source.json').write_text(json.dumps(source))
  review={'status':'approved','reviewer':'TEST_FIXTURE_NOT_HUMAN','rationale':'Synthetic compiler test only',
          'instruction':'Add A1 and A2 into B1 on Sheet1.','source_sha256':filehash(folder/'source.json'),
          'initial_sha256':filehash(folder/'1.xlsx'),'target_sha256':filehash(folder/'2.xlsx'),
          'checked_cells':[{'sheet':'Sheet1','cell':'B1'}],'allowed_other_edits':[]}
  (folder/'review.json').write_text(json.dumps(review))
 def test_compile_and_separation(self):
  from sidh.native_eval import inspect_output
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);self.fixture(p);compile_review(p,p/'bundle')
   self.assertEqual({x.name for x in (p/'bundle/solver').iterdir()},{'initial.xlsx','task.json'})
   self.assertTrue(inspect_output(p/'bundle',p/'2.xlsx')['cached_checks_pass'])
   self.assertFalse(inspect_output(p/'bundle',p/'1.xlsx')['cached_checks_pass'])
 def test_stale_review_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);self.fixture(p);(p/'source.json').write_text(json.dumps({'thread_id':'CHANGED','candidate_pair':{'op':1,'candidate':2}}))
   with self.assertRaisesRegex(ValueError,'stale'):compile_review(p,p/'bundle')
