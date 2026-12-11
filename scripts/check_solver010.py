"""Local positive/negative controls for the baseline submission validator."""
import json
from pathlib import Path
from run_solver010 import validate
from sidh.pair_audit import snapshot
from sidh.excelforum import save
root=Path('runs/dev-tasks-009');positive=negative=0
for task in json.loads((root/'tasks.json').read_text()):
 book=snapshot(root/'private'/task['id']/'reference.xlsx')
 edits=[dict(r,formula_or_value='='+book['sheets'][r['sheet']][r['cell']]['formula']['text']) for r in task['output_cells']]
 validate(task,{'edits':edits});positive+=1
 for bad in [[],edits+edits[:1],[dict(e,formula_or_value='=WEBSERVICE("https://example.com")') for e in edits]]:
  try:validate(task,{'edits':bad})
  except ValueError:negative+=1
  else:raise AssertionError('Invalid submission accepted')
result={'valid_reference_submissions_accepted':positive,'negative_controls_rejected':negative}
save(Path('runs/solver-baseline-010/validator-controls.json'),result);print(result)
