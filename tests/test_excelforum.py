import unittest
from sidh.excelforum import Groups,workbook_flags,eligible

class NativeDataTests(unittest.TestCase):
 def test_shared_attachments_transitive(self):
  g=Groups();g.add(1,('a',10));g.add(2,('a',10));g.add(2,('a',20));g.add(3,('a',20))
  self.assertEqual(g.root(1),g.root(3))
 def test_filter_failures(self):
  w={'recalc':{'ok':True},'shipped':{'charts':2,'external_reference':1},'recalculated':{'charts':1,'new_errors':{'#REF!':1}}}
  self.assertEqual(set(workbook_flags(w)),{'shipped_external_reference','chart_dropped','recalculated_new_errors'})
 def test_missing_metadata_rejected(self):
  r={'solved':True,'pair':{'both_ok':True,'candidate_more_formulas':True,'differing_cells':2,'op':1,'candidate':2}}
  self.assertFalse(eligible(r,{}))
  w={'recalc':{'ok':True},'shipped':{},'recalculated':{}}
  self.assertTrue(eligible(r,{1:w,2:w}))
  r['pair']['differing_cells']=None
  self.assertFalse(eligible(r,{1:w,2:w}))

if __name__=='__main__':unittest.main()

class CachedValueTests(unittest.TestCase):
 def test_bool_is_not_number(self):
  from sidh.pair_audit import same_value
  self.assertFalse(same_value({'type':'b','value':True},{'type':'n','value':1.0}))
 def test_error_is_not_text(self):
  from sidh.pair_audit import same_value
  self.assertFalse(same_value({'type':'e','value':'#N/A'},{'type':'s','value':'#N/A'}))
 def test_numeric_tolerance(self):
  from sidh.pair_audit import same_value
  self.assertTrue(same_value({'type':'n','value':1},{'type':'n','value':1+1e-12}))
