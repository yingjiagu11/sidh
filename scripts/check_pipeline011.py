"""No-network controls for the new full-pipeline entry point."""
import json,tempfile
from pathlib import Path
from run_pipeline011 import validate,serialize,call_cached
from sidh.openai_backend import APIError
from sidh.excelforum import save
class Fake:
 def __init__(self):self.calls=0
 def call(self,*args):self.calls+=1;return {'ok':True}
def answer(f,cell='A1'):return {'edits':[{'sheet':'S','cell':cell,'formula_or_value':f}]}
t={'output_cells':[{'sheet':'S','cell':'A1'}]};positive=negative=0
for f in ['=ISERROR(1/0)','=ISNA(MATCH(1,A2:A3,0))','=AGGREGATE(15,6,A2:A3,1)','=MINIFS(A2:A3,B2:B3,1)']:
 validate(t,answer(f));positive+=1
for a in [answer('=INDIRECT("A2")'),answer('=WEBSERVICE("https://example.com")'),answer('=1','B1'),{'edits':[]},{'edits':answer('=1')['edits']*2},answer('=SUM([book.xlsx]S!A2)')]:
 try:validate(t,a)
 except ValueError:negative+=1
 else:raise AssertionError('Invalid submission accepted')
assert serialize('="MINIFS("&\'AGGREGATE(\'!A1')=='="MINIFS("&\'AGGREGATE(\'!A1'
f='=MINIFS(A2:A3,B2:B3,1)';assert serialize(serialize(f))==serialize(f)
with tempfile.TemporaryDirectory() as d:
 p=Path(d);c=Fake();params=(c,p,'solver','test',{'x':1},'prompt',{})
 assert call_cached(*params)==call_cached(*params);assert c.calls==1
 (p/'solver.json').unlink()
 try:call_cached(*params)
 except APIError:pass
 else:raise AssertionError('Unresolved request retried')
 assert c.calls==1
 try:call_cached(c,p,'solver','test',{'x':2},'prompt',{})
 except ValueError:pass
 else:raise AssertionError('Changed request reused')
r={'valid_formula_controls':positive,'negative_submission_controls':negative,'serialization_quoted_text_and_idempotence':True,'cache_single_call':True,'unresolved_request_no_retry':True,'changed_request_rejected':True,'network_calls':0}
save(Path('runs/full-pipeline-011/local-controls.json'),r);print(json.dumps(r))
