import json,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sidh.sample007_oracles import oracle
from sidh.batch_native import patch
from sidh.pair_audit import snapshot
from sidh.excelforum import save
r=Path('runs/expanded-007');ts=json.loads((r/'tasks.json').read_text());expected=[([109],[42]),(['Yes','No','Yes','Yes','Yes','Yes',''],['','Yes','No','Yes','Yes','Yes','']),(['W','W','W'],['','L','W']),([2],[3]),([10,14,17],[0,10,14]),(['','','Oct','Oct','','',''],['Oct','Oct','','','','','']),([4000,3000,7000,'',''],[4000,3000,7000,2000,0])];checks=[]
for t,answers in zip(ts,expected):
 for label,changes,want in [('original',{},answers[0]),('mutated',t['mutations'],answers[1])]:
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'input.xlsx';patch(r/t['initial'],p,{t['sheet']:changes});got=oracle(t,snapshot(p))
   assert list(got[t['sheet']].values())==want,(t['id'],label,got,want)
   save(r/'fixtures'/t['id']/(label+'-expected.json'),got);checks.append({'id':t['id'],'case':label,'expected':got,'passed':True})
save(r/'oracle-checks.json',checks);print('14 independently hand-checked fixture cases passed')
