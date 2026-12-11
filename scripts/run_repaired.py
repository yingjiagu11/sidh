import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sidh.grounded_harness import evaluate,CURATOR,AUDITOR,CAPABILITIES
from sidh.openai_backend import Client
from sidh.excelforum import save,sha
p=argparse.ArgumentParser();p.add_argument('--run',default='runs/diagnostic-005');p.add_argument('--tasks',default='tasks.json');p.add_argument('--variant',default='repaired-v2');p.add_argument('--key-file',required=True);p.add_argument('--ledger',required=True);p.add_argument('--soffice',required=True);a=p.parse_args();r=Path(a.run)
client=Client(a.key_file,a.ledger);tasks=json.loads((r/a.tasks).read_text())
rows=[evaluate(client,t,r,r/a.variant/t['id'],a.soffice) for t in tasks]
save(r/(a.variant+'-summary.json'),{'rows':rows,'attempted':len(rows),'positive_sources':sum(t['admissible'] for t in tasks),'evidence_passed':sum(x['evidence_passed'] for x in rows),'automated_approved':sum(x['valid_task'] for x in rows),'solved':sum(x['solved'] for x in rows),'negative_controls_rejected':sum(not x['expected_admissible'] and not x['admitted'] for x in rows),'all_failures_in_denominator':True})
save(r/'usage-ledger.json',json.loads(Path(a.ledger).read_text()));print('REPAIRED_COMPLETE',flush=True)
