import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sidh.pair_audit import snapshot
from sidh.batch_native import patch
from sidh.excelforum import save,sha
root=Path(__file__).resolve().parents[1];run=root/'runs/outer-real-004';tasks=[]
def make(tid,kind,rows,outputs,keep,scope,contract,mutations,source_end=None):
 folder=root/'runs/real-data/pilot'/tid;s=json.loads((folder/'source.json').read_text());src=folder/(str(s['candidate_pair']['op'])+'.xlsx');book=snapshot(src)
 changes={sh:{addr:None for addr in cells if sh!='Sheet1' or addr not in keep} for sh,cells in book['sheets'].items()}
 dest=run/'fixtures'/tid/'initial.xlsx';patch(src,dest,changes)
 text=s['text'].split(source_end)[0] if source_end else s['text']
 task={'id':tid,'split':'dev','admissible':kind!='reject','oracle':kind,'sheet':'Sheet1','rows':rows,'output_cells':[{'sheet':'Sheet1','cell':a} for a in outputs],'initial':str(dest.relative_to(run)),'source_text':text,'scope_note':scope,'contract':contract,'mutations':mutations,'review_status':'AGENT_REVIEWED_NOT_HUMAN_APPROVED','source_url':s['url'],'original_workbook_sha256':sha(src.read_bytes()),'preparation':'Masked prior outputs and answer/example annotations; retained original styles and specified input cells only. Source excerpts explicitly scoped.','retained_cells':sorted(keep)}
 save(dest.parent/'review.json',task);tasks.append(task)
make('1352369','membership',list(range(5,21)),[f'O{r}' for r in range(5,21)],{f'{c}{r}' for c in ['I','N'] for r in range(4,21)},'Use Sheet1 old list I5:I20 and new list N5:N20; outputs O5:O20. Scope normalized to actual populated list; use Repeat/Unique and empty string for blank new entries.','Check each N5:N20 against entire I5:I20, Repeat if member, Unique otherwise, empty string for blank. Do not count within new list.',{'N5':15,'N6':99999999,'N7':None,'N8':0,'I20':88888888,'N20':88888888})
make('1365104','bands',list(range(2,11)),[f'A{r}' for r in range(2,11)],{'A1','B1','C1'}|{f'{c}{r}' for c in ['B','C'] for r in range(2,11)},'Initial question and accepted first solution only (posts1-6), Sheet1 C2:C10 to A2:A10. Later revised coding scheme is out of scope. Scores nonnegative integers.','Use original bands: 0-599 AS60;600-639 AS24;640-679 AS26;680-729 AS25;730+ AS21. Output all9rows; B contains old codes and is not the mapping table.',{f'C{r}':v for r,v in zip(range(2,11),[0,565,599,600,639,640,679,680,730])},'[POST 7]')
make('1372461','adjacent',list(range(10,36)),[f'D{r}' for r in range(10,36)],{f'{c}{r}' for c in ['A','B'] for r in range(10,37)},'Sheet1 A10:B36 inputs, D10:D35 outputs; each output compares its row to the NEXT row. Only the primary A:B example is included.','R only if both ordered values equal nextrow; otherwise X only if both are swapped; otherwise empty. R takes priority when both equal. Do not compare previous row.',{'A10':7,'B10':8,'A11':7,'B11':8,'A12':8,'B12':7,'A13':8,'B13':9,'A34':0,'B34':0,'A35':0,'B35':0,'A36':0,'B36':1})
make('1424743','reject',[],[],{'C5','D5','E5','F5','H5'}|{f'{c}{r}' for c in ['C','D','E','F','H'] for r in range(6,9)},'Use only the supplied initial workbook. Do not invent missing revised attachments or choose silently among later conflicting rules.','Reject: later posts change FIN behavior and C/D blank cases, refer to an unavailable fourth row/revised workbook, and endorse two behaviorally different solutions. No unique current contract can be established.',{})
save(run/'development-tasks.json',tasks)
print([(t['id'],len(t['output_cells'])) for t in tasks])
