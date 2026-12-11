"""No API: validate fixtures, native reference formulas, and scoring negative controls."""
import argparse,json,sys,copy
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sidh.task009_oracles import expected
from sidh.batch_native import patch,recalculate,score
from sidh.pair_audit import snapshot,same_value
from sidh.excelforum import save,sha
p=argparse.ArgumentParser();p.add_argument('--soffice',required=True);a=p.parse_args();root=Path('runs/dev-tasks-009');tasks=json.loads((root/'tasks.json').read_text())
def one(t):
 folder=root/'private'/t['id'];initial=root/t['initial'];book=snapshot(initial);assert book['formula_count']==0
 for ref in t['output_cells']:assert book['sheets'][ref['sheet']].get(ref['cell'],{}).get('value') is None
 cases=json.loads((folder/'cases.json').read_text());checks=[];orig=None;changed=0
 for case in cases:
  name=case['name'];work=folder/'verified'/name;work.mkdir(parents=True,exist_ok=True)
  patch(initial,work/'inputs.xlsx',case['edits']);before=snapshot(work/'inputs.xlsx');want=expected(t,before)
  patch(folder/'reference.xlsx',work/'reference.xlsx',case['edits']);calc,log=recalculate(work/'reference.xlsx',work/'calculated',a.soffice,'en-US');actual=snapshot(calc);check=score(before,actual,want,t['output_cells']);save(work/'expected.json',want);save(work/'verification.json',check)
  if name=='original':orig=want
  else:changed+=int(any(not same_value({'value':val},{'value':orig[sh][cell]}) for sh,vals in want.items() for cell,val in vals.items()))
  # A wrong value and a protected input edit must both be detected by scoring.
  sh=t['sheet'];addr=t['output_cells'][0]['cell'];bad=copy.deepcopy(actual);bad['sheets'][sh].setdefault(addr,{})['value']='__WRONG__';assert not score(before,bad,want,t['output_cells'])['passed']
  edited=copy.deepcopy(actual);protected=next((s,c) for s,cs in before['sheets'].items() for c,v in cs.items() if v.get('value') is not None);edited['sheets'][protected[0]][protected[1]]['value']='__MODIFIED_INPUT__';assert not score(before,edited,want,t['output_cells'])['passed']
  checks.append({'case':name,**check})
 assert changed>0,(t['id'],'Mutations never change expected result')
 record={'id':t['id'],'kind':t['kind'],'cases':len(checks),'passed':all(c['passed'] for c in checks),'checks':checks,'changed_expected_cases':changed,'wrong_answer_control_rejected':True,'protected_edit_control_rejected':True,'initial_sha256':sha(initial.read_bytes())};save(folder/'verification.json',record);return record
rows=[]
with ThreadPoolExecutor(max_workers=4) as pool:
 for f in as_completed([pool.submit(one,t) for t in tasks]):
  d=f.result();rows.append(d);print(d['id'],d['passed'],flush=True)
summary={'tasks':len(rows),'tasks_passed':sum(d['passed'] for d in rows),'cases':sum(d['cases'] for d in rows),'cases_passed':sum(c['passed'] for d in rows for c in d['checks']),'cells_matched':sum(c['matched'] for d in rows for c in d['checks']),'cells_checked':sum(c['total'] for d in rows for c in d['checks']),'api_calls':0,'model_success_rate':None,'human_approved':False,'verification':'Independent Python semantic reference vs independently authored Excel formulas evaluated by LibreOffice on original+boundary inputs. Not human semantic approval.','results':sorted(rows,key=lambda d:d['id'])};save(root/'verification.json',summary);print(json.dumps({k:v for k,v in summary.items() if k!='results'}),flush=True)
