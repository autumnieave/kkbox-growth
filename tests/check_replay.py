from pathlib import Path
import sys
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run

raw = run.synthetic()
x, y = run.prepare(raw)
plans = run.decide(x)
changed, _ = run.prepare(raw.assign(y=1-raw.y))
for p, q in zip(plans, run.decide(changed), strict=True):
    assert p['selected'].equals(q['selected'])
    assert p['selected'].is_unique and len(p['selected']) == p['k']
    assert x.loc[p['selected'],'date'].eq(p['date']).all()
cut = raw.date.max() + pd.Timedelta(days=29)
y.loc[x.date == raw.date.max()] = np.nan
r, m = run.evaluate(x, y.sample(frac=1,random_state=1), plans, cut)
assert len(m) == 2600 and m.uid.nunique() == 600
for _, group in r.groupby('policy'):
    assert group.n.sum() == len(m) and group.events.sum() == m.y.sum()
    for _, month in group.groupby(group.date.dt.month):
        assert ((month.quota-month.k).cumsum() == month.balance).all()
        assert (month.balance >= 0).all()
f = run.evidence(m,'test')
np.testing.assert_allclose(f.groupby('date')[['mix','within']].sum().sum(axis=1),
                           m.groupby('date').y.mean().diff().dropna(),atol=1e-12)
for bad in [{}, {'ids':['invented']}, {'ids':f.evidence_id.tail(2).tolist(),'primary':'结构','delta_pp':999}]:
    text, mode = run.report(f,bad)
    assert mode == 'fallback' and text == run.report(f)[0]
print('PASS event isolation, maturity, quotas, attribution, fallback')
import json
from tempfile import TemporaryDirectory
from weekly import audit, panel
weekly = audit(m,'demo')
assert len(weekly)==6 and weekly.status.eq('template').all()
with TemporaryDirectory() as tmp:
    folder = Path(tmp)
    inputs, logs = {}, []
    for i,row in weekly.iterrows():
        inputs[row.date] = {f'auto{g}':[int(row[f'auto{g}_{k}']) for k in ('base_n','base_events','n','events')] for g in [0,1]}
        draft = {key:row[key] for key in ['delta','mix','within','driver']}
        if i==1: inputs[row.date]['auto0'][0] += 1
        if i==2: draft['delta'] += 10
        if i==3: continue
        if i==4: draft['extra'] = '<script>unsafe</script>'
        logs.append(dict(date=row.date,mode='direct',text=json.dumps(draft)))
    (folder/'input.json').write_text(json.dumps(inputs))
    (folder/'runs.json').write_text(json.dumps(logs))
    checked = audit(m,'demo',folder)
    assert checked.status.tolist()==['verified','unmatched','fallback','missing','fallback','verified']
    assert 'unsafe' not in panel(checked)
    assert checked.delta.equals(weekly.delta)
print('PASS weekly cache alignment, rejection and safe rendering')
from weekly import investigate, drilldown
cases = investigate(pd.DataFrame({'date':['a','b','c','d'],'mix':[1.,-3.,2.,0.], 'within':[-2.,2.,1.,1.], 'delta':[-1.,-1.,3.,1.]}))
assert cases.date.tolist()==['b','a'] and cases.reversal.tolist()==[True,False]
assert '0 天结构' in drilldown(weekly.assign(mix=0))
print('PASS offset ranking and reversal classification')
from weekly import probe_text
assert '缺少金额' in probe_text(next(weekly.itertuples()), 'auto0')
empty_paid = audit(m.assign(paid_positive=False),'zero')
assert '空分母' in probe_text(next(empty_paid.itertuples()), 'auto0')
all_paid = audit(m.assign(paid_positive=True),'all')
assert all_paid.auto1_base_paid_events.equals(all_paid.auto1_base_events)
assert all_paid.auto0_day_paid_n.equals(all_paid.auto0_n)
print('PASS optional payment probes')
from signals import attach, panel as signal_panel
with TemporaryDirectory() as tmp:
    path = Path(tmp)/'signals.csv'
    counts = m.groupby(['date','auto']).y.agg(n='size',events='sum').reset_index().rename(columns={'date':'t','auto':'auto_flag'})
    test = pd.concat([counts.assign(dimension=d,bucket=b) for d,b in [('silent','30'),('listening','inactive'),('cancelled','0'),('plan','monthly')]],ignore_index=True)
    test.to_csv(path,index=False)
    result = attach(weekly,m,path)
    assert result.auto0_silent_base_n.equals(weekly.auto0_base_n)
    assert result.auto1_plan_day_events.equals(weekly.auto1_events)
    assert '无样本' in signal_panel(next(result.itertuples()),'auto0')
    test.loc[0,'n']+=1
    test.to_csv(path,index=False)
    try: attach(weekly,m,path)
    except ValueError as exc: assert 'cohort mismatch' in str(exc)
    else: raise AssertionError('mismatched count accepted')
print('PASS signal cohort audit and empty subgroups')
from signals import query
from types import SimpleNamespace
sample = SimpleNamespace(evidence_id='case',auto0_base_n=200,auto0_base_events=20,
                         auto0_n=200,auto0_events=25,auto1_base_n=100,auto1_base_events=5,
                         auto1_n=100,auto1_events=5,auto0_plan_base_n=100,
                         auto0_plan_base_events=10,auto0_plan_day_n=100,auto0_plan_day_events=15)
