"""Uniform engine-only rerun. No model calls, answer edits, or rubric changes."""
import json,sys,copy,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sidh.batch_native import recalculate,score
from sidh.pair_audit import snapshot
from sidh.excelforum import save
r=Path('runs/audit-fragments-006');original=json.loads((r/'comparison.json').read_text());result=copy.deepcopy(original);tasks={t['id']:t for t in json.loads((r/'tasks.json').read_text())};records=[]
soffice=sys.argv[1]
for arm,rows in result['results'].items():
 for row in rows:
  folder=r/arm/row['id']/'trial'
  if not (folder/'solver.json').exists() or not row.get('solver_edits_valid'):continue
  checks=[]
  for label in ['original','mutated']:
   source=folder/(label+'.xlsx');target,log=recalculate(source,folder/'recalculated-full',soffice)
   reference=json.loads((folder/(label+'-expected.json')).read_text());before=snapshot(folder/(label+'-inputs.xlsx'))
   check=score(before,snapshot(target),reference,tasks[row['id']]['output_cells']);check.update(case=label,engine_log=log,formula_input_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
   save(folder/(label+'-full-recalculation-verification.json'),check);checks.append(check)
  records.append({'arm':arm,'id':row['id'],'before':row['solved'],'after':all(c['passed'] for c in checks),'checks':checks})
  row['solved']=all(c['passed'] for c in checks);row['executions']=checks
  if row['solved']:row['issues']=[x for x in row['issues'] if x!='wrong_formula_result_or_protected_edit']
  row['utility']=int(row['solved'] or (not row['expected_admissible'] and not row['admitted']))
result['summary']={k:{'attempted':len(v),'approved':sum(x['valid_task'] for x in v),'solved':sum(x['solved'] for x in v),'repairs_used':sum(len(x['attempts'])>1 for x in v)} for k,v in result['results'].items()}
result['engine_correction']={'reason':'Existing dependent formula caches were not recomputed on convert. Clear all formula caches and set auto/fullCalcOnLoad/forceFullCalc before conversion.','all_executable_outputs_recomputed':True,'models_recalled':False,'formulas_or_rubric_changed':False,'raw_report_preserved':'comparison.json'}
save(r/'engine-correction.json',{'records':records,**result['engine_correction']});save(r/'comparison-full-recalculation.json',result);print(json.dumps(result['summary']),flush=True)
