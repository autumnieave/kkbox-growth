import numpy as np
from weekly import panel


def render(replay, mature, run, through, out, facts, text, mode, weekly, suggestions=None):
    totals = replay.groupby('policy')[['n','events','k','hits']].sum()
    totals['覆盖率'] = totals.hits / totals.events.replace(0,np.nan)
    totals['命中率'] = totals.hits / totals.k.replace(0,np.nan)
    print(run, totals, sep='\n')
    table = totals.rename(columns=dict(n='到期机会',events='流失',k='计划触达',hits='命中'))
    from sklearn.metrics import average_precision_score, brier_score_loss
    ap = average_precision_score(mature.y,mature.prob) if mature.y.sum() else float('nan')
    brier = brier_score_loss(mature.y,mature.prob)
    pages = {
        'decision': ('预算决策', '固定配额 fixed · 结转 bank · 结余释放 release。历史命中不代表挽回。' + table.to_html(float_format=lambda n:f'{n:.2%}') + '<a href="replay.csv">逐日对账</a>'),
        'scores': ('评分评估',f'同一成熟队列 · {len(mature):,} 次到期 · 流失率 {mature.y.mean():.2%} · AP {ap:.4f} · Brier {brier:.4f}。仅评估输入分数。'),
        'daily': ('成熟日报',f'<h2>相邻到期日</h2>{text}<p>来源：统计模板（{mode}），未调用模型。分解不代表因果。</p>' + ('<a href="evidence.csv">分组证据</a>' if not facts.empty else '') + panel(weekly, suggestions))}
    nav = '　'.join(f'<a href="{key}.html">{title}</a>' for key,(title,_) in pages.items())
    for key,(title,body) in pages.items():
        (out/f'{key}.html').write_text(f'''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>body{{max-width:1100px;margin:4vh auto;padding:1rem;font:17px/1.9 system-ui;color:#153149}}a{{color:#00776d}}details{{overflow:auto}}table{{width:100%;margin:2rem 0;border-collapse:collapse;text-align:center}}th,td{{padding:.6rem;border:1px solid #cad9dd}}th{{background:#e8f5f2}}</style>
<nav>{nav}</nav><h1>{title}</h1><p>{run} · 截至 {through.date()} · 到期日 {mature.date.min().date()} 至 {mature.date.max().date()}</p>{body}''',encoding='utf8')


