const names=['固定配额','动态结转','结余释放']
function policyResult(){
    const [[k,h],[m,j]]=[db.policies[0],db.policies[state.policy]]
    const cost=100*(h-j)/5545, limit=Number(state.limit)
    const valid=state.limit.trim()!==''&&Number.isFinite(limit)&&limit>=0&&limit<=100
    const saving=state.goal===0,qualified=saving?m<k&&cost<=limit:m===k&&j>h
    return {valid:!saving||valid,goal:saving?`少用名额，覆盖损失 ≤ ${state.limit} pp`:'同名额，多命中',
        verdict: saving&&!valid?'请填写 0–100 的百分点上限':qualified?'满足约束':'不满足约束',
        original:m<k&&j>=h?'支持':'反驳',
        delta:`入选 ${sign(m-k,0)} 人次，命中 ${sign(j-h,0)} 次，覆盖率 ${pp(-cost,6)}`}
}
function frequencyResult(){
    const [,gap,k,repeat,h]=db.frequency.find(([p,g])=>p===state.pct&&g===state.gap)
    return `固定比例 ${state.pct}% · ${gap?gap+' 日间隔':'无频控'}：入选 ${fmt(k)} 人次，重复 ${fmt(repeat)} 人次，命中 ${fmt(h)} 次，覆盖 ${pct(h/5545)}。`
}
function strategy(){
    const p=policyResult()
    const options=(xs,v)=>xs.map(x=>`<option ${x===v?'selected':''} value="${x}">${x}</option>`).join('')
    return header('预算有限，名额需要每天用完吗？',scope(),'到期前 7 天评分')+
    `<div class="columns"><div class="stack"><section class="box"><h2>相同队列的四种选择</h2>
    ${table(['策略','计划入选','命中流失','覆盖率','命中率'],[[9858,3464],...db.policies].map(([k,h],i)=>[
        i?names[i-1]:'业务规则',fmt(k),fmt(h),pct(h/5545),pct(h/k)]),state.policy+1)}
    <p class="caption">规则来自同预算历史基准。固定配额按日取前 10%；结转参考本月此前最多七日风险分 P90，释放方案额外按剩余天数安排最低用量。</p></section>
    <section class="box"><h2>以固定配额为对照</h2>
    <div class="row section">候选方案 ${tabs(names.slice(1),state.policy-1,'policy')}</div>
    <div class="row section">运营目标 ${tabs(['少用名额','同名额多命中'],state.goal,'goal')}</div>
    ${state.goal?'':`<div class="row section"><label>覆盖损失上限 <input id="limit" type="number" min="0" max="100" step="any" value="${esc(state.limit)}"> pp</label>${btn('0.05','eps0')}${btn('0.10','eps1')}</div>`}
    <div class="check">原判断：少用名额且命中次数不减　<span class="state bad">${p.original}</span></div>
    <div class="note" id="constraint"><b>当前目标：${p.verdict}</b><br>${p.delta}</div>
    <p class="caption">按未舍入的比例判断。上限是分析师设定的取舍，不修改原判断。</p></section>
    <section class="box"><h2>独立补查 · 预算和重复触达</h2>
    <div class="row section"><label>每日预算 <select id="pct">${options([5,10,15],state.pct)}</select> %</label>
    <label>间隔 <select id="gap">${options([0,7,30],state.gap)}</select> 天</label></div>
    <div class="note gray">${frequencyResult()}</div>
    <p class="caption">固定比例单独回放。重复人次 = 入选人次 − 不同会员数。不能把这个结果叠加到上面的结转或释放方案。</p>
    <details><summary>成本与上线验证建议</summary>相同每日 10% 下，风险 × 价值及风险 × 价值 ÷ 成本排序的覆盖率均为 69.88%，低于纯风险排序。价值和成本为代理字段。实际评估需按会员随机分组，统一触达频控和观测窗口，比较续费率差、触达成本及退订率；离线命中不代表挽回。</details></section></div>${assistant()}</div>`
}

