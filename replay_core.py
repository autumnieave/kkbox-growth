import numpy as np
import pandas as pd
from policy import allocate


def synthetic():
    rng = np.random.default_rng(42)
    dates = pd.date_range('2025-01-24', periods=14).repeat(200)
    auto = rng.random(len(dates)) < np.where(dates.day == 6, .5, .85)
    risk = rng.beta(1, 9, len(auto)) + .35 * (~auto)
    return pd.DataFrame(dict(date=dates, uid=np.arange(len(auto)) % 600,
                             prob=risk.clip(max=1), cost=np.where(auto, 1., 1.5),
                             y=(rng.random(len(auto)) < risk).astype(int)))


def prepare(raw):
    x = raw[['uid','date','prob','cost']].copy()
    x['date'] = pd.to_datetime(x.date, format='%Y-%m-%d', errors='raise')
    if (x.isna().any().any() or not x.prob.between(0,1).all()
            or not x.cost.isin([1.,1.5]).all()):
        raise ValueError('Invalid score export')
    x['auto'] = (x.cost == 1.).astype(int)  # Only for the documented simulated cost encoding.
    if 'value' in raw:
        paid = pd.to_numeric(raw.value, errors='raise')
        if not (np.isfinite(paid) & paid.ge(0)).all():
            raise ValueError('Expected nonnegative payment proxy')
        x['paid_positive'] = paid.gt(0)
    x['as_of'] = x.date - pd.Timedelta(days=7)
    x['event_id'] = x.date.dt.strftime('%Y-%m-%d') + ':' + x.uid.astype(str)
    x = x.set_index('event_id')
    if not x.index.is_unique:
        raise ValueError('Duplicate expiry event')
    return x, pd.Series(raw.y.to_numpy(), index=x.index, name='y')


def decide(x):
    # Month boundaries and tie order follow the historical expiry-based allocator.
    rows = []
    for _, month in x.groupby(x.date.dt.to_period('M')):
        groups = {t:g.prob.sort_values(ascending=False, kind='stable')
                  for t,g in month.groupby('date')}
        days = [(t,g.to_numpy()) for t,g in groups.items()]
        for policy in ['fixed','bank','release']:
            for date, quota, k, balance, threshold in allocate(days, policy):
                rows.append(dict(date=date, policy=policy, quota=quota, k=k,
                                 balance=balance, threshold=threshold,
                                 selected=groups[date].index[:k]))
    return rows


def evaluate(x, labels, plans, through):
    mature = x[x.date + pd.Timedelta(days=30) <= through].copy()
    if mature.empty or not labels.index.is_unique or not mature.index.isin(labels.index).all():
        raise ValueError('Missing mature cohort or labels')
    mature['y'] = labels.loc[mature.index]
    if not mature.y.isin([0,1]).all():
        raise ValueError('Invalid mature labels')
    mature['y'] = mature.y.astype(int)
    groups = dict(iter(mature.groupby('date')))
    rows = []
    for plan in plans:
        if plan['date'] not in groups:
            continue
        day = groups[plan['date']]
        row = plan.copy()
        selected = row.pop('selected')
        rows.append(dict(row, n=len(day), events=day.y.sum(), hits=day.loc[selected,'y'].sum()))
    return pd.DataFrame(rows), mature


def evidence(mature, run):
    # Symmetric shift-share. For absent strata hold the observed rate constant.
    previous = None
    rows = []
    for date, day in mature.groupby('date'):
        group = day.groupby('auto').y.agg(['size','sum']).reindex([0,1],fill_value=0)
        weight = group['size'] / len(day)
        rate = group['sum'] / group['size']
        if previous is not None:
            base, w0, r0, mean0, n0 = previous
            a, b = r0.fillna(rate).fillna(0), rate.fillna(r0).fillna(0)
            mix = (weight-w0)*(a+b)/2
            within = (weight+w0)*(b-a)/2
            for i in (0,1):
                rows.append(dict(evidence_id=f'{run}:{date.date()}:{i}', base=base.date(),
                                 date=date.date(), auto=i, base_n=n0, n=len(day),
                                 base_rate=mean0, rate=day.y.mean(), base_share=w0[i], share=weight[i],
                                 base_group_rate=r0[i], group_rate=rate[i], mix=mix[i], within=within[i]))
        previous = date, weight, rate, day.y.mean(), len(day)
    return pd.DataFrame(rows)


def report(facts, candidate=None):
    if facts.empty:
        return '仅一个成熟到期日，暂无基期。', 'template'
    last = facts.tail(2)
    r = last.iloc[0]
    mix, within = last.mix.sum(), last.within.sum()
    primary = '结构' if abs(mix) > abs(within) else '组内'
    if np.isclose(abs(mix), abs(within)):
        primary = '并列'
    expected = dict(ids=last.evidence_id.tolist(), primary=primary,
                    delta_pp=round((r.rate-r.base_rate)*100, 6))
    mode = 'template' if candidate is None else 'fallback'
    if (isinstance(candidate,dict) and candidate == expected
            and type(candidate['delta_pp']) in (int,float)):
        mode = 'verified structured input'
    action = {'结构':'核对自动续费与非自动续费会员的占比变化',
              '组内':'分别核对两组会员的续费表现', '并列':'同时核对分组占比和续费表现'}[primary]
    return (f'{r.base}（{r.base_n} 次）→ {r.date}（{r.n} 次）：全量流失率 '
            f'{r.base_rate:.2%} → {r.rate:.2%}，变化 {expected["delta_pp"]:+.2f} 个百分点。'
            f'结构贡献 {100*mix:+.2f}，组内贡献 {100*within:+.2f}（百分点）。'
            f'建议{action}。证据：' + ' / '.join(expected['ids'])), mode


