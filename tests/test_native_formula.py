import unittest
from sidh.verify_native_run import resolved_formula

class SharedFormulaTests(unittest.TestCase):
 def test_relative_and_absolute_references(self):
  sheet={"O5":{"formula":{"text":'IF(N5="","",COUNTIF($I$5:$I$20,N5))',"attributes":{"t":"shared","si":"0"}}},"O20":{"formula":{"text":None,"attributes":{"t":"shared","si":"0"}}}}
  self.assertEqual(resolved_formula(sheet,"O20"),'IF(N20="","",COUNTIF($I$5:$I$20,N20))')
 def test_missing_shared_anchor_not_accepted(self):
  self.assertIsNone(resolved_formula({"O6":{"formula":{"text":None,"attributes":{"t":"shared","si":"9"}}}},"O6"))
