"""Independent private references for the expanded, explicitly normalized tasks."""
from .real_outer import oracle as prior_oracle

def oracle(task,book):
 sh=task['sheet'];v={a:c['value'] for a,c in book['sheets'][sh].items()};kind=task['oracle'];out={}
 if kind=='single_value':
  for r in task['rows']:
   items=[v.get(c+str(r)) for c in 'ABC' if v.get(c+str(r)) is not None]
   if len(items)!=1:raise ValueError('Single-value domain violated')
   out['D'+str(r)]=items[0]
 elif kind=='msa_sum':
  for r in task['rows']:
   counties={str(v.get('F'+str(i),'')).strip() for i in range(4,62) if v.get('E'+str(i))==v.get('H'+str(r))}
   out['I'+str(r)]=sum(v.get('C'+str(i),0) or 0 for i in range(4,55) if v.get('B'+str(i)) in counties)
 elif kind=='month_count':
  months=['January','February','March','April','May','June','July','August','September','October','November','December']
  for r in range(13,16):
   for c in 'BCDEFG':
    month=months.index(v[c+'12'])+1
    out[c+str(r)]=sum(v.get('A'+str(i))==v.get('A'+str(r)) and v.get(j+'1')==month and v.get(j+str(i)) not in (None,'') for i in range(2,5) for j in 'BCDEFGH')
 elif kind=='arrears':
  total=v['F1'];monthly=v['F2'];q=int(total//monthly);rem=total%monthly
  series=([rem] if rem else [])+[monthly]*q
  for i,r in enumerate(task['rows']):out['B'+str(r)]=series[i] if i<len(series) else ''
 elif kind=='tiers':
  n=v['A9'];a=float(v['B3']);b=float(v['B4']);out['B9']=min(n,a)*v['C3']+max(0,min(n,b)-a)*v['C4']+max(0,n-b)*v['C5']
 elif kind=='id_match':
  lookup={a:c['value'] for a,c in book['sheets']['Sheet2'].items()}
  for r in task['rows']:
   hits=[i for i in range(2,44) if lookup.get('D'+str(i))==v['A'+str(r)] and lookup.get('H'+str(i))=='ABC']
   out['B'+str(r)]='Yes' if hits else ''
   out['D'+str(r)]='Yes' if any(lookup.get('J'+str(i))=='XYZ' for i in hits) else ''
 elif kind=='latest_test_count':
  out['E6']=sum(v.get('C'+str(i))==v['C6'] and (v.get('D'+str(i)) if v.get('D'+str(i)) not in (None,'') else v.get('B'+str(i)))==v['D5'] for i in range(11,17))
 elif kind=='rolling_three':
  cols=list('BCDEFGHIJKLM');index=next(i for i,c in enumerate(cols) if v[c+'3']==v['B1'])
  if index+3>=len(cols):raise ValueError('Three future months required')
  out['B6']=sum(v[c+'4'] for c in cols[index+1:index+4])
 elif kind=='wallet':
  for i in task['rows']:
   match=str(v.get('D'+str(i),'')).casefold()=='claim fulfilled' and str(v.get('E'+str(i),'')).casefold()=='reward credit'
   out['G'+str(i)]=(v.get('I'+str(i),0) or 0)-(v.get('H'+str(i),0) or 0) if match else 0
 elif kind=='ytd_itd':
  from datetime import datetime,timedelta
  date=lambda serial:datetime(1899,12,30)+timedelta(days=serial)
  cutoff=v['B3'];year=date(cutoff).year
  out['F9']=sum(v.get('C'+str(i),0) for i in range(7,21) if v['B'+str(i)]<=cutoff and date(v['B'+str(i)]).year==year)
  out['G9']=sum(v.get('C'+str(i),0) for i in range(7,21) if v['B'+str(i)]<=cutoff)
 elif kind=='excluded_commission':
  total=0
  for i in range(2,8):
   if str(v.get('C'+str(i),'')).casefold()=='x':continue
   amount=v['A'+str(i)];completed=v['B'+str(i)]
   total+=min(completed,amount*.5)*.05+max(0,completed-amount*.5)*.025
  out['E10']=total
 elif kind=='year_average':
  values=[v['D'+str(i)] for i in range(8,32) if v['I7']<=v['C'+str(i)]<=v['J7']]
  if not values:raise ValueError('At least one matching numeric observation required')
  out['I9']=sum(values)/len(values)
 else:return prior_oracle(task,book)
 return {sh:out}
