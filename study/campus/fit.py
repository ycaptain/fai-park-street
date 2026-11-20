from routes import *
from sklearn.ensemble import HistGradientBoostingRegressor as HGB, HistGradientBoostingClassifier as HGC
from sklearn.tree import DecisionTreeRegressor
from sklearn.isotonic import IsotonicRegression
from pathlib import Path
import sys
def saving(b,v,days):
 delta=b-v
 d,idx=np.unique(days,return_inverse=True)
 w=np.bincount(idx);s=np.bincount(idx,weights=delta)
 samples=np.random.default_rng(311).integers(len(d),size=(5000,len(d)))
 ci=np.percentile(s[samples].sum(1)/w[samples].sum(1),[2.5,97.5]).tolist()
 return dict(seconds=float(delta.mean()),ci=ci,faster=int(sum(delta>0)),slower=int(sum(delta<0)),
   large=int(sum(delta>=300)),loss=int(sum(delta<=-300)),
   positive=int(delta[delta>0].sum()),negative=int(-delta[delta<0].sum()),
   new=int(sum((v>1800)&(b<=1800))),saved=int(sum((v<=1800)&(b>1800))))
params=dict(max_leaf_nodes=12,learning_rate=.08,max_iter=120,min_samples_leaf=38,early_stopping=False,random_state=5100)
def fit(name):
 rows=list(stream('rides_dev'))
 if name=='test': rows+=list(stream('rides_test'))
 x={k:np.array([r[k]for r in rows]) for k in ('full','base','eta','y','day')}
 day=x['day'];y=x['y']
 train=day<'2025-10';val=(day>='2025-10')&(day<'2026');test=day>='2026' if name=='test'else val
 times=y[test];days=day[test];idx=np.arange(len(days))
 estimators={'old':('base',HGB(**params)),'tree':('full',DecisionTreeRegressor(max_depth=3,min_samples_leaf=50,random_state=5)),
  'eta_fit':('eta',HGB(**params)),'tracker':('full',HGB(**params))}
 advantage=y[:,0]-y[:,1] # positive if Orange is faster
 diff={'eta':x['eta'][test,0]-x['eta'][test,1]}
 for k,(key,reg)in estimators.items():
  reg.fit(x[key][train],advantage[train])
  diff[k]=reg.predict(x[key][test])
 # Offset tuned on October to recommend Green at the tracker's development frequency.
 f=np.mean(estimators['tracker'][1].predict(x['full'][val])<=0)
 cutoff=float(np.quantile(x['eta'][val,0]-x['eta'][val,1],f))
 diff['rate_rule']=diff['eta']-cutoff
 def score(shift):
  # shifting final orange walk by given seconds is an additive cost; no refit
  Y=times+[0,shift]
  simple=int(np.argmin(y[train].mean(0)+[0,shift]))
  picks={k:(d>shift).astype(int)for k,d in diff.items()}
  picks.update(G=idx*0,O=idx*0+1,fixed=idx*0+simple,oracle=Y.argmin(1))
  cost={k:Y[idx,a]for k,a in picks.items()}
  z=cost['tracker']
  summary=dict(fixed='GO'[simple],
    results={k:dict(seconds=float(v.mean()),late=int(sum(v>1800)),orange=int(picks[k].sum()))for k,v in cost.items()},
    compare={k:saving(cost[k],z,days)for k in ['fixed','eta','tree','old','eta_fit','rate_rule']})
  return summary,picks
 a,picks=score(0)
 report=dict(cutoff=cutoff,n=len(times),days=len(set(days)),train=int(sum(train)),val=int(sum(val)),default=a,short=score(-180)[0],long=score(180)[0])
 if name=='test':
  odds=[]
  for j in (0,1):
   target=y[:,j]>1800
   h=HGC(**params).fit(x['full'][train],target[train])
   q=h.predict_proba(x['full'])[:,1]
   cal=IsotonicRegression(out_of_bounds='clip').fit(q[val],target[val])
   odds.append(cal.predict(q[test]))
  probs=np.array(odds).T
  v=picks['tracker'];prob=probs[idx,v];late=times[idx,v]>1800
  def calibrate(mask):
   return dict(n=int(sum(mask)),pred=float(prob[mask].mean()),observed=int(sum(late[mask])))if mask.any() else dict(n=0)
  report['risk']=[calibrate(np.ones(len(v),bool)),calibrate(prob<=.05),calibrate((prob>.05)&(prob<=.2)),calibrate(prob>.2)]
  with gzip.open('scored.gz','wt')as f:
   for i,j in enumerate(np.where(test)[0]):
    out={k:r for k,r in rows[j].items()if k not in ('base','full')}
    f.write(json.dumps(dict(**out,odds=probs[i].tolist(),diff=diff['tracker'][i],
            picks={k:int(v[i]) for k,v in picks.items()}))+'\n')
 Path(name+'-results.json').write_text(json.dumps(report,indent=1))
 print(report['n'],report['days'],a['results'])
 print([(k,round(v['seconds'],1),[round(z,1)for z in v['ci']])for k,v in a['compare'].items()])
if __name__=='__main__':fit(sys.argv[1])
