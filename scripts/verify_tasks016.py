import os
import sys,json,hashlib
from pathlib import Path
r=Path(__file__).resolve().parents[1];sys.path[:0]=[str(r),str(r/'scripts')]
from grade_task016 import grade
from sidh.excelforum import save
from sidh.batch_native import patch
from sidh.task016_oracles import expected
from sidh.pair_audit import snapshot
root=r/'runs/dev-tasks-016';rows=[]
for t in json.load(open(root/'tasks.json')):
 i=t['id'];p=root/'private'/i
 ok=grade(i,p/'reference.xlsx',p/'verification',os.environ.get('SIDH_SOFFICE', 'soffice'),root)
 assert ok['passed'],(i,ok)
 vals=expected(t,snapshot(root/t['initial']))
 patch(root/t['initial'],p/'constant.xlsx',{sh:{a:'='+str(v) for a,v in cs.items()} for sh,cs in vals.items()})
 bad=grade(i,p/'constant.xlsx',p/'negative-control',os.environ.get('SIDH_SOFFICE', 'soffice'),root)
 assert not bad['passed'],i
 rows.append(dict(id=i,reference_passed=True,cases=len(ok['cases']),constant_rejected=True))
 print(rows[-1],flush=True)
save(root/'verification.json',rows)
