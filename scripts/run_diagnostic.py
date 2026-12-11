import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sidh import real_outer as old
from sidh.expanded_oracles import oracle
from sidh.openai_backend import Client
from sidh.excelforum import save
p=argparse.ArgumentParser();p.add_argument('--run',default='runs/diagnostic-005');p.add_argument('--key-file',required=True);p.add_argument('--ledger',required=True);p.add_argument('--soffice',required=True);a=p.parse_args()
r=Path(a.run);tasks=json.loads((r/'tasks.json').read_text());client=Client(a.key_file,a.ledger);old.oracle=oracle;results={'baseline':[],'candidate':[]}
for i,t in enumerate(tasks):
 arms=['baseline','candidate'] if i%2==0 else ['candidate','baseline']
 for arm in arms:
  prompt=json.loads((r/'frozen'/f'{arm}-prompt.json').read_text())['prompt'];row=old.evaluate(client,t,r,r,prompt,'diagnostic-'+arm,a.soffice);results[arm].append(row)
for arm in results:results[arm]=sorted(results[arm],key=lambda x:x['id'])
save(r/'comparison.json',{'arms':results,'metrics':{k:old.metrics(v) for k,v in results.items()},'note':'Validity is automated approval pending posthoc semantic review; no performance claims from rejection-only accuracy.'})
save(r/'usage-ledger.json',json.loads(Path(a.ledger).read_text()))
print('DIAGNOSTIC_COMPLETE',flush=True)
