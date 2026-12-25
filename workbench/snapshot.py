"""Reconcile the fixed historical study. Only explicit aggregate fields cross the boundary."""
import argparse
import json
from pathlib import Path
import sys

import pandas as pd
from sklearn.metrics import average_precision_score

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import investigation
import replay_core
import signals
import weekly


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def counts(frame):
    return [len(frame), int(frame.y.sum())]


def groups(frame):
    return [counts(frame[frame.auto == g]) for g in (0, 1)]


def period(frame):
    picked = frame[frame.picked]
    return dict(start=str(frame.date.min().date()), end=str(frame.date.max().date()),
                population=groups(frame), selected=groups(picked),
                ap=float(average_precision_score(frame.y, frame.prob)),
                segment_ap=[float(average_precision_score(part.y, part.prob))
                            for _, part in frame.groupby('auto', sort=True)])


def export(scores, buckets, budgets):
    x, labels = replay_core.prepare(pd.read_csv(scores, dtype={'uid': str}))
    plans = replay_core.decide(x)
    replay, mature = replay_core.evaluate(x, labels, plans, pd.Timestamp('2017-03-30'))
    require(counts(mature) == [98776, 5545] and len(replay) == 156 and len(mature) == len(x),
            'Not the 52-day mature historical cohort')
    fixed = [event for p in plans if p['policy'] == 'fixed' for event in p['selected']]
    mature['picked'] = mature.index.isin(fixed)
    daily = [[str(t.date()), *counts(day), *counts(day[day.picked])]
             for t, day in mature.groupby('date')]
    require([r[0] for r in daily] == list(pd.date_range('2017-01-08', '2017-02-28').strftime('%Y-%m-%d')),
            'Calendar mismatch')
    weeks = [period(mature[mature.date.between('2017-02-'+a, '2017-02-'+b)])
             for a, b in [('15', '21'), ('22', '28')]]
    matched = [period(mature[mature.date.between('2017-02-'+a, '2017-02-'+b)])
               for a, b in [('15', '20'), ('22', '27')]]
    policies = replay.groupby('policy')[['k', 'hits']].sum().loc[['fixed', 'bank', 'release']]
    require(policies.values.tolist() == [[9858, 4134], [8606, 4131], [9858, 4180]], 'Policy mismatch')
    freq = pd.read_csv(budgets).sort_values(['pct', 'gap'])
    require(freq.events.eq(5545).all() and freq[['pct', 'gap']].values.tolist() ==
            [[p, g] for p in (5, 10, 15) for g in (0, 7, 30)], 'Frequency study mismatch')
    audit = weekly.audit(mature, 'history-T7')
    data = signals.validated(mature, buckets)
    cases = []
    for day in audit.itertuples():
        rows = []
        for g in (0, 1):
            checks = [dict(dimension=d, buckets=sorted(target), metric='rate')
                      for d, (_, target, _) in signals.TARGETS.items()]
            results = investigation.execute(audit, data, day.date, g, checks)
            def pair(item, key):
                return [item[key]['denominator'], item[key]['numerator']]
            rows.append({item['dimension']: [pair(item, 'base'), pair(item, 'day')] for item in results})
        cases.append(dict(date=day.date, base=groups(mature[mature.date.between(day.start, day.end)]),
                          current=groups(mature[mature.date.eq(pd.Timestamp(day.date))]), probes=rows))
    return dict(version=1, through='2017-03-30', daily=daily, weeks=weeks, matched=matched, cases=cases,
                policies=policies.values.tolist(), frequency=freq[['pct','gap','k','repeat','hits']].values.tolist())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for key in ('scores', 'signals', 'budgets', 'out'):
        parser.add_argument('--'+key, required=True, type=Path)
    args = parser.parse_args()
    data = export(args.scores, args.signals, args.budgets)
    args.out.write_text(json.dumps(data, allow_nan=False, separators=(',', ':')), encoding='utf8')
    print(len(data['cases']), 'windows reconciled; aggregate fields only')
