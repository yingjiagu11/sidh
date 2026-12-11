import argparse,json,sys,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sidh import real_outer as old
from sidh.expanded_oracles import oracle
from sidh.grounded_harness import evaluate
from sidh.openai_backend import Client
from sidh.excelforum import save
p=argparse.ArgumentParser();p.add_argument('--key-file',required=True);p.add_argument('--ledger',required=True);p.add_argument('--soffice',required=True);a=p.parse_args();r=Path('runs/diagnostic-005')
assert hashlib.sha256(Path('sidh/grounded_harness.py').read_bytes()).hexdigest()==json.loads((r/'validation-freeze.json').read_text())['harness_sha256']
client=Client(a.key_file,a.ledger);tasks=json.loads((r/'validation-tasks.json').read_text());old.oracle=oracle
prompt=json.loads((r/'frozen/baseline-prompt.json').read_text())['prompt'];results={'baseline':[],'repaired':[]}
for i,t in enumerate(tasks):
 for arm in (['baseline','repaired'] if i%2==0 else ['repaired','baseline']):
  row=old.evaluate(client,t,r,r,prompt,'validation-baseline',a.soffice) if arm=='baseline' else evaluate(client,t,r,r/'validation-repaired'/t['id'],a.soffice)
  results[arm].append(row)
save(r/'validation-comparison.json',{'results':results,'summary':{k:{'attempted':len(v),'automatic_approved':sum(x['valid_task'] for x in v),'solved':sum(x['solved'] for x in v)} for k,v in results.items()},'promotion':False,'reason':'3 source feasibility validation is below existing20pair research gate. Repairs agent-authored; no claim optimizer self-improvement.'})
save(r/'usage-ledger.json',json.loads(Path(a.ledger).read_text()));print('VALIDATION_COMPLETE',flush=True)
