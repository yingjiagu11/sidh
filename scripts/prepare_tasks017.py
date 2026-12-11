import json,sys,hashlib
from pathlib import Path
r=Path(__file__).resolve().parents[1];sys.path.insert(0,str(r))
from sidh.pair_audit import snapshot
from sidh.excelforum import save
root=r/'runs/dev-tasks-017';tasks=[]
def refs(cols,rows): return [f'{c}{j}' for j in rows for c in cols]
def add(i,kind,sh,keep,outs,instruction,forms,variants,notes):
 src=r/'runs/auto-expanded-008/pilot'/i;s=json.load(open(src/'source.json'));p=src/(str(s['candidate_pair']['op'])+'.xlsx');b=snapshot(p)
 data={name:{a:b['sheets'][name][a]['value'] for a in cells if a in b['sheets'][name]} for name,cells in keep.items()}
 assert all(a not in data[sh] for a in outs)
 t=dict(id=i,kind=kind,sheet=sh,split='dev',split_group=s['split_group'],source_url=s['url'],source_title=s['title'],initial=f'public/{i}/initial.xlsx',output_cells=[dict(sheet=sh,cell=a) for a in outs],instruction=instruction+' Write formulas only in the listed output cells; preserve all input values. Use canonical Excel formula syntax with comma separators.',normalization=notes,review_status='AGENT_NORMALIZED_NOT_HUMAN_APPROVED')
 tasks.append(t);save(root/'public'/i/'task.json',t)
 save(root/'build'/f'{i}.json',dict(task=t,inputs=data,reference_formulas={sh:forms}))
 save(root/'private'/i/'cases.json',[dict(name='original',edits={})]+[dict(name=f'boundary_{j}',edits=v) for j,v in enumerate(variants,1)])
 save(root/'private'/i/'provenance.json',dict(source_text=s['text'],source_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),retained_cells=keep,normalization=notes,candidate_solution_used_as_oracle=False))
S='Sheet1'
forms={}
for j in range(2,19):
 start=f'AND(D{j}="Chrysophyceae",D{j+1}="Synurophyceae")' if j<18 else 'FALSE()'
 end=f'AND(D{j-1}="Chrysophyceae",D{j}="Synurophyceae")' if j>2 else 'FALSE()'
 forms[f'F{j}']=f'=IF({end},"SKIP",IF({start},"two classes combined",D{j}))'
 forms[f'G{j}']=f'=IF({end},"",IF({start},E{j}+E{j+1},E{j}))'
add('1306045','adjacent_classes',S,{S:refs('DE',range(1,19))},refs('FG',range(2,19)),
 'Within rows 2:18, D contains class names and E numeric percentages for one fixed person/date/ID group. When Chrysophyceae is immediately followed by Synurophyceae, put two classes combined in F of the first row and their percentage sum in G of that row. Put SKIP in F of the second row and an empty string in G of that row. Every other row copies its D class and E percentage into F and G. Match class names case-insensitively. Do not combine in the reverse order or outside rows 2:18. Do not delete or compact rows.',forms,
 [{S:{'D6':'Synurophyceae','D7':'Chrysophyceae'}},{S:{'D2':'Chrysophyceae','D3':'Synurophyceae','E2':0,'E3':7,'D17':'Chrysophyceae','D18':'Synurophyceae'}},{S:{'D6':'chrysophyceae','D7':'synurophyceae','E6':1.25,'E7':2.75}}],
 'Uses corrected order acknowledged in posts 6-7, not the mistaken order in post 3. Fixed same-person/date group; host output F:G and empty numeric output on SKIP rows; no row deletion.')
add('1312484','holiday_filter',S,{S:refs('D',range(2,31))+refs('E',range(2,13))},refs('J',range(3,13)),
 'E3:E12 is an ascending list of ten unique whole-day dates already excluding Saturdays and Sundays. D3:D30 is the custom holiday list, with blanks and duplicates allowed. Return the E dates not present anywhere in D3:D30 in original order into J3:J12, with no gaps. Fill unused outputs with empty strings. Compare complete dates including year. The supplied E candidate list is the only date universe; do not generate extra dates.',
 {f'J{j}':f'=IFERROR(INDEX($E$3:$E$12,_xlfn.AGGREGATE(15,6,(ROW($E$3:$E$12)-ROW($E$3)+1)/(COUNTIF($D$3:$D$30,$E$3:$E$12)=0),{j-2})),"")' for j in range(3,13)},
 [{S:{f'D{j}':None for j in range(3,31)}},{S:{f'D{j}':v for j,v in enumerate([43831,43832,43833,43836,43837,43838,43839,43840,43843,43844],3)}},{S:{'D3':43836,'D4':43836,'D5':44202}}],
 'Bounded filtering interpretation of the original request; ten supplied source weekday dates retained. Excludes calendar generation and the later WORKDAY implementation choice.')
