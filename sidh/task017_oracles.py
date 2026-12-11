"""Scalar reference semantics independent of the Excel reference formulas."""
from datetime import datetime,timedelta
def expected(task,before):
 sheets=before['sheets'];sh=task['sheet'];cells=sheets[sh]
 def v(a,s=sh):return sheets[s].get(a,{}).get('value')
 def date(x):return datetime(1899,12,30)+timedelta(days=x)
 def low(x):return str(x).lower()
 out={};kind=task['kind']
 if kind=='adjacent_classes':
  i=2
  while i<=18:
   if i<18 and low(v(f'D{i}'))=='chrysophyceae' and low(v(f'D{i+1}'))=='synurophyceae':
    out.update({f'F{i}':'two classes combined',f'G{i}':v(f'E{i}')+v(f'E{i+1}'),f'F{i+1}':'SKIP',f'G{i+1}':''});i+=2
   else:out.update({f'F{i}':v(f'D{i}'),f'G{i}':v(f'E{i}')});i+=1
 elif kind=='holiday_filter':
  holidays={v(f'D{i}') for i in range(3,31) if v(f'D{i}') is not None}
  remaining=[v(f'E{i}') for i in range(3,13) if v(f'E{i}') not in holidays]
  out={f'J{i}':remaining[i-3] if i-3<len(remaining) else '' for i in range(3,13)}
 elif kind=='latest_note':
  for i in range(2,14):
   rows=[j for j in range(2,13) if low(v(f'B{j}','Note Entry'))=='manager' and v(f'C{j}','Note Entry')==v(f'B{i}')]
   if rows:
    row=min(rows,key=lambda j:(-v(f'A{j}','Note Entry'),j));out[f'C{i}']=v(f'D{row}','Note Entry')
   else:out[f'C{i}']=''
 elif kind=='season_weekday':
  for c in 'JKLMNOP':
   rates=[v(f'C{i}') for i in range(2,33) if v('F3')<=v(f'A{i}')<=v('G3') and ((date(v(f'A{i}')).weekday()+1)%7+1)==v(c+'2')]
   out[c+'3']=sum(rates)/len(rates) if rates else ''
 elif kind=='golf_strokes':
  allocations={i:0 for i in range(1,19)}
  for k in range(int(v('D5'))): allocations[(k%18)+1]+=1
  out={chr(c)+'6':v(chr(c)+'5')-allocations[v(chr(c)+'4')] for c in range(ord('F'),ord('W')+1)}
 elif kind=='segment_difference':
  out={f'B{i}':'' for i in range(2,29)};i=2
  while i<=28:
   if v(f'A{i}') is None:i+=1;continue
   first=i
   while i<28 and v(f'A{i+1}') is not None:i+=1
   out[f'B{first}']=abs(v(f'A{i}')-v(f'A{first}'));i+=1
 elif kind=='employee_month':
  months=['jan','feb','mar','apr','may','jun','jul','aug','sep','oct','nov','dec']
  for key,month,col in [('D','E','F'),('H','I','J'),('L','M','N')]:
   for i in range(3,8):out[f'{col}{i}']=sum(low(v(f'A{j}'))==low(v(f'{key}{i}')) and date(v(f'B{j}')).month==months.index(low(v(f'{month}{i}')))+1 for j in range(2,15))
 elif kind=='product_switch':
  for i in range(22,36):
   value=v(f'C{i}')
   if value is None or value=='':out[f'AN{i}']='';continue
   prefix,suffix=value.split(' ',1)
   target=prefix if v(f'L{i}')==1 else ('ND' if prefix=='VR' else 'VR') if v(f'M{i}')==1 else 'E'
   out[f'AN{i}']=target+' '+suffix
 else:raise ValueError(kind)
 return {sh:out}