function summary(){
    if(active()==='A'){
        const p=policyResult()
        return [`${names[state.policy]}对比固定配额：${p.delta}。`,`原判断「少用名额且命中次数不减」：${p.original}。`,
            `运营目标「${p.goal}」：${p.verdict}。`,frequencyResult(),'下一步：用未参与设计的月份回放，再按会员随机对照验证增量。']
    }
    if(active()==='B'){
        const [a,b]=db[state.window],v=db[state.window+'Effects']
        return [`名单命中率 ${fraction(sum(a.selected))} → ${fraction(sum(b.selected))}，覆盖率 ${pct(a.recall)} → ${pct(b.recall)}。`,
            `总体流失率 ${pct(a.rate)} → ${pct(b.rate)}，Lift ${a.lift.toFixed(2)} → ${b.lift.toFixed(2)}。对应命中率变化项分别为 ${pp(v.product[0],3)}、${pp(v.product[1],3)}。`,
            `按名单分解：结构、非自动组内、自动组内分别为 ${v.group.map(x=>pp(x,3)).join('、')}。两种视角不可相加。`,
            `全队列 AP ${a.ap.toFixed(4)} → ${b.ap.toFixed(4)}。${state.window==='matched'?'两周各剔除最后一个星期二，仅作敏感性检查。':''}`,
            '下一步：用同一未训练队列、同一预算对比新旧模型。现有证据不足以判定重训收益。']
    }
    const c=db.cases[state.day],g=state.group
    return [`总体流失率 ${fraction(sum(c.base))} → ${fraction(sum(c.current))}。`,
        `结构贡献 ${pp(c.effects[0],3)}，组内合计 ${pp(c.effects[1]+c.effects[2],3)}。`,
        `${groups[g]}组流失率 ${fraction(c.base[g])} → ${fraction(c.current[g])}。`,
        '下一步：核查该组到期构成及行为切面。分桶可重叠，贡献不证明因果。']
}
function saveReport(){
    if(active()==='A'&&!policyResult().valid)return notify('请先修正损失上限')
    const key=ref(),r={key,run:db.run,scene:active(),scope:scope(),facts:summary(),review:inquiry().confirmed,checks:checks(),note:notes.get(key)||'',
        title:{B:'名单质量与模型复核',A:'预算策略比较',C:'流失率异动诊断'}[active()]}
    log.unshift(r)
    notify('已保存第 '+log.length+' 份快照 · 在分析报告中查看')
    $('nav').innerHTML=nav()
}
function markdown(r){
    const memo=r.note.replace(/[<>]/g,c=>c==='<'?'&lt;':'&gt;').replace(/\n/g,'\n    ')
    return `## ${r.title}\n\n${r.scope} · ${r.run} / ${r.key}\n\n${r.review?'### 业务判断核验\n\n    '+caseReport(r).replace(/[<>]/g,c=>c==='<'?'&lt;':'&gt;').replace(/\n/g,'\n    ')+'\n\n':''}${r.facts.map(t=>'- '+t).join('\n')}\n\n### 独立背景检查\n\n`+
        r.checks.map(v=>`- ${v.title}：${v.status}。${v.proof}（${v.origin}） [${r.key}/${v.key}]`).join('\n')+
        (memo?`\n\n### 分析师批注（未核验）\n\n    ${memo}`:'')
}
function reports(){
    return header('分析报告','按保存时的范围保留快照，切换日期不会改写旧结论。刷新前请导出。',log.length?btn('导出 Markdown','export','primary'):'')+
    `<div class="columns"><div class="stack">${log.length?log.map((r,i)=>`<article class="box">
    <div class="spread"><h2>${r.title}</h2>${btn('移除此快照','remove:'+i,'text')}</div>
    <p class="caption">${r.scope} · ${esc(r.key)}</p>
    ${r.review?`<blockquote>业务判断核验<pre>${esc(caseReport(r))}</pre></blockquote>`:''}
    <h3>独立背景检查</h3><ul>${r.facts.map(t=>`<li>${esc(t)}</li>`).join('')}</ul>
    ${r.checks.map(t=>`<p><b>${t.title} · ${t.status}</b>　${t.proof} <small>（${t.origin}）</small></p>`).join('')}
    ${r.note?`<blockquote>分析师批注（未核验）<pre>${esc(r.note)}</pre></blockquote>`:''}</article>`).join(''):
        `<div class="box"><h2>还没有专题快照</h2><p class="caption">从异动诊断或策略评估选择证据，点击「加入报告」。</p><br>${btn('调查名单表现 →','B','primary')}</div>`}</div>
    <aside><section class="box"><h2>生成运营日报</h2><p class="caption">选择成熟到期日，按统计模板生成七日对照，包含两组证据与排查提示。</p>
    <select class="section" id="daily">${db.cases.map((v,i)=>`<option value="${i}" ${i===state.day?'selected':''}>${v.date}</option>`).join('')}</select>
    ${btn('预览日报','daily','text')}</section></aside></div>`
}
const disclaimer=`T−7 评分，T+30 观察，标签截止 ${db.through}。pp 表示百分点。各窗口分别解释，计划入选不是实际触达，历史命中不等于挽回。`
function dailyText(){
    const c=db.cases[Number($('daily').value)],m=c.effects[0],w=c.effects[1]+c.effects[2]
    const focus=Math.abs(c.effects[1])>=Math.abs(c.effects[2])?0:1
    return `# 会员流失日报 · ${c.date}\n\n基期 ${c.start} 至 ${c.end} 合并 · ${db.run}\n\n`+
        `总体流失率 ${fraction(sum(c.base))} → ${fraction(sum(c.current))}。\n结构贡献 ${pp(m,3)}，组内贡献 ${pp(w,3)}。\n\n`+
        groups.map((t,i)=>`- ${t}：${fraction(c.base[i])} → ${fraction(c.current[i])}`).join('\n')+
        `\n\n建议：${Math.abs(m)>Math.abs(w)?'先检查两组到期占比变化。':''}复查${groups[focus]}组，组内贡献绝对值较大。该线索不证明业务原因。\n\n${disclaimer}`
}
function download(text,file){
    const a=document.createElement('a')
    a.href=URL.createObjectURL(new Blob([text],{type:'text/markdown;charset=utf-8'}))
    a.download='kkbox-'+file+'.md';a.click()
    setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
