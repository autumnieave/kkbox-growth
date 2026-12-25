"""Bounded descriptive queries over reconciled T-7 marginal counts."""
import pandas as pd
from signals import TARGETS

METRICS = {'n':'到期次数','events':'流失次数','rate':'流失率','share':'续费状态组内到期占比'}
MEANINGS = {
    'silent':'截至 T-7 的连续沉默天数，30 为窗口上限',
    'listening':'截至 T-7 最近七天与此前七天听歌时长比较；沉默至少14天优先归 inactive，其他为 down 下降、up 上升、flat 持平',
    'plan':'套餐天数：nonpositive ≤0，short 1–27，monthly 28–31，long ≥32',
    'cancelled':'取消标记：0 否，1 是'}


def catalog():
    return dict(metrics=METRICS.copy(), dimensions={d:dict(meaning=MEANINGS[d],
        buckets=sorted(allowed), default=sorted(target), label=label)
        for d,(label,target,allowed) in TARGETS.items()})


def validate(plans):
    if type(plans) is not list or not 1 <= len(plans) <= 4:
        raise ValueError('Expected 1–4 checks')
    seen = set()
    for p in plans:
        if type(p) is not dict or set(p) != {'dimension','buckets','metric'}:
            raise ValueError('Unexpected investigation fields')
        d,b,m = p['dimension'],p['buckets'],p['metric']
        if (type(d) is not str or d not in TARGETS or type(m) is not str or m not in METRICS
                or type(b) is not list or not b or not all(type(x) is str for x in b)
                or len(set(b)) != len(b) or not set(b) <= TARGETS[d][2]):
            raise ValueError('Unsupported bucket or metric')
        seen.add((d,tuple(sorted(b)),m))
    if len(seen) != len(plans):
        raise ValueError('Duplicate check')


class EligibilityError(ValueError):
    """A deterministic preflight rejection with a stable reason code."""
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _preflight(weekly, data, date, group, plans):
    """Resolve and reconcile every requested check before any result is emitted."""
    try:
        validate(plans)
    except ValueError as exc:
        raise EligibilityError('invalid_plan', str(exc)) from exc
    if type(group) is not int or group not in (0,1):
        raise EligibilityError('invalid_group', 'Expected renewal group 0 or 1')
    if weekly is None or weekly.empty:
        raise EligibilityError('missing_mature_cohort', 'Missing mature cohort')
    try:
        day = pd.Timestamp(date)
        if pd.isna(day):
            raise ValueError('NaT')
    except (TypeError, ValueError) as exc:
        raise EligibilityError('invalid_date', 'Expected a valid evidence date') from exc
    date_text = day.strftime('%Y-%m-%d')
    rows = weekly[weekly.date.map(lambda value: pd.Timestamp(value).date() == day.date())]
    if len(rows) != 1:
        raise EligibilityError('evidence_day_unavailable', 'Expected one mature evidence day')
    row = rows.iloc[0]
    start = day - pd.Timedelta(days=7)
    if (pd.Timestamp(row.start) != start or pd.Timestamp(row.end) != day-pd.Timedelta(days=1)
            or not row.evidence_id.endswith(':7d:'+date_text)):
        raise EligibilityError('evidence_window_mismatch', 'Evidence window mismatch')
    window = data[data.date.between(start,day) & data.auto.eq(group)]
    ready = []
    for p in plans:
        part = window[window.dimension.eq(p['dimension'])]
        totals = {}
        for period,frame,suffix in [('base',part[part.date.lt(day)],'_base'),
                                    ('day',part[part.date.eq(day)],'')]:
            key = f'auto{group}{suffix}_'
            total = int(frame.n.sum())
            if total != row[key+'n'] or frame.events.sum() != row[key+'events']:
                raise EligibilityError(
                    'cohort_totals_mismatch',
                    f"{p['dimension']} {period} totals do not match mature cohort")
            selected = frame[frame.bucket.isin(p['buckets'])]
            n,e = int(selected.n.sum()),int(selected.events.sum())
            totals[period] = (total,n,e)
        ready.append((p, totals))
    return row, ready


def preflight(weekly, data, date, group, plans):
    """Return an auditable readiness result; never execute an ineligible plan."""
    row, ready = _preflight(weekly, data, date, group, plans)
    checks = []
    for plan, totals in ready:
        base_total, base_n, base_events = totals['base']
        day_total, day_n, day_events = totals['day']
        checks.append(dict(
            dimension=plan['dimension'], buckets=plan['buckets'], metric=plan['metric'],
            base_cohort_n=base_total, day_cohort_n=day_total,
            base_selected_n=base_n, day_selected_n=day_n,
            zero_denominator=plan['metric'] in ('rate','share') and (base_n == 0 or day_n == 0)))
    return dict(status='eligible', evidence_id=row.evidence_id, date=str(pd.Timestamp(date).date()),
                group=group, checks=checks)


def execute(weekly, data, date, group, plans):
    """Host supplies weekly audit and validated counts from the same replay."""
    row, ready = _preflight(weekly, data, date, group, plans)
    results = []
    for p, totals in ready:
        item = dict(p, evidence_id=row.evidence_id, auto=group, date=date,
                    start=str(row.start), end=str(row.end))
        for period, suffix in [('base','_base'),('day','')]:
            cohort_n,n,e = totals[period]
            a,b = {'n':(n,1),'events':(e,1),'rate':(e,n),'share':(n,cohort_n)}[p['metric']]
            item[period] = dict(numerator=a,denominator=b,value=a/b if b else None)
        results.append(item)
    return results
