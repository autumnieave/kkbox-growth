from pathlib import Path
import sys
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from policy import allocate
from decision import alerts


def replay(scores,policy='bank'):
    return list(allocate(zip(pd.date_range('2017-01-28',periods=4),[np.full(100,p) for p in scores]),policy))

low=replay([.8,.1,.1,.1]);high=replay([.8,.1,.1,.95])
assert low[:3]==high[:3] and [r[2] for r in high]==[10,0,0,20]
assert low[-1][3]==30 and high[-1][3]==10
assert [r[2] for r in replay([.8,.1,.1,.1],'release')]==[10,5,8,17]
assert [r[2] for r in replay([.8,.1,.1,.1],'fixed')]==[10]*4
rng=np.random.default_rng(42)
for p in ['bank','release','fixed']:
    days=[(t,rng.random(int(rng.integers(1,250)))) for t in pd.date_range('2017-02-01',periods=28)]
    total=spent=0
    for i,(t,q,k,bal,threshold) in enumerate(allocate(days,p)):
        total+=q;spent+=k
        assert spent<=total and bal==total-spent and 0<=k<=min(2*q,len(days[i][1]))
        if i:
            values=sorted(v for _,a in days[max(0,i-7):i] for v in a)
            j=(len(values)-1)*.9
            assert np.isclose(threshold,np.interp(j,range(len(values)),values))
rows=[]
for i,t in enumerate(pd.date_range('2017-01-01',periods=9)):
    for auto in [0,1]:
        n=100 if i!=7 or auto else 900
        rows.append([t,auto,n,n//(10 if auto else 2)])
c=pd.DataFrame(rows,columns=['t','auto_flag','n','events'])
a=alerts(c)
assert len(a)==2 and a.alert.iloc[0] and np.isclose(a.mix_pp.iloc[0],16) and a.within_pp.iloc[0]==0
assert a.mature.iloc[0]==pd.Timestamp('2017-02-07')
c.loc[c.t==c.t.max(),'events']=0
assert alerts(c).iloc[0].equals(a.iloc[0])
assert pd.isna(alerts(c.drop(index=15)).mix_pp.iloc[0])
print('PASS: chronological allocation, quota caps, rolling quantile, maturity, mix shift and missing groups')
