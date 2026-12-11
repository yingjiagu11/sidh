import copy,json,tempfile,unittest
from pathlib import Path
from sidh.core import *
from sidh.demo import DemoBackend,sources
from sidh.data import prepare

class Tests(unittest.TestCase):
    def test_grouping(self):
        rows=[{'id':'a','thread_id':'x','text':'one'},{'id':'b','thread_id':'x','text':'two'},
              {'id':'c','thread_id':'y','text':' TWO '}]
        split=split_sources(rows)
        self.assertEqual(sorted(len(v) for v in split.values()),[0,0,0,3])
    def test_answer_type(self):
        checks=[{'sheet':'S','cell':'A1','expected':1}]
        self.assertFalse(grade({'S':{'A1':True}},checks))
        self.assertFalse(grade({'S':{'A1':float('nan')}},checks))
        self.assertTrue(grade({'S':{'A1':1.0}},checks))
        self.assertFalse(grade({},[{'sheet':'S','cell':'A1','expected':None}]))
    def test_reject_answer_leak(self):
        b=DemoBackend(); s=sources(1)[0]; spec=b.call('curator',{'source':s})
        spec['initial']['Sheet1']['B1']=7
        with self.assertRaises(ValueError): validate_spec(spec,s)
    def test_evidence_and_formula(self):
        b=DemoBackend(); s=sources(1)[0]; spec=b.call('curator',{'source':s})
        spec['evidence']=['fabricated']
        with self.assertRaises(ValueError): validate_spec(spec,s)
        with self.assertRaises(ValueError): validate_cell('A1','=WEBSERVICE("x")')
        with self.assertRaises(ValueError): validate_cell('../x',1)
    def test_four_guards(self):
        a=[{'source_id':str(i),'valid':True,'learnable':True,'defective':False,'task':{}} for i in range(30)]
        self.assertTrue(acceptance(a,a,['candidate']*30)['accepted'])
        for field,value in [('valid',False),('learnable',False),('defective',True)]:
            b=copy.deepcopy(a); b[0][field]=value
            self.assertFalse(acceptance(a,b,['candidate']*30)['accepted'])
        self.assertFalse(acceptance(a,a,['tie']*30)['accepted'])
        self.assertFalse(acceptance([],[],[])['accepted'])
    def test_mismatched_sources(self):
        with self.assertRaises(ValueError): acceptance([{'source_id':'a'}],[{'source_id':'b'}],[])
    def test_solver_no_oracle(self):
        class Spy(DemoBackend):
            def call(self,role,payload,prompt=None):
                if role=='solver':
                    assert set(payload)=={'instruction','initial','trial'}
                return super().call(role,payload,prompt)
        with tempfile.TemporaryDirectory() as d:
            r=run_source(sources(1)[0],BASE,Spy(),d)
            self.assertTrue(r['valid']); self.assertEqual(r['successes'],2)
            wb=load_workbook(Path(d)/'synthetic_0/attempt-0/initial.xlsx')
            self.assertIsNone(wb['Sheet1']['B1'].value)
    def test_optimizer_blindness_and_fresh_shards(self):
        class Spy(DemoBackend):
            def call(self,role,payload,prompt=None):
                if role=='optimizer':
                    assert set(payload)=={'current','train_sources','dev_results'}
                    assert all(s['id'] in {'synthetic_0'} for s in payload['train_sources'])
                if role in ('auditor','judge'): assert 'harness' not in payload
                return super().call(role,payload,prompt)
        with tempfile.TemporaryDirectory() as d:
            _,h=optimize(sources(1),sources(2)[1:],sources(42)[2:],Spy(),d,2)
            self.assertTrue(h[0]['accepted']); self.assertFalse(h[1]['accepted'])
            self.assertFalse(set(h[0]['heldout_ids']) & set(h[1]['heldout_ids']))
    def test_fixed_verifier_can_reject(self):
        class Reject(DemoBackend):
            def call(self,role,payload,prompt=None):
                if role=='verifier': return {'valid':False,'defective':True,'issues':['wrong answer']}
                if role=='solver': raise AssertionError('Rejected task reached solver')
                return super().call(role,payload,prompt)
        with tempfile.TemporaryDirectory() as d:
            result=run_source(sources(1)[0],BASE,Reject(),d)
            self.assertFalse(result['valid']); self.assertTrue(result['defective'])
    def test_runtime_error_is_counted(self):
        class Broken(DemoBackend):
            def call(self,role,payload,prompt=None): raise ValueError('malformed model JSON')
        with tempfile.TemporaryDirectory() as d:
            result=run_source(sources(1)[0],BASE,Broken(),d)
            self.assertTrue(result['defective']); self.assertFalse(result['valid'])
    def test_bad_source_id(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad.jsonl'; p.write_text(json.dumps({'id':'../oops','thread_id':'x','text':'x'}))
            with self.assertRaises(ValueError): prepare(p,Path(d)/'split')

if __name__=='__main__': unittest.main()
