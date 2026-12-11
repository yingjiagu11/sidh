import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sidh.multi_span_harness import audit_task
from sidh.real_outer import execute_trial
from sidh import real_outer as legacy
from sidh.expanded_oracles import oracle
from sidh.openai_backend import Client
from sidh.pair_audit import snapshot
from sidh.excelforum import save
p=argparse.ArgumentParser();p.add_argument('--key-file',required=True);p.add_argument('--ledger',required=True);p.add_argument('--soffice',required=True);a=p.parse_args();client=Client(a.key_file,a.ledger)
root=Path('runs/diagnostic-005');out=Path('runs/audit-fragments-006/regression');rows=[];legacy.oracle=oracle
for task in json.loads((root/'validation-tasks.json').read_text()):
 if task['id'] not in ['1337775','1324978']:continue
 spec=json.loads((root/'validation-repaired'/task['id']/'final-task.json').read_text());book=snapshot(root/task['initial']);folder=out/task['id'];audit,issues=audit_task(client,task,book,spec,folder)
 row={'id':task['id'],'task_unchanged':True,'issues':issues,'audit_passed':not issues,'scope':'Consumed old validation task, development regression only','solved':False}
 if not issues:
  old=legacy.SOLVER
  try:
   legacy.SOLVER=old+' Supported functions are: '+', '.join(sorted(legacy.SAFE))+'. Use only this set; ordinary arithmetic and internal sheet references are supported. Prefer these functions over unsupported XLOOKUP or LET.'
   row['trial']=execute_trial(client,task,root,folder/'trial',spec['instruction'],a.soffice);row['solved']=row['trial']['solved']
  finally:legacy.SOLVER=old
 rows.append(row);save(folder/'result.json',row);print(json.dumps({k:v for k,v in row.items() if k!='trial'}),flush=True)
save(out/'summary.json',rows)
