"""Frozen one-attempt Solver baseline on 20 development tasks; no answer feedback."""
import argparse,hashlib,json,re,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sidh.openai_backend import Client,MODEL
from sidh.openai_pilot import SOLVE,compact,coverage
from sidh.real_outer import SAFE,SOLVER
from sidh.pair_audit import snapshot
from sidh.batch_native import patch
from sidh.excelforum import save
from grade_task009 import grade
ALLOWED=SAFE|set('AGGREGATE DATEDIF DATE YEAR MONTH DAY EDATE EOMONTH AVERAGE AVERAGEIF AVERAGEIFS COUNTA ROW ROWS COLUMN COLUMNS SMALL LARGE MINIFS MAXIFS'.split())
PROMPT=SOLVER+' Use canonical comma-separated Excel formulas. Available functions: '+', '.join(sorted(ALLOWED))+'. No named ranges, external references or spill formulas. Formulas must generalize when input values change.'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def validate(task,answer):
 c=coverage(task,answer)
 if c['missing_cells'] or c['unexpected_cells'] or c['duplicate_edits']:raise ValueError('output_scope')
 for e in answer['edits']:
  f=e['formula_or_value'];code=re.sub(r'"(?:[^"]|"")*"', '""',f)
  code=re.sub(r"'(?:[^']|'')*'!",'',code)
  funcs=set(re.findall(r'\b([A-Za-z_][A-Za-z_0-9.]*)\s*\(',code))
  if not f.startswith('=') or {x.upper().removeprefix("_XLFN.") for x in funcs}-ALLOWED or any(x in code for x in ('[',']','|')):raise ValueError('formula_policy')
def main():
 a=argparse.ArgumentParser();a.add_argument('--key',required=True);a.add_argument('--ledger',required=True);a.add_argument('--soffice',required=True);args=a.parse_args()
 root=Path('runs/dev-tasks-009');out=Path('runs/solver-baseline-010');out.mkdir(parents=True,exist_ok=True)
 for name,h in json.loads((root/'manifest.json').read_text())['files'].items():
  if digest(Path(name))!=h:raise ValueError('Fixture changed: '+name)
 tasks=json.loads((root/'tasks.json').read_text())
 freeze_paths=[Path(__file__),Path('sidh/openai_backend.py'),Path('sidh/batch_native.py'),Path('sidh/task009_oracles.py'),Path('scripts/grade_task009.py'),root/'tasks.json',root/'manifest.json']+list(root.glob('private/*/cases.json'))
 protocol={'model':MODEL,'prompt':PROMPT,'schema':SOLVE,'attempts_per_task':1,'split':'dev','human_review':False,'files':{str(p.resolve()):digest(p) for p in freeze_paths}}
 if (out/'protocol.json').exists() and json.loads((out/'protocol.json').read_text())!=protocol:raise ValueError('Protocol changed; cannot resume')
 save(out/'protocol.json',protocol)
 client=Client(args.key,args.ledger,3.0);ledger=lambda:json.loads(Path(args.ledger).read_text())
 if not (out/'budget-before.json').exists():save(out/'budget-before.json',ledger())
 before=json.loads((out/'budget-before.json').read_text());rows=[];stop=None
 for task in tasks:
  folder=out/task['id'];folder.mkdir(exist_ok=True);resultpath=folder/'result.json'
  if resultpath.exists():rows.append(json.loads(resultpath.read_text()));continue
  payload={'instruction':task['instruction'],'initial':compact(snapshot(root/task['initial'])),'required_output_cells':task['output_cells']}
  request={'instructions':PROMPT,'payload':payload,'schema':SOLVE,'model':MODEL};answerpath=folder/'answer.json';requestpath=folder/'request.json'
  if requestpath.exists() and json.loads(requestpath.read_text())!=request:raise ValueError('Request mismatch')
  if not answerpath.exists():
   if requestpath.exists():stop='Unresolved prior request; refusing automatic retry';break
   save(requestpath,request);start=time.monotonic()
   try:answer=client.call('solver010',payload,PROMPT,SOLVE)
   except Exception as e:
    stop=type(e).__name__+': '+str(e);save(folder/'api-error.json',{'error':stop});break
   save(answerpath,answer);save(folder/'timing.json',{'api_seconds':time.monotonic()-start})
  else:answer=json.loads(answerpath.read_text())
  row={'id':task['id'],'title':task['title_zh'],'passed':False};start=time.monotonic()
  try:
   validate(task,answer);edits={}
   for e in answer['edits']:edits.setdefault(e['sheet'],{})[e['cell']]=e['formula_or_value']
   patch(root/task['initial'],folder/'submission.xlsx',edits)
   checked=grade(task['id'],folder/'submission.xlsx',folder/'grading',args.soffice,root)
   row.update(checked)
   if not row['passed']:row['failure']='original_or_boundary_scoring'
  except Exception as e:row['failure']=type(e).__name__+': '+str(e)
  row['grading_seconds']=time.monotonic()-start;save(resultpath,row);rows.append(row)
  print(json.dumps({'completed':len(rows),'id':row['id'],'passed':row['passed'],'failure':row.get('failure')},ensure_ascii=False),flush=True)
  save(out/'progress.json',rows)
 state=ledger();save(out/'budget-after.json',state)
 total=sum(c['accounted_usd'] for c in state['calls']);old=sum(c['accounted_usd'] for c in before['calls'])
 summary={'planned':20,'completed':len(rows),'passed':sum(x['passed'] for x in rows),'stop':stop,'split':'development_only','full_harness':False,'human_review':False,'api_calls':len(state['calls'])-len(before['calls']),'run_estimated_usd':total-old,'cumulative_accounted_usd':total,'budget_usd':3,'results':rows}
 save(out/'summary.json',summary);print(json.dumps({k:v for k,v in summary.items() if k!='results'}),flush=True)
if __name__=='__main__':main()
