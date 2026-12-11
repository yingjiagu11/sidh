"""Frozen paired evaluation with persistent partial results and shared first draft."""
import argparse,json,sys,shutil,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sidh import grounded_harness as old,multi_span_harness as new
from sidh.sample007_oracles import oracle
from sidh.openai_backend import Client,BudgetExceeded,APIError
from sidh.excelforum import save
p=argparse.ArgumentParser();p.add_argument('--key-file',required=True);p.add_argument('--ledger',required=True);p.add_argument('--soffice',required=True);a=p.parse_args();r=Path('runs/expanded-007');protocol=json.loads((r/'protocol.json').read_text())
for path,digest in protocol['frozen_files'].items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
old.oracle=new.oracle=oracle
client=Client(a.key_file,a.ledger);tasks=json.loads((r/'tasks.json').read_text());results={'previous':[],'multi_span':[]};stop=None
for i,t in enumerate(tasks):
 first=None
 for arm,module in ([('previous',old),('multi_span',new)] if i%2==0 else [('multi_span',new),('previous',old)]):
  folder=r/arm/t['id'];folder.mkdir(parents=True,exist_ok=True)
  if first:
   for name in ['curator.json','curator-request.json']:
    if not (folder/name).exists():shutil.copy2(first/name,folder/name)
  try:row=module.evaluate(client,t,r,folder,a.soffice)
  except (BudgetExceeded,APIError) as exc:stop={'type':type(exc).__name__,'id':t['id'],'arm':arm,'reason':str(exc)};break
  results[arm].append(row);first=folder
  save(r/'comparison.json',{'results':results,'status':'running','shared_initial_curator':True,'research_promotion':False})
 if stop:break
summary={k:{'attempted':len(v),'approved':sum(x['valid_task'] for x in v),'solved':sum(x['solved'] for x in v),'repairs_used':sum(len(x['attempts'])>1 for x in v)} for k,v in results.items()}
save(r/'comparison.json',{'summary':summary,'results':results,'status':'stopped' if stop else 'completed','stop':stop,'shared_initial_curator':True,'research_promotion':False})
save(r/'usage-ledger.json',json.loads(Path(a.ledger).read_text()));print(json.dumps({'summary':summary,'stop':stop}),flush=True)
