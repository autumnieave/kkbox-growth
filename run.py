"""Offline T-7 replay. Keep event records in memory; export aggregates only."""
import argparse
import json
import hashlib
from pathlib import Path
import pandas as pd
from replay_core import synthetic, prepare, decide, evaluate, evidence, report
from replay_views import render
from weekly import audit
from signals import validated, summarize
from investigation import execute, preflight, EligibilityError


def build(raw, source, through, out, cache=None, signals=None, inspect=None, advice_file=None):
    x, labels = prepare(raw)
    plans = decide(x)
    replay, mature = evaluate(x, labels, plans, through)
    digest = hashlib.sha256(pd.util.hash_pandas_object(mature).values.tobytes()).hexdigest()[:12]
    run = f'{source}-T7-v1-{digest}'
    facts = evidence(mature, run)
    text, mode = report(facts)
    weekly = audit(mature, run, cache)
    if inspect and (signals is None or weekly.empty):
        raise ValueError('Inspection requires signals and mature evidence')
    if signals is not None and not weekly.empty:
        data = validated(mature, signals)
        weekly = summarize(weekly, mature, data)
        if inspect:
            date, group, path = inspect
            plans_to_check = json.loads(Path(path).read_text(encoding='utf-8-sig'))
            try:
                readiness = preflight(weekly, data, date, int(group), plans_to_check)
            except (EligibilityError, ValueError) as exc:
                reason = exc.code if isinstance(exc, EligibilityError) else 'invalid_plan_file'
                print(json.dumps(dict(eligibility=dict(status='blocked',
                    reason_code=reason, message=str(exc))),ensure_ascii=False))
                raise SystemExit(2) from exc
            result = execute(weekly, data, date, int(group), plans_to_check)
            print(json.dumps(dict(eligibility=readiness,results=result),ensure_ascii=False))
    out.mkdir(exist_ok=True, parents=True)
    replay.assign(run_id=run, as_of=replay.date-pd.Timedelta(days=7)).to_csv(out/'replay.csv',index=False)
    facts.to_csv(out/'evidence.csv',index=False)
    weekly.to_csv(out/'weekly.csv',index=False)
    suggestions = {}
    if advice_file:
        suggestions = json.loads(advice_file.read_text(encoding='utf8'))
        if not isinstance(suggestions, dict):
            raise ValueError('Expected advice keyed by evidence digest')
    render(replay, mature, run, through, out, facts, text, mode, weekly, suggestions)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--demo',action='store_true')
    inputs.add_argument('--scores',type=Path)
    parser.add_argument('--through',type=pd.Timestamp)
    parser.add_argument('--cache',type=Path, help='Directory containing input.json and runs.json')
    parser.add_argument('--out',type=Path)
    parser.add_argument('--signals',type=Path)
    parser.add_argument('--advice',type=Path,help='Offline clause choices for --signals')
    parser.add_argument('--inspect',nargs=3,metavar=('DATE','AUTO','PLAN_JSON'))
    args = parser.parse_args()
    if args.advice and not args.signals:
        parser.error('--advice requires --signals')
    if args.demo and (args.cache or args.signals):
        parser.error('Historical drafts cannot be used in synthetic mode')
    if args.scores and args.through is None:
        parser.error('Provide the label observation cutoff with --through YYYY-MM-DD')
    raw = synthetic() if args.demo else pd.read_csv(args.scores,dtype={'uid':str})
    source = 'synthetic' if args.demo else 'imported'
    build(raw,source,args.through or pd.Timestamp('2025-03-08'),args.out or Path('out')/source,args.cache,args.signals,args.inspect,args.advice)
