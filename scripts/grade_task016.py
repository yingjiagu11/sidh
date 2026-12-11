"""Grade filled workbooks on original and hidden boundary inputs without API calls."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sidh.task016_oracles import expected
from sidh.batch_native import patch,recalculate,score
from sidh.pair_audit import snapshot
from sidh.excelforum import save

def grade(task_id,submission,out,soffice,root=Path('runs/dev-tasks-016')):
 task=json.loads((root/'public'/task_id/'task.json').read_text())
 cases=json.loads((root/'private'/task_id/'cases.json').read_text())
 out=Path(out);out.mkdir(parents=True,exist_ok=True)
 submitted=snapshot(submission)
 if submitted['external_links'] or submitted['macro_binary']:
  raise ValueError('Only self-contained macro-free workbook submissions supported')
 results=[]
 for case in cases:
  work=out/case['name'];patch(root/task['initial'],work/'inputs.xlsx',case['edits'])
  before=snapshot(work/'inputs.xlsx');patch(submission,work/'submission.xlsx',case['edits'])
  target,log=recalculate(work/'submission.xlsx',work/'calculated',soffice,'en-US')
  want=expected(task,before);check=score(before,snapshot(target),want,task['output_cells'])
  check['case']=case['name'];save(work/'expected.json',want);save(work/'verification.json',check);results.append(check)
 result={'id':task_id,'passed':all(x['passed'] for x in results),'cases':results}
 save(out/'result.json',result);return result

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--id',required=True);p.add_argument('--submission',required=True)
 p.add_argument('--out',required=True);p.add_argument('--soffice',required=True);a=p.parse_args()
 r=grade(a.id,Path(a.submission),Path(a.out),a.soffice)
 print(json.dumps({'id':a.id,'passed':r['passed'],'cases':len(r['cases'])}));sys.exit(0 if r['passed'] else 1)
