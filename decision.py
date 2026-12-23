"""Validate aggregate-only policy exports and build an offline decision report."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'out'
POL=OUT/'policy'


def verify(r,c,reference):
    dates=pd.date_range('2017-01-08','2017-02-28')
    assert set(r.policy)=={'fixed','bank','release'}
    assert not r.duplicated(['policy','date']).any()
    assert not c.duplicated(['t','auto_flag']).any() and set(c.auto_flag)=={0,1}
    assert (c.events.between(0,c.n)&(c.n>0)).all()
    assert c.groupby('t')[['n','events']].sum().equals(reference[['n','events']])
    for name,g in r.groupby('policy'):
        g=g.set_index('date').sort_index()
        assert g.index.equals(dates)
        assert g[['n','events']].equals(reference[['n','events']])
        assert g.quota.equals(reference.k)
        assert (g.quota==np.maximum(1,g.n//10)).all()
        assert g.k.between(0,np.minimum(g.quota*2,g.n)).all()
        assert g.hits.between(0,np.minimum(g.events,g.k)).all()
        assert ((g.quota-g.k).groupby(g.index.month).cumsum()==g.balance).all()
        assert (g.balance>=0).all()
        assert g.threshold.isna().equals(pd.Series(g.index.isin(dates[[0,24]]),index=g.index))
        assert g.threshold.dropna().between(0,1).all()
        if name=='fixed':
            assert g[['k','hits']].equals(reference[['k','hits']])
    assert r.groupby('date').threshold.nunique().le(1).all()


def alerts(c):
    days=c.groupby('t')[['n','events']].sum().sort_index()
    assert days.index.equals(pd.date_range(days.index.min(),days.index.max()))
    rows=[]
    for t,d in days.iterrows():
        if (t-days.index.min()).days<7:continue
        a=c[(c.t<t)&(c.t>=t-pd.Timedelta(days=7))].groupby('auto_flag')[['n','events']].sum()
        b=c[c.t==t].set_index('auto_flag')
        n=a.n.sum();p=a.events.sum()/n;q=d.events/d.n
        pooled=(a.events.sum()+d.events)/(n+d.n)
        sd=np.sqrt(pooled*(1-pooled)*(1/n+1/d.n))
        z=(q-p)/sd if sd else 0.
        row=dict(date=t,mature=t+pd.Timedelta(days=30),n=d.n,events=d.events,previous_n=n,previous_events=a.events.sum(),rate=q,previous=p,delta_pp=100*(q-p),z=z,alert=bool(abs(q-p)>=.02 and abs(z)>=3))
        if set(a.index)==set(b.index)=={0,1}:
            u,v=a.events/a.n,b.events/b.n
            x,y=a.n/n,b.n/d.n
            row['mix_pp']=50*((y-x)*(u+v)).sum()
            row['within_pp']=50*((x+y)*(v-u)).sum()
            assert np.isclose(row['mix_pp']+row['within_pp'],row['delta_pp'])
        rows.append(row)
    return pd.DataFrame(rows).reindex(columns=['date','mature','n','events','previous_n','previous_events','rate','previous','delta_pp','z','alert','mix_pp','within_pp'])


def records(df):
    return json.loads(df.to_json(orient='records',date_format='iso',force_ascii=False))


def run():
    r=pd.read_csv(POL/'replay.csv',parse_dates=['date']).sort_values(['policy','date'])
    c=pd.read_csv(POL/'cohorts.csv',parse_dates=['t'])
    reference=pd.read_csv(OUT/'validation/daily.csv',parse_dates=['date']).query("variant=='stats' and model=='cat'").set_index('date').sort_index()
    verify(r,c,reference)
    a=alerts(c)
    s=r.groupby([r.date.dt.month.rename('month'),'policy'])[['n','events','quota','k','hits']].sum()
    s['recall']=s.hits/s.events;s['precision']=s.hits/s.k;s['usage']=s.k/s.quota
    s['delta_hits']=s.hits-s.index.get_level_values('month').map(s.xs('fixed',level='policy').hits)
    passed=bool((s.xs('bank',level='policy').delta_hits>0).all())
    s.to_csv(POL/'summary.csv');a.to_csv(POL/'alerts.csv',index=False)
    profile=pd.read_csv(OUT/'validation/profile.csv')
    budget=pd.read_csv(OUT/'validation/budget.csv').query("variant=='stats'")
    facts=dict(summary=records(s.reset_index()),alerts=records(a),daily=records(r),profile=records(profile),models=records(budget),passed=passed)
    payload=json.dumps(facts,ensure_ascii=False,allow_nan=False).replace('<',r'\u003c')
    (POL/'facts.json').write_text(payload,encoding='utf8')
    page=(ROOT/'decision.html').read_text(encoding='utf-8-sig').replace('__FACTS__',payload)
    (POL/'index.html').write_text(page,encoding='utf8')
    print(s.round(5).to_string())
    print('Alerts:',a.alert.sum(),'of',len(a))
    print(a.loc[a.delta_pp.abs().nlargest(3).index].to_string(index=False,float_format='{:.4f}'.format))

if __name__=='__main__':run()
