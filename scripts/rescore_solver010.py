import os
"""Regrade saved, unchanged answers with OOXML future-function serialization.
Raw protocol/results remain immutable. No model calls or answer repairs.
"""
import hashlib,json,re
from pathlib import Path
from run_solver010 import validate
from grade_task009 import grade
from sidh.batch_native import patch
from sidh.excelforum import save
FUTURE={'AGGREGATE','MINIFS','MAXIFS'}
def serialize(formula):
 # Preserve quoted text and sheet names, including escaped quotes.
 parts=re.split(r'("(?:[^"]|"")*"|\'(?:[^\']|\'\')*\')',formula)
 for i in range(0,len(parts),2):
  parts[i]=re.sub(r'(?<![\w.])([A-Za-z_][\w.]*)\s*(?=\()',lambda m:'_xlfn.'+m[1].upper() if m[1].upper() in FUTURE else m[0],parts[i])
 return ''.join(parts)
def main():
 assert serialize('=AGGREGATE(15,6,A1:A3,1)')=='=_xlfn.AGGREGATE(15,6,A1:A3,1)'
 assert serialize('="AGGREGATE("&\'AGGREGATE(\'!A1')=='="AGGREGATE("&\'AGGREGATE(\'!A1'
 assert serialize('=_xlfn.AGGREGATE(15,6,A1:A3,1)')=='=_xlfn.AGGREGATE(15,6,A1:A3,1)'
 root=Path('runs/dev-tasks-009');run=Path('runs/solver-baseline-010');out=run/'serialized-rescore';out.mkdir(exist_ok=True)
 raw=json.loads((run/'summary.json').read_text());assert raw['completed']==20 and raw['stop'] is None
 tasks=json.loads((root/'tasks.json').read_text());rows=[]
 save(out/'protocol.json',{'operation':'OOXML function prefix serialization only','future_functions':sorted(FUTURE),'model_calls':0,'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'all_20_tasks_regraded':True,'posthoc_engine_correction':True})
 for t in tasks:
  folder=out/t['id'];a=json.loads((run/t['id']/'answer.json').read_text());row={'id':t['id'],'title':t['title_zh'],'passed':False,'changed_formulas':0}
  try:
   validate(t,a);edits={}
   for e in a['edits']:
    f=serialize(e['formula_or_value']);edits.setdefault(e['sheet'],{})[e['cell']]=f;row['changed_formulas']+=f!=e['formula_or_value']
   patch(root/t['initial'],folder/'submission.xlsx',edits)
   row.update(grade(t['id'],folder/'submission.xlsx',folder/'grading',os.environ.get('SIDH_SOFFICE', 'soffice'),root))
  except Exception as e:row['failure']=type(e).__name__+': '+str(e)
  row['answer_sha256']=hashlib.sha256((run/t['id']/'answer.json').read_bytes()).hexdigest();save(folder/'result.json',row);rows.append(row)
  print(json.dumps({'id':t['id'],'passed':row['passed'],'changed_formulas':row['changed_formulas']}),flush=True)
 save(out/'summary.json',{'completed':len(rows),'passed':sum(r['passed'] for r in rows),'api_calls':0,'results':rows})
if __name__=='__main__':main()
