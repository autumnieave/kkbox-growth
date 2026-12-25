"""Build a standalone desk from reconciled aggregate counts (standard library only)."""
from datetime import date, timedelta
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = HERE.parent / 'demo' / 'workbench.html'
# Narratives and cached suggestions are specific to this reviewed aggregate snapshot.
HISTORICAL = 'a476f2b35840551d9c5b6d05dca6e3dc4e0808c04199d7bfa357d0669fd25ea1'


def require(ok):
    if not ok:
        raise ValueError('Invalid historical evidence; check window, counts and denominators')


def total(rows):
    require(all(type(n) is int and type(e) is int and 0 <= e <= n for n, e in rows))
    return [sum(x) for x in zip(*rows)]


def split(left, right):
    n, e = total(left)
    m, f = total(right)
    mix, within = 0, []
    for (a, b), (c, d) in zip(left, right, strict=True):
        require(a > 0 and c > 0)
        mix += 50 * (c/m-a/n) * (d/c+b/a)
        within.append(50 * (c/m+a/n) * (d/c-b/a))
    require(abs(mix+sum(within)-100*(f/m-e/n)) < 1e-9)
    return [mix, *within]


def compute(data):
    days = data['daily']
    require(data['version'] == 1 and data['through'] == '2017-03-30')
    require(len(days) == 52 and len(data['cases']) == 45)
    for i, (day, n, e, k, h) in enumerate(days):
        require(day == str(date(2017, 1, 8)+timedelta(days=i)) and 0 < h <= min(k, e)
                and k == n//10 and e-h <= n-k)
    require([sum(x) for x in zip(*(d[1:] for d in days))] == [98776,5545,9858,4134])
    require(data['policies'] == [[9858,4134],[8606,4131],[9858,4180]])
    require(data['frequency'][3] == [10,0,9858,1349,4134])
    for name, span in [('weeks',7), ('matched',6)]:
        for w, start in zip(data[name], (38,45), strict=True):
            part = days[start:start+span]
            require(w['start'] == part[0][0] and w['end'] == part[-1][0])
            n, e = total(w['population'])
            k, h = total(w['selected'])
            require([n,e,k,h] == [sum(x) for x in zip(*(r[1:] for r in part))])
            require(all(0 <= x <= 1 for x in [w['ap'], *w['segment_ap']]))
            w.update(n=n, e=e, k=k, h=h, rate=e/n, precision=h/k, recall=h/e, lift=h*n/(k*e))
        a, b = data[name]
        base = 50*(b['rate']-a['rate'])*(b['lift']+a['lift'])
        lift = 50*(b['lift']-a['lift'])*(b['rate']+a['rate'])
        require(abs(base+lift-100*(b['precision']-a['precision'])) < 1e-9)
        data[name+'Effects'] = dict(product=[base, lift], group=split(a['selected'], b['selected']))
    for i, case in enumerate(data['cases'], 7):
        require(case['date'] == days[i][0] and total(case['current']) == days[i][1:3]
                and total(case['base']) == total([d[1:3] for d in days[i-7:i]]))
        case['start'], case['end'] = days[i-7][0], days[i-1][0]
        case['effects'] = split(case['base'], case['current'])
        for g, checks in enumerate(case['probes']):
            require(set(checks) == {'silent','listening','plan','cancelled'})
            for pair in checks.values():
                total(pair)
                for key, (n,e) in zip(('base','current'), pair, strict=True):
                    N,E = case[key][g]
                    require(e <= E and n-e <= N-E)
    return data


def build():
    raw = (HERE/'aggregate.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != HISTORICAL:
        raise ValueError('Unreviewed snapshot: do not reuse historical text or cached plans')
    payload = compute(json.loads(raw))
    payload['run'] = 'T7-'+hashlib.sha256(raw).hexdigest()[:10]
    payload['examples'] = json.loads((HERE/'examples.json').read_text('utf8'))
    html = (HERE/'page.html').read_text('utf8')
    for key, value in [('CSS', (HERE/'style.css').read_text('utf8')),
                       ('DATA', json.dumps(payload, allow_nan=False, separators=(',', ':')).replace('<', r'\u003c')),
                       ('APP', '\n'.join((HERE/name).read_text('utf8') for name in
                                        ['app.js','investigate.js','decision.js','planner.js','review.js','assistant.js']))]:
        require(html.count('/*'+key+'*/') == 1)
        html = html.replace('/*'+key+'*/', value)
    TARGET.write_text(html, encoding='utf8')
    print(payload['run'], TARGET.name, len(html.encode('utf8')))


if __name__ == '__main__':
    build()
