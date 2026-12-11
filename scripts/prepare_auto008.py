"""Select 120 regression + 380 additional development pairs, never touch holdouts."""
import argparse,json,shutil,sys,tarfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sidh.excelforum import save,sha
from sidh.pair_audit import audit_pair
p=argparse.ArgumentParser();p.add_argument('--archive',required=True);p.add_argument('--dev-split',required=True);a=p.parse_args()
r=Path('runs/auto-expanded-008');old=Path('runs/real-data/pilot');ds=[json.loads(x) for x in Path(a.dev_split).read_text().splitlines()];lookup={d['thread_id']:d for d in ds};original=sorted(p.name for p in old.iterdir() if p.is_dir());assert len(original)==120 and all(i in lookup for i in original)
groups={lookup[i]['split_group'] for i in original};extra=[]
for d in sorted(ds,key=lambda d:sha(('sidh-auto008:'+d['thread_id']).encode())):
 if d['split_group'] not in groups:
  extra.append(d['thread_id']);groups.add(d['split_group'])
 if len(extra)==380:break
assert len(extra)==380
ids=original+extra;save(r/'selection.json',{'target':500,'regression_ids':original,'new_development_ids':extra,'selection':'Original120 plus first380 distinct additional development groups ordered by sha256(sidh-auto008:thread_id). No acceptance/test.','selected_before_execution':True,'groups':sorted(groups)})
wanted={};hashes={}
for tid in ids:
 d=lookup[tid];folder=r/'pilot'/tid;folder.mkdir(parents=True,exist_ok=True);save(folder/'source.json',d)
 for aid in [d['candidate_pair']['op'],d['candidate_pair']['candidate']]:
  dest=folder/f'{aid}.xlsx';prior=old/tid/dest.name
  if tid in original and prior.exists():shutil.copy2(prior,dest)
  else:wanted[next(x['archive_path'] for x in d['attachments'] if x['attachment_id']==aid)]=dest
 if tid in original and (old/tid/'thread.json').exists():shutil.copy2(old/tid/'thread.json',folder/'thread.json')
 else:wanted[d['archive_thread_path']]=folder/'thread.json'
with tarfile.open(a.archive,'r|gz') as tar:
 for m in tar:
  if m.name in wanted:
   assert m.isfile() and m.size<150_000_000
   wanted.pop(m.name).write_bytes(tar.extractfile(m).read())
  if not wanted:break
assert not wanted,list(wanted)[:3]
for i,tid in enumerate(ids):
 folder=r/'pilot'/tid
 try:audit_pair(folder)
 except Exception as e:save(folder/'preparation-error.json',{'type':type(e).__name__,'message':str(e)[:300]})
 hashes[tid]={p.name:sha(p.read_bytes()) for p in folder.iterdir() if p.suffix in ['.json','.xlsx']}
 if (i+1)%50==0:print('prepared',i+1,flush=True)
save(r/'source-hashes.json',hashes)
files=['sidh/auto_review.py','sidh/batch_native.py','sidh/pair_audit.py','scripts/run_auto008.py']
save(r/'protocol.json',{'frozen_files':{f:sha(Path(f).read_bytes()) for f in files},'pairs':500,'regression':120,'new_dev':380,'api_calls':0,'variants':3,'locale':'en-US','workers':4,'frozen_before_batch':True,'no_research_promotion':True,'human_approved':False})
