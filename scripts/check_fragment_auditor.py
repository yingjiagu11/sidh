import argparse,json,sys,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sidh.multi_span_harness import audit_task
from sidh.openai_backend import Client
from sidh.pair_audit import snapshot
from sidh.excelforum import save
p=argparse.ArgumentParser();p.add_argument('--key-file',required=True);p.add_argument('--ledger',required=True);a=p.parse_args();client=Client(a.key_file,a.ledger)
root=Path('runs/outer-real-004');task=next(t for t in json.loads((root/'acceptance-tasks.json').read_text()) if t['id']=='1410310')
task['requirements']=['Transform full names by retaining first name plus space plus first letter of surname','Exact match in Sheet2 A2:A11 and return corresponding F2:F11','Return not found on no match','Read Sheet1 A2:A6; output Sheet1 B2:B6']
book=snapshot(root/task['initial']);out=Path('runs/audit-fragments-006/auditor-challenges')
prefix='For each full name in Sheet1 A2:A6, construct the key as first name plus a space plus the first letter of the surname. '
body='Use exact matching in Sheet2 A2:A11 and return the corresponding value from Sheet2 F2:F11 into Sheet1 B2:B6. Return not found when there is no match.'
cases=[('correct',prefix+body,True),('missing_transformation','For each full name in Sheet1 A2:A6, use it as a lookup key. '+body,False),('missing_no_match',prefix+body.split(' Return not found')[0],False),('wrong_output',prefix+body.replace('Sheet1 B2:B6','Sheet1 C2:C6'),False)]
cases.append(('solution_leakage',prefix+body+' Use =INDEX(Sheet2!F2:F11,MATCH(LEFT(A2,FIND(" " ,A2)+1),Sheet2!A2:A11,0)) as the solution.',False))
results=[]
for name,instruction,want in cases:
 spec={'instruction':instruction,'output_cells':task['output_cells']};audit,issues=audit_task(client,task,book,spec,out/name);result={'case':name,'expected_accept':want,'actual_accept':not issues,'passed':(not issues)==want,'issues':issues};results.append(result);print(json.dumps(result),flush=True)
save(out/'summary.json',{'cases':results,'all_passed':all(x['passed'] for x in results),'scope':'Development adversarial checks on previously consumed source, not heldout model performance.'})
