import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sidh.pair_audit import snapshot
from sidh.batch_native import patch
from sidh.excelforum import save,sha
r=Path(__file__).resolve().parents[1]/'runs/outer-real-004';tasks=[]
def make(tid,kind,rows,outputs,keep,scope,contract,mutations,end=None,freeze=()):
 f=r/'acceptance-sources'/tid;s=json.loads((f/'source.json').read_text());src=f/'initial-original.xlsx';b=snapshot(src)
 changes={sh:{a:None for a in cells if a not in keep.get(sh,set())} for sh,cells in b['sheets'].items()}
 for sh,a in freeze:changes[sh][a]=b['sheets'][sh][a]['value']
 dst=r/'fixtures'/tid/'initial.xlsx';patch(src,dst,changes)
 t={'id':tid,'split':'acceptance','admissible':True,'oracle':kind,'sheet':'Sheet1','rows':rows,'output_cells':[{'sheet':'Sheet1','cell':a} for a in outputs],'initial':str(dst.relative_to(r)),'source_text':s['text'].split(end)[0] if end else s['text'],'scope_note':scope,'contract':contract,'mutations':mutations,'review_status':'AGENT_REVIEWED_NOT_HUMAN_APPROVED','source_url':s['url'],'original_workbook_sha256':sha(src.read_bytes()),'preparation':'Masked previous outputs, retained listed input cells; time classification uses frozen displayed E inputs. No candidate workbook accessed.','retained_cells':{k:sorted(v) for k,v in keep.items()},'frozen_input_cells':list(freeze)}
 save(dst.parent/'review.json',t);tasks.append(t)
make('1410310','name_lookup',list(range(2,7)),[f'B{i}' for i in range(2,7)],{'Sheet1':{'A1','B1'}|{f'A{i}' for i in range(2,7)},'Sheet2':{f'{c}{i}' for c in ['A','F'] for i in range(1,12)}},'Sheet1 A2:A6 full names to B2:B6; Sheet2 A2:A11 short-name lookup keys and F2:F11 values. Use the post2 missing-match label not found. Keys are unique, names have first and last components.','For each fullname, form first name plus space plus first letter of surname; exact lookup in Sheet2 A2:A11, return corresponding F; no match -> not found. No fuzzy or substring matching.',{'A2':'Missing Person','A3':'Noah Taylor','A4':'Emily James','A6':'Sophia Carter'},'[POST 3]')
make('1390797','odd_count',[],['F4'],{'Sheet1':{'D3','F3'}|{f'D{i}' for i in range(4,14)}},'Original odd-number question only, posts1-8; Sheet1 D4:D13 inputs, F4 single formula output. Ignore text, count numeric odd integers. No helper cells or VBA.','Count numeric odd integers in D4:D13 once per cell; ignore text and blank; no helper column. Numeric input domain integers, may include negative and zero.',{'D4':0,'D5':-3,'D6':'A','D7':None,'D8':10,'D9':7,'D10':-2,'D11':'D','D12':9,'D13':2},'[POST 9]')
make('1427850','time_break',[2,3],['H2','H3'],{'Sheet1':{'E1','E2','E3','H1'}},'Focus on original break classification subtask only: Sheet1 E2:E3 current time values (text hh:mm or numeric Excel time fraction), write H2:H3. Date/time-zone conversion and duration columns are outside this task; E displayed values frozen as inputs.','If start time E is strictly greater than noon return Break 2; otherwise Break 1 including exactly noon. Parse text times instead of comparing text lexicographically or text against numbers.',{'E2':0.5,'E3':0.5006944444444444},freeze=[('Sheet1','E2'),('Sheet1','E3')])
save(r/'acceptance-tasks.json',tasks)
selection=json.loads((r/'acceptance-selection.json').read_text());selection['selected_ids']=[t['id'] for t in tasks];selection['remaining_not_used']={d['thread_id']:'First three supported tasks filled predeclared cap; not evaluated, now considered inspected and unavailable for future fresh holdout.' for d in selection['candidates'][3:]};selection['label_freeze_before_model_calls']=True;save(r/'acceptance-selection.json',selection)
print([(t['id'],len(t['output_cells'])) for t in tasks])
