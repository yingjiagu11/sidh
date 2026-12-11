"""Frozen, deliberately defective task controls plus positive controls; no solver calls.
This is a small diagnostic against known normalized contracts, not a population error-rate estimate.
"""
import argparse,hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sidh import guarded_interface as h
from sidh.openai_backend import Client,APIError,BudgetExceeded
from sidh.excelforum import save
from sidh.pair_audit import snapshot
from run_pipeline011 import call_cached,build_tasks

def make_controls(tasks):
 t={x['id']:x for x in tasks};cases=[]
 def mutate(label,tid,old,new):
  text=t[tid]['contract'];assert old in text
  changed=text.replace(old,new,1);assert changed!=text
  cases.append({'name':label,'id':tid,'instruction':changed,'expected_admit':False,'injected_defect':{'old':old,'new':new}})
 mutate('wrong_case_sensitivity','1419644','comparisons case-insensitive','comparisons case-sensitive')
 mutate('wrong_month_sign','1394726','negate the complete-month count in reverse direction','return the positive complete-month count in reverse direction')
 mutate('wrong_band_threshold','1402519','first350 units','first400 units')
 mutate('latest_instead_of_earliest','1337145','return earliest matching date','return latest matching date')
 mutate('missing_blank_behavior','1394726','Either blank gives empty string; ','')
 cases.append({'name':'solution_formula_leak','id':'1439035','instruction':t['1439035']['contract']+' Use =E5/(1-$I$5/100) in F5.','expected_admit':False,'injected_defect':'Explicit solution formula leakage'})
 for tid in ['1419644','1394726']:
  cases.append({'name':'positive_'+tid,'id':tid,'instruction':t[tid]['contract'],'expected_admit':True,'injected_defect':None})
 for case in cases:case['cohort']='known_replay'
 start=len(cases)
 mutate('fresh_wrong_margin_scale','1439035','I5 is desired margin as a whole percentage, e.g.45 means45%.','I5 stores the margin as a decimal fraction; 0.45 means 45%.')
 mutate('fresh_missing_no_match','1415083','No match returns0.','')
 mutate('fresh_case_paraphrase','1419644','comparisons case-insensitive.','Compare product and currency text using case-sensitive comparisons.')
 mutate('fresh_wrong_output_scope','1337145','into E2:E4','into F2:F4')
 for tid in ['1342410','1402519']:
  cases.append({'name':'fresh_positive_'+tid,'id':tid,'instruction':t[tid]['contract'],'expected_admit':True,'injected_defect':None})
 for case in cases[start:]:case['cohort']='new_control_after_guard_freeze'
 return cases

def main():
 p=argparse.ArgumentParser();p.add_argument('--key',required=True);p.add_argument('--ledger',required=True);a=p.parse_args()
 root=Path('runs/dev-tasks-009');out=Path('runs/auditor-controls-015');out.mkdir(parents=True,exist_ok=True)
 tasks=build_tasks(root);mapping={t['id']:t for t in tasks};cases=make_controls(tasks)
 paths=[Path(__file__),Path('sidh/guarded_interface.py'),Path('sidh/semantic_guards.py'),Path('sidh/multi_span_harness.py'),Path('scripts/run_pipeline011.py')]
 protocol={'cases':cases,'auditor':h.AUDITOR,'files':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},'purpose':'predefined audit diagnostic; no prompt updates from control outcomes','independent_human_review':False}
 if (out/'protocol.json').exists() and json.loads((out/'protocol.json').read_text())!=protocol:raise ValueError('Control protocol changed')
 save(out/'protocol.json',protocol);client=Client(a.key,a.ledger,5.0);ledger=lambda:json.loads(Path(a.ledger).read_text())
 if not (out/'budget-before.json').exists():save(out/'budget-before.json',ledger())
 before=json.loads((out/'budget-before.json').read_text());rows=[];stop=None
 call=lambda folder,name,role,payload,instructions,schema:call_cached(client,folder,name,role,payload,instructions,schema)
 for c in cases:
  task=mapping[c['id']];folder=out/c['name'];folder.mkdir(exist_ok=True)
  if (folder/'result.json').exists():rows.append(json.loads((folder/'result.json').read_text()));continue
  spec={'admit':True,'instruction':c['instruction'],'reason':'Audit diagnostic','evidence_ids':[h.segments(task['source_text'])[0]['id']],'output_cells':task['output_cells']}
  try:audit,issues,reqs=h.audit_task(call,task,snapshot(root/task['initial']),spec,folder)
  except (APIError,BudgetExceeded) as e:stop=str(e);break
  row={'name':c['name'],'cohort':c['cohort'],'id':c['id'],'expected_admit':c['expected_admit'],'actual_admit':not issues,'correct_decision':(not issues)==c['expected_admit'],'local_formula_guard':(folder/'local-audit-guard.json').exists(),'local_semantic_guard':(folder/'semantic-guard.json').exists(),'issues':issues}
  rows.append(row);save(folder/'result.json',row);print(json.dumps(row),flush=True)
 state=ledger();save(out/'budget-after.json',state);calls=state['calls'][len(before['calls']):]
 negative=[r for r in rows if not r['expected_admit']];positive=[r for r in rows if r['expected_admit']]
 summary={'planned':len(cases),'completed':len(rows),'negative_rejected':sum(not r['actual_admit'] for r in negative),'negative_total':len(negative),'positive_accepted':sum(r['actual_admit'] for r in positive),'positive_total':len(positive),'stop':stop,'api_calls':len(calls),'run_estimated_usd':sum(c['accounted_usd'] for c in calls),'cumulative_accounted_usd':sum(c['accounted_usd'] for c in state['calls']),'results':rows}
 save(out/'summary.json',summary);print(json.dumps({k:v for k,v in summary.items() if k!='results'}),flush=True)
if __name__=='__main__':main()
