"""Human-reviewed native-workbook evaluation preparation.
Cache comparisons are diagnostics only, never proof of fresh computation or RL reward.
"""
import argparse,csv,hashlib,json,shutil
from pathlib import Path
from .pair_audit import snapshot,same_value
from .excelforum import save

def filehash(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def cell(snap,ref):return snap['sheets'].get(ref['sheet'],{}).get(ref['cell'])
def refs(items):
 result=set()
 for x in items:
  if not isinstance(x,dict) or set(x)!={'sheet','cell'}:raise ValueError('cell references require exactly sheet and cell')
  k=(x['sheet'],x['cell'])
  if k in result:raise ValueError('duplicate cell reference')
  result.add(k)
 return result

def queue(root):
 root=Path(root);rows=[]
 for folder in sorted((root/'pilot').iterdir()):
  if not folder.is_dir():continue
  source=json.loads((folder/'source.json').read_text());audit=json.loads((folder/'pair-audit.json').read_text())
  pair=source['candidate_pair'];review=folder/'review.json'
  if not review.exists():
   save(review,{'status':'pending','reviewer':'','rationale':'','instruction':'',
                'source_sha256':filehash(folder/'source.json'),'initial_sha256':filehash(folder/f'{pair["op"]}.xlsx'),
                'target_sha256':filehash(folder/f'{pair["candidate"]}.xlsx'),
                'checked_cells':[],'allowed_other_edits':[],
                'review_scope':'Confirm source intent, candidate correctness, checked cells, preserved cells and fixed-input limitations.'})
  rows.append({'thread_id':folder.name,'status':json.loads(review.read_text())['status'],
               'url':source['url'],'title':source['title'],
               'sheet_changes':len(audit['sheets_added'])+len(audit['sheets_removed']),
               'target_error_cells':audit['candidate']['errors'],
               'cached_value_changes':audit['value_changes_common_sheets'],
               'metadata_difference_count':audit['source_metadata_value_changes'],
               'review_file':str(review.relative_to(root))})
 with (root/'review-queue.csv').open('w',newline='',encoding='utf-8-sig') as f:
  writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
 return {'pending':sum(r['status']=='pending' for r in rows),'total':len(rows)}

def compare_snapshot(actual,initial,manifest):
 issues=[];checks=manifest['checks'];mutable=refs(manifest['mutable_cells'])
 if set(actual['sheets'])!=set(manifest['sheet_names']):issues.append({'kind':'sheet_set_changed'})
 if actual.get('external_links') or actual.get('macro_binary'):issues.append({'kind':'external_links_or_macros'})
 for check in checks:
  got=cell(actual,check)
  if got and got.get('formula') is not None and not got.get('cache_present'):
   issues.append({'kind':'missing_formula_cache','sheet':check['sheet'],'cell':check['cell']});continue
  if not same_value(got,check['expected']):issues.append({'kind':'wrong_cached_value','sheet':check['sheet'],'cell':check['cell']})
  if check['require_formula'] and not (got and got.get('formula') is not None):
   issues.append({'kind':'formula_required','sheet':check['sheet'],'cell':check['cell']})
 for sheet in set(initial['sheets'])|set(actual['sheets']):
  aa=initial['sheets'].get(sheet,{});bb=actual['sheets'].get(sheet,{})
  for address in set(aa)|set(bb):
   if (sheet,address) in mutable:continue
   a=aa.get(address);b=bb.get(address)
   if not same_value(a,b) or (a or {}).get('formula')!=(b or {}).get('formula'):
    issues.append({'kind':'protected_cell_changed','sheet':sheet,'cell':address})
 return {'status':'CACHE_ONLY_NOT_FINAL','cached_checks_pass':not issues,'issues':issues,
         'formal_score':None,'note':'No recalculation occurred. Even a matching cache is not a validated solution. Formatting/charts and formula generalization are not scored.'}

def compile_review(folder,out):
 folder=Path(folder);out=Path(out)
 review=json.loads((folder/'review.json').read_text())
 if review.get('status')!='approved':raise ValueError('Review not approved; refusing to create evaluator')
 for field in ('reviewer','rationale','instruction'):
  if not isinstance(review.get(field),str) or not review[field].strip():raise ValueError('Missing review '+field)
 source=json.loads((folder/'source.json').read_text());pair=source['candidate_pair']
 initial=folder/f'{pair["op"]}.xlsx';target=folder/f'{pair["candidate"]}.xlsx'
 for name,path in [('source',folder/'source.json'),('initial',initial),('target',target)]:
  if review.get(name+'_sha256')!=filehash(path):raise ValueError('Review is stale: '+name)
 a=snapshot(initial);b=snapshot(target)
 if set(a['sheets'])!=set(b['sheets']):raise ValueError('Sheet additions/deletions need a different evaluator')
 if a['external_links'] or b['external_links'] or a['macro_binary'] or b['macro_binary']:raise ValueError('Unsupported external links/macros')
 selected=refs(review['checked_cells']);allowed=refs(review['allowed_other_edits'])
 if not selected:raise ValueError('No explicitly reviewed scoring cells')
 if selected & allowed:raise ValueError('Scoring and other-edit cells must be disjoint')
 checks=[]
 for ref in review['checked_cells']:
  c=cell(b,ref)
  if ref['sheet'] not in b['sheets'] or not c:raise ValueError('Missing target cell; blank/deletion tasks need explicit semantics')
  if c['type']=='e' or (c['formula'] is not None and not c['cache_present']):raise ValueError('Invalid target cache')
  checks.append({**ref,'expected':c,'require_formula':c['formula'] is not None})
 for ref in review['allowed_other_edits']:
  if ref['sheet'] not in a['sheets'] or not (cell(a,ref) or cell(b,ref)):raise ValueError('Unknown allowed-edit cell')
 if all(same_value(cell(a,c),c['expected']) for c in checks):raise ValueError('Initial already passes all value checks; formula-only task unsupported')
 manifest={'version':1,'thread_id':source['thread_id'],'source_url':source['url'],'status':'HUMAN_REVIEWED_CACHE_EVALUATOR',
           'reviewer':review['reviewer'],'review_sha256':filehash(folder/'review.json'),
           'initial_sha256':filehash(initial),'target_sha256':filehash(target),
           'sheet_names':list(a['sheets']),'checks':checks,
           'mutable_cells':review['checked_cells']+review['allowed_other_edits']}
 check=compare_snapshot(b,a,manifest)
 if not check['cached_checks_pass']:raise ValueError('Target violates reviewed invariants: '+json.dumps(check['issues'][:5]))
 if out.exists():raise ValueError('Output directory must be new')
 (out/'solver').mkdir(parents=True);(out/'private').mkdir()
 shutil.copyfile(initial,out/'solver/initial.xlsx');save(out/'solver/task.json',{'instruction':review['instruction']})
 shutil.copyfile(target,out/'private/target.xlsx');shutil.copyfile(folder/'review.json',out/'private/review.json')
 save(out/'private/evaluator.json',manifest)
 return {'status':manifest['status'],'checks':len(checks),'output':str(out)}

def inspect_output(bundle,output):
 bundle=Path(bundle);manifest=json.loads((bundle/'private/evaluator.json').read_text());initial=bundle/'solver/initial.xlsx'
 if filehash(initial)!=manifest['initial_sha256']:raise ValueError('Initial artifact modified')
 if filehash(bundle/'private/review.json')!=manifest['review_sha256']:raise ValueError('Review record modified')
 return compare_snapshot(snapshot(output),snapshot(initial),manifest)

if __name__=='__main__':
 p=argparse.ArgumentParser();s=p.add_subparsers(dest='cmd',required=True)
 q=s.add_parser('queue');q.add_argument('root')
 c=s.add_parser('compile');c.add_argument('folder');c.add_argument('--out',required=True)
 g=s.add_parser('inspect-output');g.add_argument('bundle');g.add_argument('workbook');g.add_argument('--out',required=True)
 a=p.parse_args()
 if a.cmd=='queue':result=queue(a.root)
 elif a.cmd=='compile':result=compile_review(a.folder,a.out)
 else:result=inspect_output(a.bundle,a.workbook);save(a.out,result)
 print(json.dumps(result,ensure_ascii=False,indent=2))
