"""Private semantic references: plain Python, not executing Excel/candidate formulas."""
from datetime import datetime,timedelta
from math import floor

def expected(task,book):
 data={s:{a:c['value'] for a,c in cs.items()} for s,cs in book['sheets'].items()};s=task['sheet'];v=data[s];k=task['kind'];out={};get=lambda a:v.get(a);num=lambda x:isinstance(x,(int,float)) and not isinstance(x,bool)
 eq=lambda x,y:str(x).casefold()==str(y).casefold()
 date=lambda x:datetime(1899,12,30)+timedelta(days=x)
 if k=='currency':
  c=next(c for c in 'MNO' if eq(v[c+'5'],v['D6']))
  for i in range(8,11):out[f'D{i}']=v[c+str(next(j for j in range(6,9) if eq(v['L'+str(j)],v['C'+str(i)])))]
 elif k=='color_sum':
  for i in range(7,11):out[f'C{i}']=sum(v[f'G{j}'] for j in range(7,14) if eq(v[f'F{j}'],v[f'B{i}']))
 elif k=='months':
  a,b=get('A1'),get('B1')
  if a is None or b is None:out['C1']=''
  else:
   lo,hi=sorted([date(a),date(b)]);m=(hi.year-lo.year)*12+hi.month-lo.month-(hi.day<lo.day);out['C1']=m*(1 if b>=a else -1)
 elif k=='weeks':
  for c in 'CD':
   cols='BCDEFGH' if v[c+'10']==v['B2'] else 'IJKLMNO'
   for i in [5,6]:out[c+str(i+6)]=sum(v[x+str(i)] for x in cols)
 elif k=='compact':
  vals=[data['Sheet1'].get(f'A{i}') for i in range(2,11) if data['Sheet1'].get(f'A{i}') not in (None,'')]
  for i in range(2,7):out[f'A{i}']=vals[i-2] if i-2<len(vals) else ''
 elif k=='orders':
  lines=data['Order lines']
  for i in range(2,6):
   for c,service in [('C','EC'),('D','')]:out[c+str(i)]=sum(lines[f'D{j}'] for j in range(2,15) if eq(lines[f'A{j}'],v[f'B{i}']) and eq(lines[f'B{j}'],v[f'A{i}']) and eq(lines.get(f'C{j}') or '',service))
 elif k=='sorted_unique':
  vals=sorted(set(data['EU'][f'BT{i}'] for i in range(2,16)))
  for i in range(19,27):out[f'A{i}']=vals[i-19] if i-19<len(vals) else ''
 elif k=='unique_dates':
  for c in 'FGH':
   d=date(v[c+'3']);out[c+'4']=len({v[f'B{i}'] for i in range(4,37) if (date(v[f'B{i}']).year,date(v[f'B{i}']).month)==(d.year,d.month)})
 elif k=='roles':
  for i in range(14,17):
   for c in 'BCD':out[c+str(i)]='X' if any(v[f'A{j}']==v[f'A{i}'] and eq(v[f'B{j}'],v[c+'13']) for j in range(2,11)) else ''
 elif k=='sales50':
  for i in range(51,56):out[f'C{i}']=sum(v[f'C{j}'] for j in range(2,44) if eq(v[f'A{j}'],v[f'B{i}']) and v[f'C{j}']>50)
 elif k=='earliest':
  for i in range(2,5):out[f'E{i}']=min(v[f'B{j}'] for j in range(2,21) if eq(v[f'A{j}'],v[f'D{i}']))
 elif k=='margin':
  for i in range(5,11):out[f'F{i}']=v[f'E{i}']*100/(100-v['I5'])
 elif k=='ending':
  assert all(v[f'A{i}']<=v[f'A{i+1}'] for i in range(2,81))
  for i in range(4,17):
   matches=[j for j in range(2,82) if v[f'A{j}']<=v[f'D{i}']];out[f'E{i}']=v[f'B{matches[-1]}'] if matches else ''
 elif k=='repeat':
  seq=[]
  for i in range(2,5):
   assert v[f'B{i}']>=0 and v[f'B{i}']==int(v[f'B{i}']);seq.extend([v[f'A{i}']]*int(v[f'B{i}']))
  assert len(seq)<=8
  for i in range(2,10):out[f'C{i}']=seq[i-2] if i-2<len(seq) else ''
 elif k=='delivery':
  for i in range(2,7):
   start=floor(v[f'A{i}'])+v[f'B{i}']%1;end=floor(v[f'C{i}'])+v[f'D{i}']%1;actual=floor(v[f'E{i}'])+v[f'F{i}']%1
   assert start<=end
   out[f'G{i}']='EARLY' if actual<start else 'LATE' if actual>end else 'ON TIME'
 elif k=='max_suffix':
  xs=[v[f'E{i}'] for i in range(2,41) if str(v[f'B{i}']).casefold().endswith(str(v['H4']).casefold()) and not eq(v[f'C{i}'],'TOTAL')];assert xs;out['I4']=max(xs)
 elif k=='average':
  for i in range(6,11):
   vals=[v[c+str(i)] for c in 'DEFGHIJ' if 'let go' not in str(v[c+'5']).casefold() and num(v.get(c+str(i)))];assert vals;out[f'C{i}']=sum(vals)/len(vals)
 elif k=='bands':
  units=v['H1'];assert units>=0 and int(units)==units
  bins=[0,0,0]
  for i in range(1,int(units)+1):bins[0 if i<=350 else 1 if i<=650 else 2]+=1
  out=dict(zip(['I2','J2','K2'],bins))
 elif k=='hours':
  for i in range(3,11):
   total=0
   for a,b in [('B','C'),('D','E')]:
    lo,hi=v.get(a+str(i)),v.get(b+str(i))
    if isinstance(lo,str) or isinstance(hi,str):continue
    minutes=round(((hi or 0)-(lo or 0))*1440,8);assert minutes>=0;total+=minutes
   out[f'F{i}']=(total-(30 if total>=361 else 0))/1440
 elif k=='tiers':
  for i in range(1,31):
   n=v[f'B{i}'];assert n>=0 and n==int(n);out[f'C{i}']=next(rate for low,high,rate in [(0,100,2),(100,500,2.5),(500,2000,3),(2000,10000,3.5),(10000,30000,4),(30000,100000,4.5),(100000,float('inf'),5)] if low<=n<high)
 else:raise ValueError(k)
 assert set(out)=={x['cell'] for x in task['output_cells']}
 return {s:out}
