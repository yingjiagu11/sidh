import json,sys,hashlib,shutil
from pathlib import Path
r=Path(__file__).resolve().parents[1];sys.path.insert(0,str(r))
from sidh.pair_audit import snapshot
from sidh.excelforum import save
out=r/'runs/dev-tasks-016';tasks=[]
inventory=json.load(open(r/'runs/dev-tasks-016/candidate-inventory.json'))
def add(i,kind,sh,keep,outs,contract,forms,variants,notes):
 sdir=r/'runs/auto-expanded-008/pilot'/i;s=json.load(open(sdir/'source.json'));p=sdir/(str(s['candidate_pair']['op'])+'.xlsx');b=snapshot(p)
 assert i in dict(inventory['eligible'])
 data={a:b['sheets'][sh][a]['value'] for a in keep if a in b['sheets'][sh]}
 t=dict(id=i,kind=kind,sheet=sh,split='dev',split_group=s['split_group'],source_url=s['url'],source_title=s['title'],initial=f'public/{i}/initial.xlsx',output_cells=[dict(sheet=sh,cell=a) for a in outs],instruction=contract+' Write formulas only in the listed output cells; preserve all input values. Use canonical Excel formula syntax with comma separators.',normalization=notes,review_status='AGENT_NORMALIZED_NOT_HUMAN_APPROVED')
 tasks.append(t)
 save(out/'build'/f'{i}.json',dict(task=t,inputs={sh:data},reference_formulas={sh:forms}))
 save(out/'public'/i/'task.json',t)
 save(out/'private'/i/'cases.json',[dict(name='original',edits={})]+[dict(name=f'boundary_{j}',edits={sh:v}) for j,v in enumerate(variants,1)])
 save(out/'private'/i/'provenance.json',dict(source_text=s['text'],source_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),retained_cells=keep,normalization=notes,candidate_solution_used_as_oracle=False))
S='Sheet1'
add('1353192','weighted_yield',S,[f'{c}{j}' for j in range(2,20) for c in 'ACG']+['A20'],['C20'],
 'C3:C19 contains station yields as fractions and G3:G19 contains nonnegative total run times in Excel days. Return the run-time-weighted average yield in C20. Blank yields occur only at zero run time and contribute zero. If total run time is zero return an empty string. Do not round.',
 {'C20':'=IF(SUM(G3:G19)=0,"",SUMPRODUCT(C3:C19,G3:G19)/SUM(G3:G19))'},
 [{'G'+str(j):0 for j in range(3,20)}, {'G'+str(j):(.5 if j==5 else 0) for j in range(3,20)}, {'C3':0,'G3':.25,'C5':.1,'G5':.5}],
 'Original 17 station yields and cached run times retained as scalar inputs; source time-calculation formulas excluded. Zero-total empty behavior is an explicit host convention.')
forms={}
for j in range(7,11):
 forms[f'B{j}']='='+'+'.join(f'IF(AND(ISNUMBER(SEARCH("{d}",A{j}&"")),ISNUMBER(SEARCH("{d}",A{j-3}&A{j-2}&A{j-1}))),1,0)' for d in range(10))
add('1393846','digit_overlap',S,['A1']+[f'A{j}' for j in range(2,11)],[f'B{j}' for j in range(7,11)],
 'A2:A10 contains nonnegative integers with ordinary decimal representation and no padded leading zeros. For each row 7 through 10, count distinct digits appearing both in that row A value and anywhere in the preceding three A cells. Return B7:B10. Each matching digit counts once despite repeats in either side. Zero is represented by the single digit 0. Ignore the five-cell and MAX subtasks.',forms,
 [{'A4':111,'A5':222,'A6':333,'A7':112233}, {'A4':123,'A5':456,'A6':789,'A7':0}, {'A4':0,'A5':0,'A6':0,'A7':0,'A8':123,'A9':123,'A10':456}],
 'Bounded distinct-digit three-row subtask including accepted deduplication follow-up; original A2:A10 retained and output B7:B10 blanked. Host specifies numeric zero representation.')
S='Tabelle1'
add('1419997','issue_price',S,[f'{c}{j}' for j in range(3,10) for c in 'BCDE']+[f'{c}{j}' for j in range(3,7) for c in 'HI']+['J3'],['J4','J5','J6'],
 'B4:E9 contains numeric item ID, inclusive issue-from, inclusive issue-to and numeric price. H4:I6 contains query item ID and issue number. Return prices in J4:J6 for exact item matches with issue between both inclusive endpoints. Intervals for the same item do not overlap. Return empty string when no interval matches; a matched zero price remains zero.',
 {f'J{j}':f'=IF(COUNTIFS($B$4:$B$9,H{j},$C$4:$C$9,"<="&I{j},$D$4:$D$9,">="&I{j})=0,"",SUMIFS($E$4:$E$9,$B$4:$B$9,H{j},$C$4:$C$9,"<="&I{j},$D$4:$D$9,">="&I{j}))' for j in range(4,7)},
 [{'I4':202305,'I5':202103,'I6':999999},{'I4':202306,'H5':99,'I6':202201},{'E5':0,'I4':202307,'I5':202212,'I6':202212}],
 'Original price table and three queries retained. Non-overlap and unmatched-empty behavior are explicit host conventions; no-match and zero-price boundary cases added.')
save(out/'tasks.json',tasks);save(out/'selection.json',dict(inventory=inventory,selected=[t['id'] for t in tasks],selection='Purposive small diverse development pilot; no model-result-based selection',excluded_after_read={'1334940':'Many revised requirements and multiple changing workbooks','1364384':'Very large attachment and shifting matching columns'},previous_model_exposure=False,held_out_acceptance=False))
g=(r/'scripts/grade_task009.py').read_text().replace('task009_oracles','task016_oracles').replace('dev-tasks-009','dev-tasks-016');(r/'scripts/grade_task016.py').write_text(g)

