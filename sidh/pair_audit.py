"""Read-only OOXML audit of recalculated candidate pairs, not semantic validation."""
import argparse, collections, json, math, posixpath, zipfile
from pathlib import Path
from xml.etree import ElementTree as E
from .excelforum import save
NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
RID='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'

def snapshot(path):
 with zipfile.ZipFile(path) as z:
  if sum(i.file_size for i in z.infolist())>150_000_000:raise ValueError('expanded workbook exceeds 150 MB limit')
  def xml(name):return E.fromstring(z.read(name))
  strings=[]
  if 'xl/sharedStrings.xml' in z.namelist():
   strings=[''.join(t.text or '' for t in s.findall('.//m:t',NS)) for s in xml('xl/sharedStrings.xml')]
  rels={e.attrib['Id']:e.attrib['Target'] for e in xml('xl/_rels/workbook.xml.rels')}
  book=xml('xl/workbook.xml');sheets={};formula_count=0;cache_missing=0;errors=0
  for sheet in book.find('m:sheets',NS):
   target=rels[sheet.attrib[RID]]
   name=target.lstrip('/') if target.startswith('/') else posixpath.normpath('xl/'+target)
   if name not in z.namelist():raise ValueError('unknown sheet relationship')
   cells={}
   for c in xml(name).findall('.//m:sheetData/m:row/m:c',NS):
    v=c.find('m:v',NS);f=c.find('m:f',NS);typ=c.attrib.get('t','n');raw=None if v is None else v.text
    if typ=='s':value=strings[int(raw)]
    elif typ=='inlineStr':value=''.join(t.text or '' for t in c.findall('.//m:t',NS))
    elif typ=='b':value=raw=='1'
    elif typ=='n' and raw is not None:value=float(raw)
    else:value=raw
    if value is None and f is None:continue
    formula_count+=int(f is not None);cache_missing+=int(f is not None and v is None);errors+=int(typ=='e')
    cells[c.attrib['r']]={'type':typ,'value':value,'formula':None if f is None else {'text':f.text,'attributes':dict(f.attrib)},'cache_present':v is not None}
   sheets[sheet.attrib['name']]=cells
  return {'sheets':sheets,'formula_count':formula_count,'missing_formula_cache':cache_missing,'errors':errors,
          'external_links':any(x.startswith('xl/externalLinks/') for x in z.namelist()),
          'macro_binary':any(x.endswith('vbaProject.bin') for x in z.namelist())}

def same_value(a,b):
 a=a or {};b=b or {};x=a.get('value');y=b.get('value')
 if isinstance(x,(int,float)) and not isinstance(x,bool) and isinstance(y,(int,float)) and not isinstance(y,bool):
  return math.isclose(x,y,rel_tol=1e-9,abs_tol=1e-9)
 return type(x)==type(y) and x==y and (a.get('type')=='e')==(b.get('type')=='e')

def audit_pair(folder):
 source=json.loads((folder/'source.json').read_text());p=source['candidate_pair']
 a=snapshot(folder/f'{p["op"]}.xlsx');b=snapshot(folder/f'{p["candidate"]}.xlsx')
 common=set(a['sheets'])&set(b['sheets']);changes=[];formula_changes=0
 for sheet in sorted(common):
  aa=a['sheets'][sheet];bb=b['sheets'][sheet]
  for cell in sorted(set(aa)|set(bb)):
   before=aa.get(cell);after=bb.get(cell)
   changed_formula=(before or {}).get('formula')!=(after or {}).get('formula')
   formula_changes+=int(changed_formula)
   value_changed=not same_value(before,after)
   if value_changed or changed_formula:changes.append({'sheet':sheet,'cell':cell,'value_changed':value_changed,'formula_changed':changed_formula,'initial':before,'candidate':after})
 result={'thread_id':source['thread_id'],'url':source['url'],'title':source['title'],
         'status':'NEEDS_SEMANTIC_AUDIT','value_changes_common_sheets':sum(c['value_changed'] for c in changes),'value_or_formula_changes_common_sheets':len(changes),'formula_changes_common_sheets':formula_changes,
         'source_metadata_value_changes':p.get('differing_cells'),
         'sheets_added':sorted(set(b['sheets'])-set(a['sheets'])),'sheets_removed':sorted(set(a['sheets'])-set(b['sheets'])),
         'initial':{k:v for k,v in a.items() if k!='sheets'},'candidate':{k:v for k,v in b.items() if k!='sheets'},
         'changes':changes,'warning':'Value differences are candidate review locations, not a validated evaluator. Cached values were read, not recomputed.'}
 save(folder/'pair-audit.json',result)
 return {k:v for k,v in result.items() if k not in ('changes','warning')}

def run(root):
 root=Path(root);reports=[]
 for f in sorted((root/'pilot').iterdir()):
  if not f.is_dir():continue
  try:reports.append(audit_pair(f))
  except Exception as e:reports.append({'thread_id':f.name,'status':'READ_FAILED','error':str(e)})
 count=collections.Counter(r['status'] for r in reports)
 summary={'sample_size':len(reports),'status_counts':dict(count),'scope':'development pilot only',
          'pairs_with_sheet_changes':sum(bool(r.get('sheets_added') or r.get('sheets_removed')) for r in reports),
          'pairs_with_target_error_cells':sum(r.get('candidate',{}).get('errors',0)>0 for r in reports),
          'pairs_with_missing_target_cache':sum(r.get('candidate',{}).get('missing_formula_cache',0)>0 for r in reports),
          'pairs_with_value_or_formula_count_disagreement':sum(r.get('value_or_formula_changes_common_sheets')!=r.get('source_metadata_value_changes') for r in reports if r['status']!='READ_FAILED'),
          'pairs_with_diff_count_disagreement':sum(r.get('value_changes_common_sheets')!=r.get('source_metadata_value_changes') for r in reports if r['status']!='READ_FAILED'),
          'note':'All readable pairs remain unverified. Metadata uses a different/undocumented value comparison rule; disagreements need review.', 'pairs':reports}
 save(root/'pilot-audit.json',summary);print(json.dumps({k:v for k,v in summary.items() if k!='pairs'},indent=2))
 return summary
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root');run(p.parse_args().root)
