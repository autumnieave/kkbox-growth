"""Validate independent marginal tables and compare fixed T-7 subgroups."""
from fractions import Fraction
import pandas as pd

TARGETS = {
    'silent': ('沉默至少 7 天', {'7-13','14-29','30'}, {'0','1-6','7-13','14-29','30'}),
    'listening': ('近七天听歌时长下降', {'down'}, {'inactive','down','up','flat'}),
    'plan': ('28–31 天套餐', {'monthly'}, {'nonpositive','short','monthly','long'}),
    'cancelled': ('取消标记为 1', {'1'}, {'0','1'})}


def validated(mature, path):
    data = pd.read_csv(path, dtype={'bucket':str},parse_dates=['t']).rename(columns={'t':'date','auto_flag':'auto'})
    keys = ['date','auto']
    if (data.isna().any().any() or data.duplicated(keys+['dimension','bucket']).any()
            or set(data.dimension)!=set(TARGETS) or not data.auto.isin([0,1]).all()
            or not data.n.gt(0).all() or not data.events.between(0,data.n).all()
            or not data[['n','events']].mod(1).eq(0).all().all()):
        raise ValueError('Invalid signal counts or duplicate keys')
    expected = mature.groupby(keys).y.agg(n='size',events='sum')
    data = data[data.date <= mature.date.max()]
    for dim, (_, selected, allowed) in TARGETS.items():
        part = data[data.dimension.eq(dim)]
        totals = part.groupby(keys)[['n','events']].sum()
        if not set(part.bucket)<=allowed or not totals.equals(expected):
            raise ValueError('Signal cohort mismatch: '+dim)
    return data


def attach(rows, mature, path):
    if rows.empty:
        return rows
    data = validated(mature, path)
    return summarize(rows, mature, data)


def summarize(rows, mature, data):
    keys = ['date','auto']
    expected = mature.groupby(keys).y.agg(n='size',events='sum')
    result = rows.copy()
    for dim, (_, selected, allowed) in TARGETS.items():
        part = data[data.dimension.eq(dim)]
        counts = part[part.bucket.isin(selected)].groupby(keys)[['n','events']].sum().reindex(expected.index,fill_value=0)
        for g in (0,1):
            daily = counts.xs(g,level='auto').reindex(pd.date_range(mature.date.min(),mature.date.max()),fill_value=0)
            for period, frame in [('day',daily),('base',daily.shift().rolling(7).sum())]:
                for field in ['n','events']:
                    result[f'auto{g}_{dim}_{period}_{field}'] = frame.loc[pd.to_datetime(rows.date),field].astype(int).to_numpy()
    return result


def focus(row):
    def magnitude(p):
        n0, n1 = getattr(row,p+'_base_n'), getattr(row,p+'_n')
        weight = n0/(row.auto0_base_n+row.auto1_base_n) + n1/(row.auto0_n+row.auto1_n)
        return weight * abs(getattr(row,p+'_events')/n1-getattr(row,p+'_base_events')/n0)
    return max(('auto0','auto1'),key=magnitude)


def explain(base, day):
    """Decompose the focus group's change, not the platform-wide change."""
    def rates(cell):
        n, m = cell['n'], cell['other_n']
        return (Fraction(n,n+m), Fraction(cell['events'],n),
                Fraction(cell['other_events'],m),
                Fraction(cell['events']+cell['other_events'],n+m))
    w,a,b,r = rates(base)
    v,c,d,s = rates(day)
    target = (w+v)*(c-a)/2
    rest = (2-w-v)*(d-b)/2
    mix = (v-w)*(a+c-b-d)/2
    net = s-r
    if target+rest+mix != net:
        raise ValueError('Focus decomposition mismatch')
    direction = target*net
    return dict(net=float(net*100),target=float(target*100),rest=float(rest*100),
                mix=float(mix*100),verdict='反向抵消' if direction<0 else
                '方向一致' if direction>0 else '无法判断')


