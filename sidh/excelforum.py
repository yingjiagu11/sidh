"""Streaming native archive adapter. Preserves evidence; never executes archive code."""
import argparse, collections, hashlib, json, re, sqlite3, tarfile
from pathlib import Path, PurePosixPath

def sha(x): return hashlib.sha256(x).hexdigest()
def save(p,x):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
def workbook_flags(w):
 if not w:return ['missing_metadata']
 s=w.get('shipped') or {};r=w.get('recalculated') or {};f=[]
 if not w.get('recalc',{}).get('ok'):f.append('recalc_failed')
 for k in ('unreadable','external_reference','rand','uncomputed','date_out_of_range'):
  if s.get(k):f.append('shipped_'+k)
 for k in ('unreadable','new_errors','date_out_of_range'):
  if r.get(k):f.append('recalculated_'+k)
 if (r.get('charts') or 0)<(s.get('charts') or 0):f.append('chart_dropped')
 return f

def eligible(r,books):
 p=r.get('pair')
 return bool(r.get('solved') and p and p.get('both_ok') and p.get('candidate_more_formulas') and 1<=(p.get('differing_cells') or 0)<=500 and not workbook_flags(books.get(p['op'])) and not workbook_flags(books.get(p['candidate'])))

class Groups:
 def __init__(self):self.parent={};self.keys={}
 def root(self,x):
  self.parent.setdefault(x,x)
  if self.parent[x]!=x:self.parent[x]=self.root(self.parent[x])
  return self.parent[x]
 def add(self,t,key):
  a=self.root(t)
  if key in self.keys:
   b=self.root(self.keys[key]);self.parent[max(a,b)]=min(a,b)
  else:self.keys[key]=t

