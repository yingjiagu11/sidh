import os
import sys,json,hashlib
from pathlib import Path
r=Path(__file__).resolve().parents[1];sys.path[:0]=[str(r),str(r/'scripts')]
from grade_task017 import grade
from sidh.excelforum import save
from sidh.batch_native import patch
from sidh.task017_oracles import expected
from sidh.pair_audit import snapshot
root=r/'runs/dev-tasks-017';rows=[]
soffice=os.environ.get('SIDH_SOFFICE', 'soffice')
for t in json.load(open(root/'tasks.json')):
 i=t['id'];p=root/'private'/i
 spec=json.load(open(root/'build'/f'{i}.json'))
 # Artifact export can misclassify scalar nested INDEX/AGGREGATE as a spill.
 # Install reference formulas with the same existing scalar OOXML writer used by Solver.
 patch(root/t['initial'],p/'reference.xlsx',spec['reference_formulas'])
 ok=grade(i,p/'reference.xlsx',p/'verification',soffice,root)
 if not ok['passed']:
  print(json.dumps(ok),flush=True);raise ValueError('Reference failed '+i)
 vals=expected(t,snapshot(root/t['initial']))
 formula=lambda v:'="'+v.replace('"','""')+'"' if isinstance(v,str) else '='+str(v)
 patch(root/t['initial'],p/'constant.xlsx',{sh:{a:formula(v) for a,v in cs.items()} for sh,cs in vals.items()})
 bad=grade(i,p/'constant.xlsx',p/'negative-control',soffice,root)
 assert bad['cases'][0]['passed'] and not bad['passed'],i
 rows.append(dict(id=i,reference_passed=True,cases=len(ok['cases']),constant_rejected=True,cells=sum(c['total'] for c in ok['cases'])))
 print(rows[-1],flush=True)
save(root/'verification.json',rows)
files=list(root.glob('public/*/task.json'))+list(root.glob('public/*/initial.xlsx'))+list(root.glob('private/*/cases.json'))+list(root.glob('private/*/provenance.json'))+[root/'tasks.json',root/'selection.json',root/'isolation.json']
save(root/'manifest.json',{'files':{str(p.relative_to(r)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}})
