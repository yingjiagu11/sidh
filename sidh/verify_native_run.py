"""Verify files saved by observed native Excel execution against an independent oracle.
This verifier does not itself launch/recalculate Excel; execution provenance is explicit.
"""
import argparse,json
from pathlib import Path
from .pair_audit import snapshot,same_value
from .excelforum import save,sha
from openpyxl.formula.translate import Translator

def resolved_formula(sheet, addr):
 f=(sheet.get(addr) or {}).get("formula")
 if not f:return None
 if f.get("text"):return f["text"]
 attrs=f.get("attributes",{})
 if attrs.get("t")!="shared":return None
 for origin,cell in sheet.items():
  base=cell.get("formula") or {}
  if base.get("text") and base.get("attributes",{}).get("t")=="shared" and base["attributes"].get("si")==attrs.get("si"):
   return Translator("="+base["text"],origin=origin).translate_formula(addr)[1:]
 return None


def verify(run,initial_path):
 run=Path(run);initial=snapshot(initial_path);solver=json.loads((run/'solver.json').read_text())
 expected_formulas={e['cell']:e['formula_or_value'][1:] for e in solver['edits']}
 mutations=json.loads((run/'mutation-inputs.json').read_text());results={}
 for label,file,ref,changes in [('original','solution.xlsx','reference-original.json',{}),('mutated','mutation-test.xlsx','reference-mutated.json',mutations)]:
  actual=snapshot(run/file);want=json.loads((run/ref).read_text());sheet=actual['sheets']['Sheet1'];fail=[];protected=[]
  for addr,value in want.items():
   got=sheet.get(addr,{});v=got.get('value');v='' if v is None else v
   if v!=value or not got.get('cache_present'):fail.append({'cell':addr,'expected':value,'actual':v})
  for addr,formula in expected_formulas.items():
   if resolved_formula(sheet,addr)!=formula:fail.append({'cell':addr,'issue':'formula_not_preserved'})
  for addr in set(initial['sheets']['Sheet1'])|set(sheet):
   if addr in want:continue
   before=initial['sheets']['Sheet1'].get(addr)
   expected={'type':'n','value':changes[addr]} if addr in changes and changes[addr] is not None else (None if addr in changes else before)
   if not same_value(expected,sheet.get(addr)):protected.append(addr)
  results[label]={'matched_cells':len(want)-sum('expected' in f for f in fail),'total_cells':len(want),
                  'failures':fail,'unexpected_input_changes':protected,'sheet_names_preserved':set(actual['sheets'])==set(initial['sheets']),
                  'passed':not fail and not protected and set(actual['sheets'])==set(initial['sheets']),
                  'xlsx_sha256':sha((run/file).read_bytes())}
 report={'source':'ExcelForum 1352369','scope':'one development task under explicitly normalized scope contract',
         'execution':'Observed Microsoft Excel native UI: formulas pasted into O5:O20, saved; inputs changed in a separate copy, saved; saved formula caches read back.',
         'oracle':'Independent Python membership/blank test; no candidate answer file used as ground truth.',
         'results':results,'all_passed':all(x['passed'] for x in results.values()),
         'limitations':['One task and two input configurations; not a benchmark accuracy estimate.','Manual native UI orchestration, not a headless scalable executor.','Human approval and held-out outer-loop acceptance remain unperformed.','Formula and cell-value preservation verified; not a comprehensive formatting/object audit.']}
 save(run/'native-verification.json',report);return report
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('run');p.add_argument('initial');a=p.parse_args();print(json.dumps(verify(a.run,a.initial),indent=2))