edge = query(sample,'case',['plan'],1)[0]
assert edge['lead'] and edge['gap_pp']==5 and edge['day']['other_events']==10
sample.auto0_plan_day_n = 29
assert query(sample,'case',['plan'],1)[0]['gap_pp'] is None
for args in [('wrong',['plan'],1),('case',['unknown'],1),('case',['plan','plan'],2),
             ('case',['plan','silent'],1)]:
    try: query(sample,*args)
    except ValueError: pass
    else: raise AssertionError('invalid investigation accepted')
print('PASS evidence binding, plan budget and subgroup thresholds')
from signals import explain
before = dict(n=50, events=10, other_n=50, other_events=30)
after = dict(n=150, events=45, other_n=50, other_events=15)
opposite = explain(before,after)
assert opposite == dict(net=-10,target=6.25,rest=-11.25,mix=-5,verdict='反向抵消')
assert explain(before,before)['verdict']=='无法判断'
assert edge['explanation']['verdict']=='方向一致'
print('PASS opposing contributions, zero change and aligned effects')
from signals import next_check
assert '28–31 天套餐' in next_check(edge)
assert next_check(query(sample,'case',['plan'],1)[0])==''
def plan_check(before,after):
    return next_check(dict(dimension='plan',base=before,day=after,explanation=explain(before,after)))
assert '其他套餐' in plan_check(before,after)
mix_text = plan_check(before,dict(n=150,events=30,other_n=50,other_events=30))
assert '占比' in mix_text and '150/200' in mix_text
assert '并列' in plan_check(before,dict(n=50,events=15,other_n=50,other_events=35))
print('PASS next checks: target, rest, mix, tied and insufficient evidence')

from investigation import validate, preflight, EligibilityError
valid = dict(dimension='plan', buckets=['monthly'], metric='rate')
validate([valid])
for invalid in [[dict(valid, **change)] for change in (
        {'date':'2017-03-01'}, {'auto':1}, {'buckets':['25-27']},
        {'buckets':['monthly','down']}, {'metric':'cause'}, {'buckets':[]},
        {'buckets':['monthly','monthly']})] + [[valid]*5,[valid,valid]]:
    try:
        validate(invalid)
    except ValueError:
        continue
    raise AssertionError(invalid)
print('PASS bounded investigation plans')

from signals import validated
with TemporaryDirectory() as tmp:
    path = Path(tmp)/'eligibility.csv'
    counts = m.groupby(['date','auto']).y.agg(n='size',events='sum').reset_index().rename(
        columns={'date':'t','auto':'auto_flag'})
    test = pd.concat([
        counts.assign(dimension=d,bucket=b)
        for d,b in [('silent','30'),('listening','inactive'),
                    ('cancelled','0'),('plan','monthly')]
    ],ignore_index=True)
    test.to_csv(path,index=False)
    signal_data = validated(m,path)
    audited = audit(m,'eligibility')
    first_date = str(audited.iloc[0].date)
    selected = dict(dimension='plan',buckets=['monthly'],metric='rate')
    ready = preflight(audited,signal_data,first_date,0,[selected])
    assert ready['status']=='eligible' and ready['checks'][0]['day_selected_n'] > 0
    sparse = dict(dimension='silent',buckets=['7-13'],metric='rate')
    ready_sparse = preflight(audited,signal_data,first_date,0,[sparse])
    assert ready_sparse['status']=='eligible' and ready_sparse['checks'][0]['zero_denominator']
    cases = [
        (audited,signal_data,'not-a-date',0,[selected],'invalid_date'),
        (audited,signal_data,first_date,2,[selected],'invalid_group'),
        (audited.iloc[0:0],signal_data,first_date,0,[selected],'missing_mature_cohort'),
        (audited.assign(start='2000-01-01'),signal_data,first_date,0,[selected],
         'evidence_window_mismatch'),
        (audited,signal_data,first_date,0,[dict(selected,metric='cause')],'invalid_plan'),
    ]
    for args in cases:
        try:
            preflight(*args[:-1])
        except EligibilityError as exc:
            assert exc.code==args[-1], (exc.code,args[-1])
        else:
            raise AssertionError('ineligible plan accepted: '+args[-1])
    broken = signal_data.copy()
    broken_rows = (broken.date.eq(pd.Timestamp(first_date))
                   & broken.auto.eq(0) & broken.dimension.eq('plan'))
    broken.loc[broken.index[broken_rows][0],'n'] += 1
    try:
        preflight(audited,broken,first_date,0,[selected])
    except EligibilityError as exc:
        assert exc.code=='cohort_totals_mismatch'
    else:
        raise AssertionError('unreconciled cohort accepted')
print('PASS deterministic investigation preflight and reason codes')

from advice import request, advice
case = dict(evidence_id='example', group='auto0', dimension='plan',
            explanation=opposite, base=before, day=after)
key, _, code = request(case)
assert code == 'BR'
assert 'Qwen' in advice(case,{key:code})['source']
for bad in ('AR','BT','BR<script>',None):
    result = advice(case,{key:bad})
    assert '未通过' in result['source'] and result['text']==advice(case,{})['text']
for change in [dict(group='auto1'),dict(evidence_id='another'),dict(dimension='silent'),
               dict(base=dict(before,n=51))]:
    assert advice(dict(case,**change),{key:code})['source']=='统计规则'
assert advice(dict(case,explanation=None),{key:code}) is None
print('PASS advice binding, invalid choices, missing and stopped cases')
