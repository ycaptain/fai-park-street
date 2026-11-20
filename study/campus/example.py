"""Post-test teaching case. Find a visible Orange near miss, no model selection."""
from routes import *
c=json.load(open('clock.json'));pool=defaultdict(list)
for i,r in enumerate(stream('scored')):
 if r['picks']['tracker']==0 and r['picks']['eta']==1 and r['y'][0]<r['y'][1]:pool[r['day']].append((i,r))
out=[]
for day,s in stream('test'):
 ev,_=parse(s)
 for i,r in pool[day]:
  t=r['t'];ready=t+c['R'][2]+180
  runs={}
  for ts,k,key in sorted((ts,k,key)for k,key,ts in s if k.startswith('O')and t-3600<=ts<=t-60):runs[key]=(ts,k)
  choices=sorted((ts+c[k][2],key,k,ts)for key,(ts,k)in runs.items() if k in c and ts+c[k][2]>=ready)
  if not choices:continue
  eta,key,k,ts=choices[0]
  obs=ev.get(('Odwnxg',key))
  if not obs or obs>=r['u']+180 or eta-ready>60 or obs<t:continue
  row=dict(run=key,index=i,trip=r,slack=eta-ready,ready=r['u']+180,observed=obs,early=r['u']+180-obs,
    diff=r['y'][1]-r['y'][0],stop=k,range=[round(ts+c[k][j]-ready)for j in (0,4)])
  out.append(row)
print('found',len(out))
o=max(out,key=lambda r:r["early"])
print(o)
json.dump(o,open('example.json','w'),indent=1)