def ingest(archive,cache,out,sample_size=120,development_ids=()):
 cache=Path(cache);out=Path(out);cache.mkdir(parents=True,exist_ok=True);out.mkdir(parents=True,exist_ok=True)
 if (cache/'sources.sqlite').exists():raise ValueError('Use fresh cache directory')
 db=sqlite3.connect(cache/'sources.sqlite');db.execute('CREATE TABLE sources(tid INTEGER PRIMARY KEY,body TEXT,eligible INTEGER)')
 rows={};books={};groups=Groups();wanted=set();selected=[];selected_ids=set();hashes={};expected=set();actual=set();raw_ids=set()
 counts=collections.Counter();forums=collections.Counter();extensions=collections.Counter();unsafe=[];claimed={}
 with tarfile.open(archive,'r|gz') as tar:
  for m in tar:
   counts['archive_members']+=1;counts['uncompressed_bytes']+=m.size;path=PurePosixPath(m.name);extensions[path.suffix]+=1
   if path.is_absolute() or '..' in path.parts or m.issym() or m.islnk():unsafe.append(m.name);continue
   if not m.isfile():continue
   name=path.name
   if name in ('README.md','manifest.json','summary.md','summary.json') and len(path.parts)==2:
    data=tar.extractfile(m).read();(cache/name).write_bytes(data)
    if name=='summary.json':claimed=json.loads(data)
   elif name=='threads.jsonl' and len(path.parts)==2:
    for line in tar.extractfile(m):
     r=json.loads(line);tid=r['thread_id']
     if tid in rows:raise ValueError('duplicate index ID')
     rows[tid]=r;groups.root(tid)
     for a in r['attachments']:
      groups.add(tid,('attachment_id',a['attachment_id']))
      if a.get('sha256'):groups.add(tid,('original_sha256',a['sha256']))
    counts['thread_index_rows']=len(rows)
   elif name=='workbooks.jsonl' and len(path.parts)==2:
    for line in tar.extractfile(m):
     w=json.loads(line);aid=w['attachment_id']
     if aid in books:raise ValueError('duplicate workbook ID')
     books[aid]=w
    counts['workbook_metadata_rows']=len(books)
    candidates=[r for r in rows.values() if eligible(r,books)];counts['metadata_eligible_pairs']=len(candidates)
    selected=sorted(candidates,key=lambda r:sha(str(r['thread_id']).encode()))[:sample_size];selected_ids={r['thread_id'] for r in selected}
    for r in selected:
     for aid in (r['pair']['op'],r['pair']['candidate']):wanted.add((r['thread_id'],aid))
    for r in rows.values():
     for a in r['attachments']:
      if books.get(a['attachment_id'],{}).get('recalc',{}).get('ok'):expected.add((r['thread_id'],a['attachment_id']))
    print(json.dumps({'phase':'indexes','threads':len(rows),'workbooks':len(books),'candidate_pairs':len(candidates)}),flush=True)
   elif name=='thread.json':
    if m.size>20_000_000:raise ValueError('oversized thread JSON')
    raw=json.load(tar.extractfile(m));tid=raw['thread_id'];raw_ids.add(tid)
    if tid not in rows:raise ValueError('missing thread index')
    body='\n'.join(p.get('text','') for p in raw['posts'])
    groups.add(tid,('text',sha(re.sub(r'\s+',' ',body).strip().lower().encode())))
    src={'id':f'ef_{tid}','thread_id':str(tid),'url':raw.get('url'),'title':raw.get('title'),
         'text':'\n\n'.join(f"[POST {p['n']}]\n{p.get('text','')}" for p in raw['posts']),
         'op_text':next((p.get('text','') for p in raw['posts'] if p['n']==1),''),
         'forum_id':raw.get('forum_id'),'solved':rows[tid]['solved'],'archive_thread_path':m.name,
         'attachments':[{'attachment_id':a['attachment_id'],'role':a['role'],'name':a['name'],'original_sha256':a.get('sha256'),
                         'archive_path':f'{path.parts[0]}/threads/{tid//1000:04d}/{tid}/attachments/{a["attachment_id"]}.xlsx',
                         'quality_flags':workbook_flags(books.get(a['attachment_id']))} for a in rows[tid]['attachments']],
         'candidate_pair':rows[tid].get('pair'),'candidate_status':'unverified_source_pair'}
    db.execute('INSERT INTO sources VALUES(?,?,?)',(tid,json.dumps(src,ensure_ascii=False),int(eligible(rows[tid],books))))
    forums[str(raw.get('forum_id'))]+=1;counts['thread_json_files']+=1;counts['posts']+=len(raw['posts']);counts['solved_threads']+=int(rows[tid]['solved'])
    if tid in selected_ids:save(out/'pilot'/str(tid)/'source.json',src)
    if counts['thread_json_files']%10000==0:
     db.commit();print(json.dumps({'phase':'threads','count':counts['thread_json_files']}),flush=True)
   elif name.endswith('.xlsx'):
    tid=int(path.parts[-3]);aid=int(path.stem);actual.add((tid,aid));counts['xlsx_files']+=1
    if (tid,aid) in wanted:
     data=tar.extractfile(m).read();dest=out/'pilot'/str(tid)/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data);hashes[f'{tid}/{aid}']=sha(data)
 db.commit()
 counts['distinct_xlsx_ids']=len({a for _,a in actual});counts['missing_expected_workbooks']=len(expected-actual);counts['unexpected_workbooks']=len(actual-expected)
 counts['missing_thread_json']=len(set(rows)-raw_ids)
 counts['shared_attachment_or_text_groups']=sum(n>1 for n in collections.Counter(groups.root(t) for t in rows).values())
 pilot_groups={groups.root(r['thread_id']) for r in selected} | {groups.root(int(t)) for t in development_ids};split_counts=collections.Counter();pair_counts=collections.Counter();handles={}
 for kind in ('all','candidate_pairs'):
  for split in ('train','dev','acceptance','test'):
   dest=cache/'splits'/kind/f'{split}.jsonl';dest.parent.mkdir(parents=True,exist_ok=True);handles[kind,split]=dest.open('w',encoding='utf-8')
 try:
  for tid,body,is_eligible in db.execute('SELECT tid,body,eligible FROM sources ORDER BY tid'):
   root=groups.root(tid);v=int(sha(f'42:{root}'.encode())[:8],16)%100
   split='train' if v<50 else 'dev' if v<65 else 'acceptance' if v<85 else 'test'
   if root in pilot_groups:split='dev'
   obj=json.loads(body);obj['split_group']=str(root);obj['split']=split;line=json.dumps(obj,ensure_ascii=False)+'\n'
   handles['all',split].write(line);split_counts[split]+=1
   if is_eligible:handles['candidate_pairs',split].write(line);pair_counts[split]+=1
 finally:
  for h in handles.values():h.close()
  db.close()
 report={'archive':str(Path(archive).resolve()),'archive_bytes':Path(archive).stat().st_size,'measured':dict(counts),'forums':dict(forums),
         'extensions':dict(extensions),'reconciliation':{'threads':counts['thread_json_files']==claimed.get('threads'),
          'workbook_metadata':len(books)==claimed.get('attachments'),'recalculated_files':counts['xlsx_files']==claimed.get('groups',{}).get('all',{}).get('recalc_ok'),
          'usable_pairs':counts['metadata_eligible_pairs']==claimed.get('funnel',{}).get('solved',{}).get('usable')},
         'split_counts':dict(split_counts),'candidate_split_counts':dict(pair_counts),'pilot_size':len(selected),'pilot_thread_ids':sorted(selected_ids),
         'schema_inspected_ids':list(development_ids),'pilot_scope':'development only; pilot and schema-inspected related groups forced to dev before split export','pilot_attachment_sha256':hashes,
         'missing_pilot_attachments':[list(x) for x in sorted(wanted-actual)],'unsafe_members':unsafe,'cache_directory':str(cache.resolve()),
         'status':'INGESTED_NOT_MODEL_EVALUATED','limitations':['Candidate pair is heuristic, not accepted-answer evidence.',
         'Recalculation/quality flags are supplied metadata, not rerun here.','Original attachment hashes differ from extracted recalculated-file hashes.',
         'Exact-text/shared-original-attachment grouping does not remove all semantic duplicates.']}
 save(out/'data-audit.json',report);print(json.dumps({k:v for k,v in report.items() if k not in ('pilot_attachment_sha256','pilot_thread_ids')},indent=2),flush=True)
 return report

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('archive');p.add_argument('--cache',required=True);p.add_argument('--out',required=True);p.add_argument('--sample-size',type=int,default=120)
 p.add_argument('--development-ids',default='')
 a=p.parse_args();ingest(a.archive,a.cache,a.out,a.sample_size,[int(x) for x in a.development_ids.split(',') if x])
