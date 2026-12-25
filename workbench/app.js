const $=id=>document.getElementById(id)
const fmt=n=>n.toLocaleString('en-US'), pct=(n,p=2)=>n==null?'无样本':(100*n).toFixed(p)+'%'
const sign=(n,p=2)=>(n>0?'+':'')+n.toFixed(p), pp=(n,p=2)=>sign(n,p)+' pp'
const rate=([n,e])=>n?e/n:null, fraction=([n,e])=>`${fmt(e)} / ${fmt(n)}${n?' · '+pct(e/n):' · 无样本'}`
const sum=rows=>rows.reduce(([n,e],[a,b])=>[n+a,e+b],[0,0])
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const short=s=>s.slice(5).replace('-','/'), groups=['非自动续费','自动续费']
const btn=(label,action,cls='')=>`<button class="${cls}" data-act="${action}">${label}</button>`
const tabs=(labels,active,prefix)=>`<div class="tabs">${labels.map((t,i)=>btn(t,prefix+i,i===active?'on':'')).join('')}</div>`
const table=(head,rows,focus=-1)=>`<div class="scroll"><table><thead><tr>${head.map(h=>`<th>${h}</th>`).join('')}</tr></thead><tbody>${rows.map((row,i)=>`<tr class="${i===focus?'active':''}">${row.map(x=>`<td>${x}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`
const bar=(labels,effects)=>effects.map((n,i)=>`<div class="bar"><span>${labels[i]}</span><div class="track"><span class="${n>0?'positive':''}" style="width:${100*Math.abs(n)/Math.max(.000001,...effects.map(Math.abs))}%"></span></div><b>${pp(n,3)}</b></div>`).join('')
const screens=['增长概览','异动诊断','策略评估','分析报告']
const state={page:0,scene:'B',window:'weeks',chart:0,day:4,group:0,policy:1,limit:'0.10',goal:0,pct:10,gap:0}
const log=[], notes=new Map(), selections=new Map()
const active=()=>state.page===2?'A':state.scene
const ref=()=>active()==='A'?`A-${state.goal}-${state.policy}-${state.goal?'equal':state.limit}-${state.pct}-${state.gap}`:
    active()==='B'?`B-${state.window}`:`C-${db.cases[state.day].date}-${state.group}`
const header=(title,desc,tools='')=>`<div class="spread"><div><h1>${title}</h1><p class="caption">${desc}</p></div>${tools}</div>`
const scope=()=>active()==='A'?'2017/01/08 – 02/28 · 52 天每日预算 · 5,545 次流失':active()==='B'?
    db[state.window].map(w=>short(w.start)+'–'+short(w.end)).join(' 对比 ')+' · 每日固定前 10%':
    db.cases[state.day].date+' 对比此前七个自然日合并 · '+groups[state.group]+'（补查）'
const timeline=db.daily.slice(-14)
function spark(points){
    const low=Math.min(...points),span=Math.max(...points)-low||1
    const line=points.map((v,i)=>`${i*7},${28-24*(v-low)/span}`).join(' ')
    return `<svg viewBox="-1 0 94 34" aria-hidden="true"><polygon points="0,34 ${line} 91,34" fill="#e7f6f3"/><polyline points="${line}" fill="none" stroke="#0b998a" stroke-width="2" stroke-linejoin="round"/></svg>`
}
function chart(){
    const mode=state.chart
    const sets=[['名单命中率','流失覆盖率'],['总体流失率'],['到期人次']][mode]
    const scale=[1,.1,8000][mode],x=i=>56+i*49
    const data=timeline.map(([d,n,e,k,h])=>[[h/k,h/e],[e/n],[n]][mode])
    const y=v=>192-160*v/scale
    return `<div class="spread"><h2>每日表现</h2>${tabs(['名单','流失率','到期量'],mode,'plot')}</div>
    <p class="caption">${sets.map((t,i)=>`<span class="legend ${i?'alt':''}"></span>${t}`).join('')}<span style="float:right">浅色区域为后一周</span></p>
    <div class="plot"><svg viewBox="0 0 725 226" role="img" aria-label="2 月 15 至 28 日 ${sets.join('、')} 趋势">
    <rect x="375" y="23" width="339" height="169" fill="#f0f7f8"/>
    ${[0,1,2,3,4].map(i=>`<path d="M47 ${192-i*40}h667" stroke="#dce6ea" stroke-dasharray="4 3"/><text x="43" y="${196-i*40}" text-anchor="end">${mode===2?i*2000:pct(i*scale/4,mode===1?1:0)}</text>`).join('')}
    ${timeline.map(([day],i)=>`<text x="${x(i)}" y="215" text-anchor="middle">${short(day)}</text>`).join('')}
    ${sets.map((s,j)=>`<g stroke="${j?'#597ce1':'#009587'}"><polyline points="${data.map((r,i)=>x(i)+','+y(r[j])).join(' ')}" stroke-width="3" fill="none" stroke-linejoin="round"/>
    ${data.map((r,i)=>`<circle cx="${x(i)}" cy="${y(r[j])}" r="4" fill="white" stroke-width="2"><title>${timeline[i][0]} ${s} ${mode===2?fmt(r[j]):pct(r[j])}</title></circle>`).join('')}</g>`).join('')}</svg></div>`
}
function overview(){
    const [a,b]=db.weeks, last=timeline.at(-1)
    const tasks=[['02/22 – 02/28','名单命中率下降，模型失效了吗？','区分整体风险、名单构成和排序变化。','B','warn'],
        ['01/19 · 对比前七日','总体改善，哪些会员风险反而升高？','检查续费分组和听歌行为。','C','blue'],
        ['52 天回放','减少 1,252 个名额，要付出多少代价？','比较命中损失和预算约束。','A','']]
    return header('会员增长概览','2017 年 2 月 22–28 日　对比 2 月 15–21 日　·　每日按 CatBoost 风险选前 10%',`<span class="tag">历史回放　/　标签已成熟</span>`)+
    `<div class="cards">${[['到期人次','n',r=>r[1]],['总体流失率','rate',r=>r[2]/r[1]],['名单命中率','precision',r=>r[4]/r[3]],['流失覆盖率','recall',r=>r[4]/r[2]]].map(([label,k,fn],i)=>
        `<div class="stat box"><span class="muted">${label}</span><b>${i?pct(b[k]):fmt(b.n)}</b>${spark(timeline.map(fn))}<small>较前周　${i?pp((b[k]-a[k])*100):'+'+pct(b.n/a.n-1)}</small></div>`).join('')}</div>
    <div class="columns"><section class="box"><div id="chart">${chart()}</div>
    <div class="note"><b>2 月 28 日有 ${fmt(last[1])} 次到期</b>，占当周 ${pct(last[1]/b.n)}，当天名单命中率只有 ${pct(last[4]/last[3])}。 ${btn('比较同星期的六天 →','six','text')}</div>
    <details><summary>查看每日分子与分母</summary>${table(['到期日','到期','流失','入选','命中'],timeline.map(([d,...v])=>[short(d),...v.map(fmt)]))}</details></section>
    <section class="box"><h2>待调查的问题</h2>${tasks.map(([d,t,s,k,c])=>`<button class="task" data-act="${k}"><i>↗</i><span class="tag ${c}">${d}</span><b>${t}</b><small>${s}</small></button>`).join('')}</section></div>
    <section class="box section"><div class="spread"><h2>续费群体表现</h2>${btn('查看名单分解 →','B','text')}</div>
    ${table(['全体到期会员','到期人次','流失率','前周流失率','名单入选','名单命中率','组内 AP'],groups.map((g,i)=>[g,fmt(b.population[i][0]),pct(rate(b.population[i])),pct(rate(a.population[i])),fmt(b.selected[i][0]),pct(rate(b.selected[i])),b.segment_ap[i].toFixed(4)]))}
    <p class="caption">按到期事件计数，同一会员可多次到期。组内 AP 使用该组全体到期事件。pp 表示百分点。</p></section>`
}
