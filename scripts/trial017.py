from run_pipeline011 import call_cached, compact, snapshot, SOLVER_PROMPT, SOLVE, coverage, validate, serialize, patch, save, Path
from grade_task017 import grade
def trial(client,task,root,folder,instruction,soffice):
 folder=Path(folder);answer=call_cached(client,folder,'solver','pipeline017_solver',{'instruction':instruction,'initial':compact(snapshot(root/task['initial'])),'required_output_cells':task['output_cells']},SOLVER_PROMPT,SOLVE)
 result={'solved':False,'edits_valid':False,'executions':[],'coverage':coverage(task,answer)}
 try:validate(task,answer)
 except ValueError as e:result['failure']=str(e)
 else:
  result['edits_valid']=True;edits={}
  for e in answer['edits']:edits.setdefault(e['sheet'],{})[e['cell']]=serialize(e['formula_or_value'])
  patch(root/task['initial'],folder/'submission.xlsx',edits)
  checked=grade(task['id'],folder/'submission.xlsx',folder/'grading',soffice,root)
  result.update(solved=checked['passed'],executions=checked['cases'])
 save(folder/'trial-result.json',result);return result
