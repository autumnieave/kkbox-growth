"""Export auditable evidence cards; no API connections or raw identifiers."""
import json
from pathlib import Path

folder=Path(__file__).resolve().parent/'out'/'policy'


def export():
    data=json.loads((folder/'facts.json').read_text(encoding='utf8'))
    cards=[]
    for month in (1,2):
        by={r['policy']:r for r in data['summary'] if r['month']==month}
        for policy,name in [('bank','滚动门槛'),('release','余额平摊')]:
            r=by[policy];f=by['fixed']
            assert r['hits']-f['hits']==r['delta_hits']
            cards.append(dict(id=f'M{month}-{policy}',question=f'{month} 月{name}和每日固定策略相比怎么样？',
                answer=f"{name}使用 {r['k']}/{r['quota']} 个名额，命中 {r['hits']} 次流失，固定策略命中 {f['hits']} 次，差额 {r['delta_hits']:+}。",
                source='summary.csv',where={'month':month,'policy':['fixed',policy]},formula='hits(policy) - hits(fixed)'))
        m=next(r for r in data['models'] if r['month']==month and r['model']=='cat')
        assert m['daily_hits']==by['fixed']['hits']
        cards.append(dict(id=f'M{month}-ranking',question=f'{month} 月整期排名能否直接用于每日筛选？',
            answer=f"整期覆盖率 {m['recall']:.2%}，每日覆盖率 {m['daily_recall']:.2%}。整期排序需要未来分数，不可直接执行。",
            source='../validation/budget.csv',where={'month':month,'variant':'stats','model':'cat'},formula='hits/events; daily_hits/events'))
    for a in data['alerts']:
        if not a['alert']:continue
        date=a['date'][:10]
        driver='缺组不分解。' if a['mix_pp'] is None else f"结构贡献 {a['mix_pp']:+.2f}、组内贡献 {a['within_pp']:+.2f} 个百分点。"
        cards.append(dict(id='A'+date,question=f'{date} 到期队列为何触发提示？',answer=f"截至 {a['mature'][:10]}，相对前七日合并流失率变化 {a['delta_pp']:+.2f} 个百分点。"+driver,
            source='alerts.csv',where={'date':date},formula='100*(events/n - previous_events/previous_n)'))
    assert len({c['id'] for c in cards})==len(cards)
    bundle={'scope':'2017 年 1 月 8—31 日及 2 月。按到期机会统计，非独立人数。','limits':'历史回放，不估算增量挽回、收益或因果关系。异常仅为排查线索。','cards':cards}
    (folder/'evidence.json').write_text(json.dumps(bundle,ensure_ascii=False,indent=2),encoding='utf8')
    print('Evidence cards:',len(cards))

if __name__=='__main__':export()