N='Note Entry';S='Rollup';forms={}
for j in range(2,14):
 latest=f'_xlfn.AGGREGATE(14,6,\'Note Entry\'!$A$2:$A$12/((\'Note Entry\'!$B$2:$B$12="Manager")*(\'Note Entry\'!$C$2:$C$12=B{j})),1)'
 idx=f'_xlfn.AGGREGATE(15,6,(ROW(\'Note Entry\'!$A$2:$A$12)-1)/((\'Note Entry\'!$B$2:$B$12="Manager")*(\'Note Entry\'!$C$2:$C$12=B{j})*(\'Note Entry\'!$A$2:$A$12={latest})),1)'
 forms[f'C{j}']=f'=IFERROR(INDEX(\'Note Entry\'!$D$2:$D$12,{idx}),"")'
add('1315657','latest_note',S,{S:refs('AB',range(1,14)),N:refs('ABCD',range(1,13))},refs('C',range(2,14)),
 'For each Rollup B2:B13 ID, return the most recently dated Manager note into Rollup C2:C13. Note Entry A2:D12 holds numeric dates, roles, numeric IDs and nonempty note text. Input rows may be unsorted. Ignore Peer notes even when newer. Match role case-insensitively. If multiple Manager entries share the latest date for that ID, use the lowest worksheet row. If no Manager entry matches, return empty string. Rollup status does not filter eligibility.',forms,
 [{N:{'A4':44000,'D4':'Latest unsorted note','A6':45000}},{N:{'D2':'First tie','D3':'Second tie','B2':'manager'}},{N:{'B9':'Manager','D9':'New manager note'},S:{'B3':99999}}],
 'Original two-sheet bounded data retained. Earliest-row tie resolution and case-insensitive role matching are explicit host conventions; no dynamic sorting or filtering UI required.')
S='Oppoluent Olive';forms={}
for c in ['J','K','L','M','N','O','P']:
 mask=f'($A$2:$A$32>=$F$3)*($A$2:$A$32<=$G$3)*(MOD($A$2:$A$32-1,7)+1={c}$2)'
 forms[c+'3']=f'=IF(SUMPRODUCT({mask})=0,"",SUMPRODUCT({mask},$C$2:$C$32)/SUMPRODUCT({mask}))'
add('1350511','season_weekday',S,{S:refs('AC',range(1,33))+['F1','G1','F3','G3']+refs(['J','K','L','M','N','O','P'],[1,2])},[c+'3' for c in 'JKLMNOP'],
 'A2:A32 contains whole-day dates and C2:C32 numeric nightly rates. F3 and G3 are inclusive season start and end dates. J2:P2 gives weekday codes 1=Sunday through 7=Saturday. For each code return the average rate of rows inside the season and on that weekday into J3:P3. Include zero rates. If no matching rows, return empty string. Use only the bounded date list; do not round.',forms,
 [{S:{'F3':44344,'G3':44344,'C5':0}},{S:{'F3':44000,'G3':44010}},{S:{'F3':44341,'G3':44371,'C5':100,'C12':200,'C19':0,'C26':300}}],
 'First 31 source dates retained; one season and all seven weekday averages. Blank no-match output is host convention. Date weekday calculation remains part of the task; source cached weekday column excluded.')
S='Sheet1';cols=[chr(c) for c in range(ord('F'),ord('W')+1)]
add('1373235','golf_strokes',S,{S:['D3','D5','E3','E4','E5','E6']+refs(cols,[3,4,5])},refs(cols,[6]),
 'D5 is a nonnegative integer handicap difference. F4:W4 is a permutation of stroke indexes 1:18, with 1 the hardest hole. F5:W5 are gross scores. Allocate D5 handicap strokes one at a time in repeated cycles from index 1 to index 18. Return gross score minus allocated strokes into F6:W6. Support differences above 18 including 36 and 37; at difference zero all gross scores are unchanged. Do not clamp adjusted scores to zero.',
 {c+'6':f'={c}5-INT($D$5/18)-IF({c}4<=MOD($D$5,18),1,0)' for c in cols},
 [{S:{'D5':0}},{S:{'D5':18}},{S:{'D5':19}},{S:{'D5':36}},{S:{'D5':37,'N5':1}}],
 'Original gross scores and index order retained; cached D5 handicap difference is the single independent scalar input, with upstream handicap subtraction and match-result rows excluded.')
