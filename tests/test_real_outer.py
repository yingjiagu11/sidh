import tempfile,unittest,zipfile
from _fixtures import workbook
from pathlib import Path
from sidh.real_outer import gates,oracle
from sidh.batch_native import patch,score
from sidh.pair_audit import snapshot
class RealOuterTests(unittest.TestCase):
 def row(self,id,valid=1,solved=1,defect=0,utility=1):return dict(id=id,valid_task=valid,solved=solved,defective_admission=defect,utility=utility)
 def test_tie_not_promoted(self):
  self.assertFalse(gates([self.row('x')],[self.row('x')])['promote'])
 def test_improvement_cannot_hide_defects(self):
  self.assertFalse(gates([self.row('x',0,0,0,0)],[self.row('x',1,1,1,1)])['promote'])
 def test_clean_improvement_promoted(self):
  self.assertTrue(gates([self.row('x',0,0,0,0)],[self.row('x')])['promote'])
 def test_classification_boundaries(self):
  values=[599,600,639,640,679,680,729,730]
  b={'sheets':{'Sheet1':{'C'+str(i):{'value':v} for i,v in enumerate(values,2)}}}
  t={'sheet':'Sheet1','oracle':'bands','rows':list(range(2,10))}
  self.assertEqual(list(oracle(t,b)['Sheet1'].values()),['AS60','AS24','AS24','AS26','AS26','AS25','AS25','AS21'])
 def test_static_answers_not_accepted(self):
  init={'sheets':{'Sheet1':{}}};out={'sheets':{'Sheet1':{'A1':{'value':'OK','cache_present':True}}}}
  self.assertFalse(score(init,out,{'Sheet1':{'A1':'OK'}},[{'sheet':'Sheet1','cell':'A1'}])['passed'])
 def test_patch_preserves_unmodified_parts(self):
  with tempfile.TemporaryDirectory() as d:
   source=workbook(Path(d)/'source.xlsx');p=Path(d)/'patched.xlsx';patch(source,p,{'Sheet1':{'N5':123,'O5':'=N5','O6':None}})
   s=snapshot(p)['sheets']['Sheet1'];self.assertEqual(s['N5']['value'],123);self.assertEqual(s['O5']['formula']['text'],'N5');self.assertNotIn('O6',s)
   with zipfile.ZipFile(source) as a,zipfile.ZipFile(p) as b:
    for name in a.namelist():
     if not name.startswith('xl/worksheets/sheet'):self.assertEqual(a.read(name),b.read(name))
 def test_resume_rejects_changed_prompt(self):
  import json,hashlib
  from sidh.real_outer import check_resume_request
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);digest=hashlib.sha256(json.dumps([{},'old',{}],sort_keys=True).encode()).hexdigest()
   (p/'curator-request.json').write_text(json.dumps({'sha256':digest}))
   with self.assertRaises(ValueError):check_resume_request(p,'curator',{},'new',{})
 def test_stale_recalculation_file_is_not_success(self):
  from sidh.batch_native import recalculate
  from unittest.mock import patch as mockpatch
  import subprocess
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);workbook(p/'input.xlsx');(p/'out').mkdir();(p/'out/input.xlsx').write_bytes(b'stale')
   with mockpatch('sidh.batch_native.subprocess.run',return_value=subprocess.CompletedProcess([],0,'','')):
    with self.assertRaises(RuntimeError):recalculate(p/'input.xlsx',p/'out','fake-soffice')
 def test_original_pairwise_sample_floor_retained(self):
  from sidh.core import acceptance
  row={'source_id':'x','valid':True,'learnable':False,'defective':False,'task':{}}
  self.assertFalse(acceptance([row],[row],['candidate']*3)['accepted'])
