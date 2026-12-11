"""Independent scalar Python oracles for the frozen new-source pilot."""
def expected(task,before):
 s=before['sheets'][task['sheet']]
 def v(a): return s.get(a,{}).get('value')
 kind=task['kind'];out={}
 if kind=='weighted_yield':
  denominator=sum(v(f'G{i}') or 0 for i in range(3,20))
  out['C20']=sum((v(f'C{i}') or 0)*(v(f'G{i}') or 0) for i in range(3,20))/denominator if denominator else ''
 elif kind=='digit_overlap':
  for i in range(7,11):
   digits=set(str(int(v(f'A{i}'))));prior=set(''.join(str(int(v(f'A{j}'))) for j in range(i-3,i)))
   out[f'B{i}']=len(digits & prior)
 elif kind=='issue_price':
  for i in range(4,7):
   matches=[v(f'E{j}') for j in range(4,10) if v(f'B{j}')==v(f'H{i}') and v(f'C{j}')<=v(f'I{i}')<=v(f'D{j}')]
   assert len(matches)<=1
   out[f'J{i}']=matches[0] if matches else ''
 else: raise ValueError(kind)
 return {task['sheet']:out}
