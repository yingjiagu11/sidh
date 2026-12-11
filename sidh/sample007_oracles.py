"""Independent Python references for round007; never passed to Solver."""
from datetime import datetime,timedelta

def oracle(task,book):
 sh=task['sheet'];v={a:c['value'] for a,c in book['sheets'][sh].items()};kind=task['oracle'];rows=task['rows'];out={}
 val=lambda s,a:book['sheets'][s].get(a,{}).get('value')
 present=lambda x:x is not None and x!=''
 date=lambda x:datetime(1899,12,30)+timedelta(days=x)
 if kind=='text_product':
  out['D13']=sum((v['A'+str(i)] if isinstance(v['A'+str(i)],(int,float)) else v.get('D'+str(i),0))*v['C'+str(i)] for i in rows)
 elif kind=='yes_no':
  for i in rows:out['J'+str(i)]='Yes' if present(v.get('F'+str(i))) else 'No' if present(v.get('G'+str(i))) else ''
 elif kind=='win_loss':
  for i in rows:out['C'+str(i)]=str(v['B'+str(i)])[0].upper() if present(v.get('B'+str(i))) else ''
 elif kind=='unique_projects':
  canon=lambda x:str(int(float(x)))
  out['G2']=len({canon(v['B'+str(i)]) for i in rows if present(v.get('B'+str(i))) and date(v['C'+str(i)]).year==v['G1']})
 elif kind=='week_counts':
  for i in rows:out['B'+str(i)]=sum(str(val(s,'E'+str(j))).casefold()==str(v['A'+str(i)]).casefold() for s in ['Mon','Tues','Wed','Thur','Fri'] for j in range(2,101))
 elif kind=='sep_oct':
  for i in rows:out['B'+str(i)]='Oct' if datetime(2023,9,1)<=date(v['C'+str(i)])<=datetime(2023,9,30) and datetime(2023,10,1)<=date(v['D'+str(i)])<=datetime(2023,10,31) else ''
 elif kind=='weight_fallback':
  for i in rows:
   m=val('Sheet2','M'+str(i+16));l=val('Sheet2','L'+str(i+16));c=v.get('C'+str(i))
   out['E'+str(i)]=m if present(m) else l*1000 if present(l) else c*1000 if present(c) else ''
 else:raise ValueError('Unknown round007 oracle')
 return {sh:out}
