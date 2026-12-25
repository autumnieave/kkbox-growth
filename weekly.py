"""Recompute seven-day evidence before accepting any cached direct response."""
import json
import pandas as pd
from signals import panel as signal_panel, focus as focus_group
from insight_eval import facts, check


def load_cache(folder):
    if folder is None:
        return {}, {}
    inputs = json.loads((folder/'input.json').read_text(encoding='utf-8-sig'))
    logs = json.loads((folder/'runs.json').read_text(encoding='utf-8-sig'))
    drafts = {}
    for row in logs:
        if row['mode'] == 'direct':
            date = row['date']
            if date in drafts:
                raise ValueError('Ambiguous direct draft for ' + date)
            drafts[date] = row['text']
    return inputs, drafts


def audit(mature, run, folder=None):
    inputs, drafts = load_cache(folder)
    counts = mature.groupby(['date','auto']).y.agg(['size','sum']).unstack(fill_value=0)
    daily = mature[['date','auto','prob']].copy()
    if 'paid_positive' in mature:
        daily['paid_n'] = mature.paid_positive.astype(int)
        daily['paid_events'] = mature.y * daily.paid_n
    sums = daily.groupby(['auto','date']).sum()
    rows = []
    for i in range(7,len(counts)):
        window = counts.iloc[i-7:i+1]
        if (window.index[-1]-window.index[0]).days != 7:
            continue
        date = str(window.index[-1].date())
        pair = {}
        for g in (0,1):
            group = window.xs(g,axis=1,level='auto') if g in window['size'] else None
            if group is None:
                break
            pair[f'auto{g}'] = group.iloc[:-1].sum().tolist() + group.iloc[-1].tolist()
        if len(pair)!=2 or any(min(v[0],v[2])==0 for v in pair.values()):
            continue
        gold = facts(pair)
        status, driver_ok = 'template', None
        if folder is not None:
            if inputs.get(date) != pair:
                status = 'unmatched'
            elif not isinstance(drafts.get(date),str):
                status = 'missing'
            else:
                errors, _, _, driver_ok = check(drafts[date],gold)
                status = 'fallback' if errors else 'verified'
        counts_by_group = {f'{key}_{name}':value for key, values in pair.items()
                           for name,value in zip(('base_n','base_events','n','events'),values)}
        probes = {}
        for group_id in (0,1):
            for period, dates in [('base',window.index[:-1]),('day',window.index[-1:])]:
                sample = sums.loc[group_id].reindex(dates).sum()
                key = f'auto{group_id}_{period}'
                probes[key+'_score'] = sample.prob / pair[f'auto{group_id}'][0 if period=='base' else 2]
                if 'paid_n' in sample:
                    probes[key+'_paid_n'] = int(sample.paid_n)
                    probes[key+'_paid_events'] = int(sample.paid_events)
        rows.append(dict(evidence_id=f'{run}:7d:{date}',date=date,
                         start=str(window.index[0].date()),end=str(window.index[-2].date()),
                         **counts_by_group, **probes, **gold, status=status, driver_ok=driver_ok))
    return pd.DataFrame(rows)


def investigate(rows):
    """Use the same three-decimal percentage points as the historical audit."""
    conflicts = rows[rows.mix * rows.within < 0].copy()
    conflicts['reversal'] = conflicts.delta * conflicts.within < 0
    conflicts['offset'] = conflicts[['mix','within']].abs().min(axis=1)
    return conflicts.sort_values(['offset','date'], ascending=[False,True])


def probe_text(row, prefix):
    before = getattr(row,prefix+'_base_score')
    after = getattr(row,prefix+'_day_score')
    score = f'T-7 平均风险分 {before:.2%} → {after:.2%}（未经校准，不等于实际流失率）。'
    if not hasattr(row,prefix+'_base_paid_n'):
        return score + '缺少金额字段，未做付费筛选。'
    parts = []
    for period in ('base','day'):
        key = f'{prefix}_{period}_paid'
        n, lost = getattr(row,key+'_n'), getattr(row,key+'_events')
        if not n:
            return score + '正付费子集存在空分母，无法比较。'
        parts.append(f'{lost}/{n}（{lost/n:.2%}）')
    return score + '仅保留付费金额大于零的到期记录，流失率：' + ' → '.join(parts) + '。'


