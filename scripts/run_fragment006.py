import argparse,json,sys,shutil,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sidh import grounded_harness as old
from sidh import multi_span_harness as new
from sidh.openai_backend import Client
from sidh.excelforum import save
p=argparse.ArgumentParser();p.add_argument('--key-file',required=True);p.add_argument('--ledger',required=True);p.add_argument('--soffice',required=True);a=p.parse_args();r=Path('runs/audit-fragments-006');protocol=json.loads((r/'protocol.json').read_text())
assert hashlib.sha256(Path('sidh/multi_span_harness.py').read_bytes()).hexdigest()==protocol['harness_sha256']
assert hashlib.sha256(Path('sidh/grounded_harness.py').read_bytes()).hexdigest()==protocol['baseline_sha256']
tasks=json.loads((r/'tasks.json').read_text());client=Client(a.key_file,a.ledger);results={'previous':[],'multi_span':[]}
for i,t in enumerate(tasks):
 arms=[('previous',old),('multi_span',new)] if i%2==0 else [('multi_span',new),('previous',old)]
 first=None
 for arm,module in arms:
  folder=r/arm/t['id'];folder.mkdir(parents=True,exist_ok=True)
  if first:
   for name in ['curator.json','curator-request.json']:
    if not (folder/name).exists():shutil.copy2(first/name,folder/name)
  row=module.evaluate(client,t,r,folder,a.soffice);results[arm].append(row);first=folder
summary={k:{'attempted':len(v),'approved':sum(x['valid_task'] for x in v),'solved':sum(x['solved'] for x in v),'repairs_used':sum(len(x['attempts'])>1 for x in v)} for k,v in results.items()}
save(r/'comparison.json',{'summary':summary,'results':results,'shared_initial_curator':True,'research_promotion':False,'reason':'Below20paired quality-judgment gate; tiny normalized sample.'})
save(r/'usage-ledger.json',json.loads(Path(a.ledger).read_text()));print(json.dumps(summary),flush=True)