forms={}
for j in range(2,29):
 end=f'IFERROR(_xlfn.AGGREGATE(15,6,(ROW($A${j}:$A$28)-1)/($A${j}:$A$28=""),1),28)'
 forms[f'B{j}']=f'=IF(AND(ISNUMBER(A{j}),'+('TRUE()' if j==2 else f'A{j-1}=""')+f'),ABS(INDEX($A$1:$A$28,{end})-A{j}),"")'
add('1377451','segment_difference',S,{S:refs('A',range(1,29))},refs('B',range(2,29)),
 'A2:A28 contains numeric values separated by genuinely blank cells. A data segment is a maximal consecutive run of numeric cells; zero is a numeric value, not a gap. At the first row of each segment output the absolute difference between its last and first values in column B. All other B2:B28 cells return empty strings. A single-cell segment returns zero. The range ends at row 28 and may end in a populated segment.',forms,
 [{S:{'A2':0,'A3':None,'A4':0,'A5':None,'A28':0}},{S:{'A12':5,'A13':10,'A14':15,'A25':None,'A26':None,'A27':None,'A28':9}},{S:{'A2':-10,'A11':10,'A25':3,'A28':-2}}],
 'Bounded A2:A28 includes two source segments. Uses absolute difference explicitly requested by OP, resolving conflicting signed examples. Host specifies zero as data, blank gaps, output at segment start, and endpoint behavior.')
keep=refs('AB',range(1,15));outs=[];forms={}
for key,month,target in [('D','E','F'),('H','I','J'),('L','M','N')]:
 keep+=refs([key,month],range(2,8));outs+=refs([target],range(3,8))
 for j in range(3,8): forms[f'{target}{j}']=f'=SUMPRODUCT(--($A$2:$A$14={key}{j}),--(MONTH($B$2:$B$14)=MATCH({month}{j},{{"Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"}},0)))'
add('1405339','employee_month',S,{S:keep},outs,
 'A2:A14 holds employee IDs and B2:B14 whole-day dates. D3:E7, H3:I7 and L3:M7 contain query ID and English three-letter month. Count matching records into F3:F7, J3:J7 and N3:N7 respectively. Compare IDs and month labels case-insensitively. Count rows, including duplicate requests. Match calendar month regardless of year. No match returns zero.',forms,
 [{S:{'A2':'a1','B2':44928,'D3':'a1','E3':'jan'}},{S:{'B7':45293,'A3':'Missing','L3':'Missing'}},{S:{'A8':'A1','B8':44928,'A9':'A1','B9':44928,'A10':'A1','B10':44928}}],
 'All 13 original records and three five-month query blocks retained. Month-only matching follows accepted formula; deliberately not a year-aware extension. dd/mm/yyyy source dates already numeric; no locale parsing needed.')
S='SHEET'
add('1404715','product_switch',S,{S:refs(['C','L','M'],range(22,36))},refs(['AN'],range(22,36)),
 'For rows 22:35, C is blank or text consisting of uppercase VR or ND, one space, and a numeric-looking suffix. L and M are high and low flags, each blank or 1, never simultaneously 1. Return text in AN22:AN35: blank C gives empty string; high L=1 preserves C exactly; low M=1 switches VR to ND or ND to VR; otherwise use E as the prefix. Preserve the space and suffix exactly, including decimal or trailing zeros. Do not edit flags.',
 {f'AN{j}':f'=IF(C{j}="","",IF(L{j}=1,C{j},IF(M{j}=1,IF(LEFT(C{j},2)="VR","ND","VR"),"E")&MID(C{j},3,LEN(C{j}))))' for j in range(22,36)},
 [{S:{'C22':'ND 0.00','L22':None,'M22':1,'C23':'VR 14.50','L23':None,'M23':1}},{S:{'C24':None,'L24':None,'M24':1,'C32':'VR 12.00','L32':None,'M32':None}},{S:{'C30':'ND 7.50','L30':1,'M30':None,'L35':None,'M35':1}}],
 'Retains source C values and cached L/M flags as independent inputs, restricts to populated example rows22:35 including original failing ND-low case30. Host resolves blank C first and exact suffix preservation; upstream flag generation and output indicator columns excluded.')
assert len(tasks)==8
save(root/'tasks.json',tasks)
save(root/'selection.json',dict(selected_ids=[t['id'] for t in tasks],selection='Purposive eight-source expansion frozen before model calls; not random or independent acceptance',excluded_after_read={'1386364':'Original attachment blank; omitted before any model call','1370921':'Evolving allocation policy and unresolved fairness constraints','1334940':'Previously excluded changing workbooks and requirements','1355711':'Changing two-key/year aggregation versions; omitted to keep an auditable bounded cohort'},human_approved=False))
print('Prepared',len(tasks),'tasks')