def drilldown(rows):
    cases = investigate(rows)
    parts = [f'<h3>总体变化是否掩盖了组内风险？</h3><p>{len(rows)} 个可比较日中，'
             f'{len(cases)} 天结构与组内贡献相互抵消，其中 {cases.reversal.sum()} 天'
             '总体与组内贡献反向。按抵消量从大到小排列。仅用于排查，不代表显著性或因果关系。</p>']
    for row in cases.itertuples():
        detail = []
        for prefix, label in [('auto0','非自动续费'),('auto1','自动续费')]:
            before, after = getattr(row,prefix+'_base_n'), getattr(row,prefix+'_n')
            old, new = getattr(row,prefix+'_base_events'), getattr(row,prefix+'_events')
            w0 = before / (row.auto0_base_n + row.auto1_base_n)
            w1 = after / (row.auto0_n + row.auto1_n)
            contribution = 50*(w0+w1)*(new/after-old/before)
            detail.append([label,f'{w0:.2%} → {w1:.2%}',f'{old}/{before} ({old/before:.2%})',
                           f'{new}/{after} ({new/after:.2%})',contribution])
        if abs(sum(d[-1] for d in detail)-row.within) > .000501:
            raise ValueError('Inconsistent group contributions: '+row.evidence_id)
        index = int(focus_group(row)[-1])
        focus = detail[index][0]
        table = pd.DataFrame(detail,columns=['分组','占比','前七日流失/到期','当日流失/到期','组内贡献'])
        title = '总体与组内反向' if row.reversal else '部分抵消' if row.delta else '总体持平'
        parts.append(f'''<details><summary>{row.date} · {title} · 总变化 {row.delta:+.3f}，
        结构 {row.mix:+.3f}，组内 {row.within:+.3f}</summary>
        <p>基期 {row.start} 至 {row.end}。先核对{focus}组，其组内贡献绝对值最大。</p>
        {table.to_html(index=False,float_format=lambda v:f'{v:+.3f}')}
        <p>补查 · {focus}：{probe_text(row, f'auto{index}')}</p>
        {signal_panel(row, f'auto{index}')}
        <small>统计规则 · 单位：百分点 · {row.evidence_id}</small></details>''')
    return ''.join(parts)


def cross_note(row, items):
    from fractions import Fraction
    leads = [i['label'] for i in items if i['lead']]
    if not leads:
        return ''
    group = focus_group(row)
    def get(key):
        return getattr(row,group+'_'+key,None)
    delta = Fraction(get('events'),get('n'))-Fraction(get('base_events'),get('base_n'))
    notes = [f'焦点组实际流失率变化 {100*float(delta):+.3f} 个百分点。']
    if pd.notna(get('day_score')) and pd.notna(get('base_score')):
        score = get('day_score')-get('base_score')
        flag = '，与实际变化反向' if score*delta<0 else ''
        notes.append(f'T−7 平均风险分变化 {score:+.4f}{flag}。组均分不等于流失率，也不能衡量个人排序准确性。')
    if all(pd.notna(get(t+'_paid_'+k)) for t in ('base','day') for k in ('n','events')):
        if min(get('base_paid_n'),get('day_paid_n'))>=30:
            paid = (Fraction(get('day_paid_events'),get('day_paid_n'))-
                    Fraction(get('base_paid_events'),get('base_paid_n')))
            flag = '，方向反转，先核对被排除的记录' if paid*delta<0 else ''
            notes.append(f'只看正付费记录，流失率变化 {100*float(paid):+.3f} 个百分点{flag}。')
        else:
            notes.append('正付费样本不足，暂不比较。')
    if len(leads)>1:
        notes.append('可切换对照：'+'、'.join(leads)+'。人群可能重叠，不能合计贡献。')
    return ''.join(notes)


