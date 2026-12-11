import unittest,json,tempfile
from pathlib import Path
from sidh.openai_backend import Client,parse_response,bound_cost,BudgetExceeded,APIError
class BudgetTests(unittest.TestCase):
 def test_reserve_includes_output_cap(self):
  self.assertGreater(bound_cost({'max_output_tokens':5000}),.0225)
 def test_incomplete_rejected(self):
  with self.assertRaises(APIError):parse_response({'status':'incomplete','output':[]})
 def test_json_parsed(self):
  self.assertEqual(parse_response({'status':'completed','output':[{'content':[{'type':'output_text','text':'{"ok":true}'}]}]}),{'ok':True})
 def test_budget_stops_before_key_read_or_network(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'ledger.json';p.write_text(json.dumps({'budget_usd':1.0,'calls':[{'accounted_usd':.7999}]}))
   with self.assertRaises(BudgetExceeded):Client('/nonexistent',p).call('test',{},'test',{'type':'object'})
 def test_incomplete_solver_edits_detected(self):
  from sidh.openai_pilot import coverage
  r=coverage({'output_cells':[{'sheet':'S','cell':'A1'},{'sheet':'S','cell':'A2'}]}, {'edits':[{'sheet':'S','cell':'A1','formula_or_value':'=1'}]})
  self.assertEqual(r['missing_cells'],[['S','A2']]);self.assertIsNone(r['formal_score'])
