"""Parallel local-only screening with resumable evidence and frozen-code verification."""
import argparse,json,sys,time,csv,collections
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sidh.auto_review import op_confirmation,execution_check
from sidh.excelforum import save,sha
p=argparse.ArgumentParser();p.add_argument('--soffice',required=True);a=p.parse_args();r=Path('runs/auto-expanded-008');out=r/'auto-review';protocol=json.loads((r/'protocol.json').read_text())
for path,h in protocol['frozen_files'].items():assert sha(Path(path).read_bytes())==h,path
manifest=json.loads((r/'source-hashes.json').read_text());protocol_hash=sha((r/'protocol.json').read_bytes())
def one(folder):
 tid=folder.name
 for name,h in manifest[tid].items():assert sha((folder/name).read_bytes())==h,(tid,name)
 cached=out/f'{tid}.json'
 if cached.exists():
  d=json.loads(cached.read_text());assert d['protocol_sha256']==protocol_hash;return d
 source=json.loads((folder/'source.json').read_text());op=op_confirmation(json.loads((folder/'thread.json').read_text()),source['candidate_pair']['candidate'])
 try:
  ex=execution_check(folder,a.soffice if op['label']=='confirmed' else None)
  if op['label']!='confirmed' and ex['verdict']=='needs_engine':ex['verdict']='skipped_op_not_confirmed'
 except Exception as e:ex={'verdict':'reject','reasons':['read_failed'],'flags':[],'error':type(e).__name__+': '+str(e)[:200]}
 d={'thread_id':tid,'title':source['title'],'url':source['url'],'split':source['split'],'split_group':source['split_group'],'status':'auto_keep' if op['label']=='confirmed' and ex['verdict']=='pass' else 'auto_drop','op_confirmation':op,'execution':ex,'label_kind':'AUTO_FILTER_NOT_HUMAN_APPROVED','protocol_sha256':protocol_hash}
 save(cached,d);return d
start=time.time();rows=[]
with ThreadPoolExecutor(max_workers=protocol['workers']) as pool:
 futures={pool.submit(one,f):f.name for f in sorted((r/'pilot').iterdir()) if f.is_dir()}
 for f in as_completed(futures):
  rows.append(f.result());status=dict(collections.Counter(d['status'] for d in rows));save(r/'progress.json',{'completed':len(rows),'total':len(futures),'status':status,'elapsed_seconds':round(time.time()-start,1)})
  if len(rows)%20==0:print(json.dumps({'completed':len(rows),'status':status}),flush=True)
rows.sort(key=lambda d:d['thread_id']);selection=json.loads((r/'selection.json').read_text())
def counts(rs):return {'sample_size':len(rs),'status':dict(collections.Counter(d['status'] for d in rs)),'op_label':dict(collections.Counter(d['op_confirmation']['label'] for d in rs)),'execution_verdict':dict(collections.Counter(d['execution']['verdict'] for d in rs)),'flags_kept':dict(collections.Counter(flag for d in rs if d['status']=='auto_keep' for flag in d['execution'].get('flags',[])))}
summary={**counts(rows),'regression':counts([d for d in rows if d['thread_id'] in selection['regression_ids']]),'new_development':counts([d for d in rows if d['thread_id'] in selection['new_development_ids']]),'api_calls':0,'api_cost_usd':0,'human_approved':False,'solver_tasks_evaluated':0,'elapsed_seconds':round(time.time()-start,1),'limitations':['Heuristic OP confirmation can still misclassify.','Reproduction and error-free input sensitivity do not prove semantic correctness.','Partial insensitivity/value edits/unresolved references remain flags, not approvals.','All500 are development screening samples; no holdout accuracy claim.']}
save(out/'summary.json',summary)
with (out/'auto-review.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow(['thread_id','title','status','op_label','reply_excerpt','execution','reasons','flags'])
 for d in rows:w.writerow([d['thread_id'],d['title'],d['status'],d['op_confirmation']['label'],d['op_confirmation'].get('op_reply_excerpt',''),d['execution']['verdict'],';'.join(d['execution'].get('reasons',[])),';'.join(d['execution'].get('flags',[]))])
print(json.dumps(summary),flush=True)