def explorer(rows, suggestions=None):
    import json
    from advice import advice
    from signals import TARGETS, query, next_check
    if rows.empty or 'auto0_silent_day_n' not in rows:
        return ''
    days = {}
    for row in rows.sort_values('delta', ascending=False).itertuples():
        items = query(row, row.evidence_id, TARGETS, len(TARGETS))
        for item in items:
            item.update(label=TARGETS[item['dimension']][0], check=next_check(item),
                        advice=advice(item, suggestions or {}))
        days[str(row.date)] = dict(start=str(row.start), end=str(row.end),
                                   delta=row.delta, mix=row.mix, within=row.within, items=items,
                                   cross=cross_note(row, items))
    data = json.dumps(days, ensure_ascii=False, allow_nan=False).replace('<', r'\u003c')
    return '''<section id="diagnosis">
<style>
#diagnosis{padding:clamp(12px,3vw,28px);background:#eff7f6;border-radius:16px;font-size:16px}
#diagnosis select{max-width:100%;padding:8px;border:1px solid #64908b;border-radius:6px;font:inherit}
#diagnosis label{display:block;margin:10px 0}#diagnosis table{background:white;margin:12px 0}
#diagnosis td,#diagnosis th{padding:6px}#diagnosis strong{color:#00665d}
#diagnosis small{overflow-wrap:anywhere}#diagnosis h3{margin:0}
#guidance{padding:14px;background:white;border-left:4px solid #00776d;margin:12px 0}
#guidance p{margin:4px 0}
</style>
<h3>流失异动调查</h3>
<label>到期日（按流失率变化降序） <select id="cohort"></select></label>
<p id="overview"></p>
<label>调查维度 · T−7 快照 <select id="segment"></select></label>
<div aria-live="polite"><strong id="finding"></strong><p id="breakdown"></p>
<aside id="guidance" hidden><b>运营解读与复核建议</b><p id="suggestion"></p><small id="origin"></small></aside>
<aside id="crossCheck" hidden><b>焦点组复核 · 统计对照</b><p id="crossText"></p></aside>
<div style="overflow:auto"><table><thead><tr><th>流失 / 到期</th><th>前七天合并</th><th>当日</th></tr></thead>
<tbody id="counts"></tbody></table></div><small id="trace"></small></div>
<details><summary>复核标准与数据边界</summary>两期目标与其余人群各至少 30 次到期，两者流失率变化之差的绝对值至少 5 个百分点。
听歌下降指截至快照日的最近七天听歌时长低于此前七天。
各维度单独拆解，不可跨维度相加或推断因果。</details></section>
<script>(() => {
const days = ''' + data + ''';
const el=id=>document.getElementById(id), date=el('cohort'), dim=el('segment');
const pp=n=>(n>0?'+':'')+n.toFixed(3);
for(const [d,v] of Object.entries(days)) date.add(new Option(`${d} · ${pp(v.delta)} 个百分点`,d));
for(const i of days[date.value].items) dim.add(new Option(i.label,i.dimension));
function show(){
 const v=days[date.value], i=v.items.find(x=>x.dimension===dim.value), x=i.explanation;
 const group=i.group==='auto0'?'非自动续费':'自动续费';
 el('overview').textContent=`对照 ${v.start} 至 ${v.end}，总体变化 ${pp(v.delta)} 个百分点：结构 ${pp(v.mix)}，组内 ${pp(v.within)}。优先核对组内贡献绝对值最大的${group}会员。`;
 el('finding').textContent=i.lead?(i.check||'焦点组净变化为零，无同向主项。'):
   i.gap_pp===null?'停止排查：至少一组到期次数不足 30。':'停止排查：变化差绝对值不足 5 个百分点。';
 el('breakdown').textContent=x?`${group}组流失率变化 ${pp(x.net)} 个百分点：目标群体自身 ${pp(x.target)}，其余群体 ${pp(x.rest)}，构成 ${pp(x.mix)}。目标自身与组内净变化${x.verdict}。`:'';
 el('guidance').hidden=!i.advice;
 el('suggestion').textContent=i.advice?.text||'';
 el('origin').textContent=i.advice?.source||'';
 el('crossCheck').hidden=!i.lead;
 el('crossText').textContent=i.lead?v.cross:'';
 const body=el('counts'); body.replaceChildren();
 for(const key of ['', 'other_']){
   const tr=body.insertRow(); tr.insertCell().textContent=key?'组内其余会员':i.label;
   for(const p of [i.base,i.day]){
     const n=p[key+'n'], e=p[key+'events'];
     tr.insertCell().textContent=n?`${e}/${n}（${(100*e/n).toFixed(2)}%）`:'无样本';
   }
 }
 el('trace').textContent=(i.gap_pp===null?'':`变化差 ${pp(i.gap_pp)} 个百分点 · `)+`证据 ${i.evidence_id} / ${i.group} / ${i.dimension}`;
}
date.onchange=dim.onchange=show; show();
})();</script>'''


def panel(rows, suggestions=None):
    if rows.empty:
        return '<p>暂无连续八天且两组均可比较的成熟数据。</p>'
    latest = rows.iloc[-1]
    labels = {'verified':'缓存四字段一致','fallback':'缓存不一致，规则回退',
              'unmatched':'分组证据不匹配','missing':'缺少缓存','template':'统计模板'}
    drivers = {'mix':'会员结构','within':'组内风险','tie':'并列'}
    summary = (f'可比较 {len(rows)} 天 · 缓存一致 {sum(rows.status=="verified")} 天 · '
               f'回退 {sum(rows.status=="fallback")} 天')
    view = rows.iloc[::-1][['date','delta','mix','within','driver','status']].copy()
    view['driver'] = view.driver.map(drivers)
    view['status'] = view.status.map(labels)
    view.columns = ['到期日','总变化','结构','组内','主导项','核验状态']
    table = view.to_html(index=False,float_format=lambda v:f'{v:+.3f}')
    return f'''<h2>与前七天合并值对比</h2><p>{latest.date} 对比 {latest.start} 至 {latest.end}，
    主导项：{drivers[latest.driver]}。变化和贡献均为百分点，按三位小数判定。</p>
    <p>{summary}。表内数字全部来自统计计算，仅核验历史回答，未实时推理。</p>
    <a href="weekly.csv">下载分组计数和核验结果</a>{explorer(rows, suggestions)}{drilldown(rows)}
    <details><summary>全部逐日记录</summary>{table}</details>'''
