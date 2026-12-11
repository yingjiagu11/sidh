"""Research executor: surgical OOXML cell patching and real LibreOffice recalculation.

This is an experiment adapter, not a workbook redesign/export utility. Original
ZIP parts outside changed sheets are copied verbatim; all execution uses copies.
"""
import json, os, re, subprocess, tempfile, zipfile, posixpath
from pathlib import Path
from xml.etree import ElementTree as E
from .pair_audit import snapshot, same_value, NS, RID
from .verify_native_run import resolved_formula

M=NS['m']
def q(name): return '{'+M+'}'+name
def colrow(addr):
 m=re.fullmatch(r'([A-Z]+)([1-9][0-9]*)',addr)
 if not m: raise ValueError('Invalid address')
 n=0
 for x in m[1]: n=n*26+ord(x)-64
 return int(m[2]),n

def patch(source, target, edits):
 """edits maps sheet -> address -> scalar/formula/None. None clears a cell."""
 with zipfile.ZipFile(source) as zin:
  rels={x.attrib['Id']:x.attrib['Target'] for x in E.fromstring(zin.read('xl/_rels/workbook.xml.rels'))}
  paths={}
  for sh in E.fromstring(zin.read('xl/workbook.xml')).find(q('sheets')):
   t=rels[sh.attrib[RID]];paths[sh.attrib['name']]=t.lstrip('/') if t.startswith('/') else posixpath.normpath('xl/'+t)
  if set(edits)-set(paths):raise ValueError('Unknown sheet')
  replacements={}
  for name,changes in edits.items():
   tree=E.fromstring(zin.read(paths[name]));data=tree.find(q('sheetData'))
   for addr,value in changes.items():
    rn,cn=colrow(addr);row=next((x for x in data if int(x.attrib['r'])==rn),None)
    if row is None:
     row=E.Element(q('row'),{'r':str(rn)});data.append(row);data[:]=sorted(data,key=lambda x:int(x.attrib['r']))
    cell=next((x for x in row if x.attrib['r']==addr),None)
    if cell is None:cell=E.SubElement(row,q('c'),{'r':addr})
    for x in list(cell):cell.remove(x)
    cell.attrib.pop('t',None)
    if isinstance(value,str) and value.startswith('='):E.SubElement(cell,q('f')).text=value[1:]
    elif isinstance(value,str):
     cell.set('t','inlineStr');E.SubElement(E.SubElement(cell,q('is')),q('t')).text=value
    elif value is not None:E.SubElement(cell,q('v')).text=str(value)
    row[:]=sorted(row,key=lambda x:colrow(x.attrib['r'])[1])
   replacements[paths[name]]=E.tostring(tree,encoding='utf-8',xml_declaration=True)
  Path(target).parent.mkdir(parents=True,exist_ok=True)
  with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as zout:
   for item in zin.infolist():zout.writestr(item,replacements.get(item.filename,zin.read(item.filename)))

def invalidate_formula_caches(source,target):
 """Force fresh evaluation of existing dependencies as well as newly edited formulas."""
 count=0
 with zipfile.ZipFile(source) as zin,zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as zout:
  for item in zin.infolist():
   data=zin.read(item.filename)
   if item.filename.startswith('xl/worksheets/') and item.filename.endswith('.xml'):
    tree=E.fromstring(data)
    for cell in tree.findall('.//m:sheetData/m:row/m:c',NS):
     if cell.find(q('f')) is not None:
      for value in list(cell.findall(q('v'))):cell.remove(value);count+=1
    data=E.tostring(tree,encoding='utf-8',xml_declaration=True)
   elif item.filename=='xl/workbook.xml':
    tree=E.fromstring(data);calc=tree.find(q('calcPr'))
    if calc is None:calc=E.SubElement(tree,q('calcPr'))
    calc.attrib.update(calcMode='auto',fullCalcOnLoad='1',forceFullCalc='1')
    data=E.tostring(tree,encoding='utf-8',xml_declaration=True)
   zout.writestr(item,data)
 return count

def recalculate(source,outdir,soffice,locale=None):
 """locale=None keeps the frozen behaviour of earlier runs; e.g. 'en-US' pins TEXT()/date formatting."""
 outdir=Path(outdir).resolve();outdir.mkdir(parents=True,exist_ok=True)
 target=outdir/Path(source).name
 if target==Path(source).resolve():raise ValueError('Recalculate into a separate output directory')
 # Never mistake a prior successful conversion for a fresh execution.
 if target.exists():target.unlink()
 with tempfile.TemporaryDirectory(prefix='sidh-lo-') as temp:
  staged=Path(temp)/Path(source).name
  removed=invalidate_formula_caches(source,staged)
  profile=Path(temp)/'profile';(profile/'user').mkdir(parents=True)
  loc='' if not locale else f'<item oor:path="/org.openoffice.Setup/L10N"><prop oor:name="ooSetupSystemLocale" oor:op="fuse"><value>{locale}</value></prop></item><item oor:path="/org.openoffice.Setup/L10N"><prop oor:name="ooLocale" oor:op="fuse"><value>{locale}</value></prop></item>'
  (profile/'user/registrymodifications.xcu').write_text('''<?xml version="1.0"?><oor:items xmlns:oor="http://openoffice.org/2001/registry"><item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item><item oor:path="/org.openoffice.Office.Calc/Content/Update"><prop oor:name="Link" oor:op="fuse"><value>2</value></prop></item>'''+loc+'''</oor:items>''')
  env=None if not locale else {**os.environ,'LANG':locale.replace('-','_')+'.UTF-8','LC_ALL':locale.replace('-','_')+'.UTF-8'}
  proc=subprocess.run([str(soffice),'-env:UserInstallation='+profile.as_uri(),'--headless','--convert-to','xlsx:Calc MS Excel 2007 XML','--outdir',str(outdir),str(staged)],capture_output=True,text=True,timeout=60,env=env)
  if proc.returncode or not target.exists():raise RuntimeError('Recalculation failed: '+proc.stderr[:500]+proc.stdout[:500])
  return target,proc.stdout.strip()+f' [cleared {removed} existing formula caches; forced full calculation]'

def score(initial,actual,expected,output_cells):
 bad=[];matched=0
 for sheet,values in expected.items():
  for addr,want in values.items():
   got=actual['sheets'].get(sheet,{}).get(addr,{})
   value=got.get('value');value='' if value is None and want=='' else value
   ok=same_value({'value':want},{'value':value}) and got.get('type')!='e' and got.get('cache_present') and bool(got.get('formula'))
   matched+=int(bool(ok))
   if not ok:bad.append({'sheet':sheet,'cell':addr,'expected':want,'actual':value})
 protected=[];outputs={(r['sheet'],r['cell']) for r in output_cells}
 for name,cells in initial['sheets'].items():
  after=actual['sheets'].get(name,{})
  for addr in set(cells)|set(after):
   if (name,addr) in outputs:continue
   a=cells.get(addr,{});b=after.get(addr,{})
   # Recalculation may legitimately change an existing dependent formula's cache.
   if a.get('formula'):
    if resolved_formula(cells,addr)!=resolved_formula(after,addr):protected.append([name,addr,'formula'])
   elif b.get('formula') or not same_value(a,b):protected.append([name,addr,'input_value'])
 return {'matched':matched,'total':sum(len(v) for v in expected.values()),'failures':bad,'protected_changes':protected,'passed':not bad and not protected and set(initial['sheets'])==set(actual['sheets'])}