def query(row, evidence_id, dimensions, budget):
    """Execute one complete, bounded plan against a trusted evidence row."""
    dims = tuple(dimensions)
    if (row.evidence_id != evidence_id or type(budget) is not int or
            not 1 <= len(dims) <= budget <= len(TARGETS) or
            len(set(dims)) != len(dims) or not set(dims) <= TARGETS.keys()):
        raise ValueError('Invalid investigation plan')
    prefix = focus(row)
    results = []
    for dim in dims:
        item = dict(evidence_id=evidence_id, group=prefix, dimension=dim)
        gaps = []
        for period, suffix in [('base','_base'),('day','')]:
            key = f'{prefix}_{dim}_{period}'
            n, e = getattr(row,key+'_n'), getattr(row,key+'_events')
            other = getattr(row,prefix+suffix+'_n')-n
            lost = getattr(row,prefix+suffix+'_events')-e
            if not (0 <= e <= n and 0 <= lost <= other and n+other > 0):
                raise ValueError('Inconsistent subgroup counts')
            item[period] = dict(n=n,events=e,other_n=other,other_events=lost)
            if min(n,other) >= 30:
                gaps.append(Fraction(e,n)-Fraction(lost,other))
        gap = gaps[1]-gaps[0] if len(gaps)==2 else None
        lead = gap is not None and abs(gap)>=Fraction(1,20)
        results.append(dict(item,gap_pp=None if gap is None else float(100*gap),
                            lead=lead, explanation=explain(item['base'],item['day']) if lead else None))
    return results


def next_check(item):
    """Render only the largest aligned contribution within this partition."""
    x = item['explanation']
    if not x or not x['net']:
        return ''
    parts = ('target','rest','mix')
    best = max(x[k]*x['net'] for k in parts)
    winners = [k for k in parts if x[k]*x['net']==best]
    if len(winners)!=1:
        return '多项贡献并列，不指定唯一优先排查对象。'
    main = winners[0]
    target = TARGETS[item['dimension']][0]
    other = {'plan':'其他套餐','listening':'听歌时长未下降（含不活跃）',
             'silent':'沉默不足 7 天','cancelled':'取消标记为 0'}
    group = other[item['dimension']] if main=='rest' else target
    metric = '占比' if main=='mix' else '流失率'
    values = []
    for period in ('base','day'):
        c = item[period]
        if main=='mix':
            a,b=c['n'],c['n']+c['other_n']
        elif main=='rest':
            a,b=c['other_events'],c['other_n']
        else:
            a,b=c['events'],c['n']
        values.append(f'{a}/{b}（{a/b:.2%}）')
    return f'先核对焦点组内「{group}」会员的{metric}：前七天合并 {values[0]} → 当日 {values[1]}。'


def panel(row,prefix):
    if not hasattr(row,prefix+'_silent_day_n'):
        return ''
    lines, notes = [], []
    if prefix != focus(row):
        raise ValueError('Unexpected focus group')
    for item in query(row,row.evidence_id,TARGETS,len(TARGETS)):
        cells = [TARGETS[item['dimension']][0]]
        x = item['explanation']
        if x:
            notes.append(f"<li><b>{next_check(item)}</b><br>{cells[0]}：该子群自身流失率变化贡献 {x['target']:+.3f}，"
                         f"其余成员贡献 {x['rest']:+.3f}，占比变化贡献 {x['mix']:+.3f}。"
                         f"该子群贡献与焦点组净变化（{x['net']:+.3f}）<b>{x['verdict']}</b>。</li>")
        for period in ('base','day'):
            data = item[period]
            n, events = data['n'],data['events']
            cells.append(f'{n/(n+data["other_n"]):.1%}')
            cells.append(f'{events}/{n} ({events/n:.1%})' if n else '无样本')
        gap = item['gap_pp']
        cells.append('样本不足' if gap is None else f'{gap:+.2f}' + (' · 复核' if item['lead'] else ''))
        lines.append(cells)
    table = pd.DataFrame(lines,columns=['T-7 快照','基期占比','基期流失','当日占比','当日流失','变化差（百分点）'])
    review = ('<p>复核：子群自身变化是否推动焦点组同向变化？（百分点）</p><ul>'
              + ''.join(notes) + '</ul><small>每项单独分解焦点组变化。方向一致不代表主因或因果。</small>'
              if notes else '<p>暂无满足复核条件的线索，不能据此排除其他解释。</p>')
    return table.to_html(index=False)+'<small>变化差 = 该子群流失率变化 − 其余人群变化。两期各组均至少 30 次到期且绝对差达 5 个百分点时标记复核。分组可重叠，不可相加。听歌下降指截至快照日的最近七天时长低于此前七天。</small>'+review
