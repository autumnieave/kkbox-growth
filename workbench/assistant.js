// Development examples only. These plans are tied to the exact comparison, not new questions.
function historical(){
    if(active()==='B'&&state.window==='weeks')return {
        question:'名单命中率下降，全队列 AP 也下降。',
        idea:'建议先检查模型性能变化的原因，对比新旧数据集的特征分布差异；查看两周内市场环境或用户行为是否有显著变化。还需补充新旧模型预测结果的具体指标对比（如AUC、准确率等），以及特征重要性分析。',
        plan:[['precision','<'],['ap','<=']], diff:'AP 的「不升」允许持平，原句要求严格下降。外部环境和新旧模型对照未提供。'}
    if(active()==='A'&&state.policy===1)return {
        question:'结转减少了入选人次，同时命中流失事件数没有减少。',
        plan:[['k','<='],['h','>=']],diff:'「入选人次不升」允许持平，原句要求严格减少。模型未指定覆盖损失上限。'}
    return null
}
function suggest(){
    const item=historical()
    if(!item)return `<p class="caption">此范围没有匹配的模型记录。下面按数据条件提供可核验指标。</p>`
    return `<details id="suggest"><summary>Qwen2.5-7B 历史建议 · 离线回放</summary>
        ${item.idea?`<p class="section">开放问题：命中率下降是否必须重训？</p><blockquote>${item.idea}</blockquote>`:''}
        <p class="section">拆句样例：${item.question}</p><p>模型条件：${item.plan.map(p=>check(...p).title).join(' 且 ')}</p>
        <div class="note gray">人工复核：${item.diff}</div>
        ${btn('保留模型条件并核验','model','text')}<br>${btn('按原句严格核验','strict','text')}</details>`
}
let contextOpen=false
document.addEventListener('toggle',e=>{
    if(e.target.id==='context'&&e.target.isConnected)contextOpen=e.target.open
},true)
function assistant(){
    const options=Object.entries(registry()).map(([k,v])=>`<option value="${k}">${v.label}</option>`).join('')
    return `<aside class="stack"><section class="box">
        <div class="spread"><h2>调查助手</h2><span class="tag">程序核验</span></div>
        ${reviewBox()}
        ${suggest()}
        <details id="context" ${contextOpen?'open':''}><summary>独立背景检查 · ${checks().length} 项</summary>
        <p class="caption">下方为独立的背景检查，不参与上面的合并判断。</p>
        ${checks().map((t,i)=>`<div class="check"><div class="spread"><b>${t.title}</b>
        <span class="state ${t.status==='反驳'?'bad':t.status==='支持'?'':'wait'}">${t.status}</span></div>
        <small>${t.proof}</small><div class="spread"><small>${t.origin}</small>${btn('移除','drop:'+i,'text')}</div></div>`).join('')}
        <div class="check"><h3>补充一个检查项</h3>
        <div class="row section"><select aria-label="检查指标" id="metric">${options}</select>
        <select aria-label="比较条件" id="op">${Object.entries(ops).map(([k,v])=>`<option value="${esc(k)}">${v}</option>`).join('')}</select>
        ${btn('核验','add')}</div></div>
        ${btn('恢复默认检查项','reset','text')}</details></section>
        <section class="box"><h2>保存调查结论</h2>
        <p class="caption">${esc(scope())}</p>
        <label>分析师批注<textarea id="memo" placeholder="补充业务背景或后续验证计划…">${esc(notes.get(ref())||'')}</textarea></label>
        <p class="small">批注单独保留，不参与统计判断。</p>
        <div class="spread section">${btn('加入报告','save','primary')}${btn('查看报告 →','page3','text')}</div></section></aside>`
}
function showDialog(title,html){
    $('panel').innerHTML=`<h2 id="dialogTitle">${title}</h2>${html}`
    $('modal').showModal()
}
function help(){
    showDialog('数据口径与分析方法',`<div class="note">${disclaimer}</div>
    <h3 class="section">三个观察范围</h3>
    <p>名单：每日固定前 10%，对比相邻两周。群体：某日全部到期事件与此前七日合并对比。策略：1 月 8 日至 2 月 28 日共 98,776 次到期，月初重置预算。</p>
    <h3 class="section">模型选择 · 52 天合并 AP</h3>
    ${table(['CatBoost 输入','AP','每日固定配额命中'],[['交易','0.5652','3,834'],['交易 + 听歌统计','0.6440','4,134'],['统计 + PCA','0.6487','4,179'],['统计 + MAE','0.6507¹','4,173 / 4,158 / 4,163']],1)}
    <p class="caption">¹ 三种子均值。统计版用于本次回放。MAE 未在固定配额命中上超过 PCA。另一个 T−14 整月排序实验不参与本页计算。</p>
    <h3 class="section">如何解读结果</h3>
    <p>AP 衡量整个队列的排序表现。Lift 为名单命中率与总体流失率之比，不能代表挽回提升。贡献分解描述变化，不推定外因。</p>
    <h3 class="section">助手能做什么</h3><p>输入判断后优先用规则拆句，未覆盖时可手选或离线导入模型候选。54 道自建合成题中，词典加程序与 7B 计划加程序均答对 34 题，14B 计划加程序答对 33 题。新一轮 30 个合成表述中，规则完整拆对 15 个、按需补充后 21 个。候选须经分析师复核；离线导入不验证模型身份，无在线推理。</p>`)
}
function notify(text){
    $('toast').textContent=text
    clearTimeout(notify.timer)
    notify.timer=setTimeout(()=>$('toast').textContent='',3000)
}
function nav(){
    return screens.map((t,i)=>btn(t+(i===3&&log.length?' · '+log.length:''),'page'+i,state.page===i?'on':'')).join('')
}
function render(top=false){
    $('nav').innerHTML=nav()
    $('main').innerHTML=[overview,diagnosis,strategy,reports][state.page]()
    if(top)window.scrollTo(0,0)
}
function addPairs(pairs,origin='人工选择'){
    contextOpen=true
    const target=selections.get(ref())
    for(const [key,op] of pairs){
        check(key,op)
        const old=target.findIndex(t=>t[0]===key)
        if(old<0)target.push([key,op,origin]);else target[old]=[key,op,origin]
    }
    render()
    notify('已按当前条件复算，保存的历史快照未更改')
}
function changeLimit(value){
    state.limit=value
}
document.addEventListener('input',e=>{
    if(e.target.id==='memo')notes.set(ref(),e.target.value)
    if(e.target.id==='limit'){
        changeLimit(e.target.value)
        const p=policyResult()
        $('constraint').innerHTML=`<b>当前目标：${p.verdict}</b><br>${p.delta}`
        document.querySelector('aside').outerHTML=assistant()
    }
})
document.addEventListener('change',e=>{
    if(['pct','gap','date'].includes(e.target.id)){
        state[e.target.id==='date'?'day':e.target.id]=Number(e.target.value)
        render()
    }
})
document.addEventListener('click',e=>{
    const act=e.target.closest('[data-act]')?.dataset.act
    if(!act)return
    if(['parse','sample','verify','request'].includes(act))return
    const i=Number(act.at(-1)), arg=act.split(':')[1]
    if(act==='help')return help()
    if(act.startsWith('page')){state.page=i;return render(true)}
    if(['B','C','A','six'].includes(act)){
        state.page=act==='A'?2:1
        if(act==='A'){state.policy=1;state.goal=0;state.limit='0.10';state.pct=10;state.gap=0}
        if(act==='C'){state.day=4;state.group=0;state.scene='C'}
        else if(act!=='A'){state.scene='B';state.window=act==='six'?'matched':'weeks'}
        return render(true)
    }
    if(act.startsWith('plot')){state.chart=i;$('chart').innerHTML=chart();return}
    if(act.startsWith('scene'))state.scene=i?'C':'B'
    if(act.startsWith('win'))state.window=i?'matched':'weeks'
    if(act.startsWith('group'))state.group=i
    if(act.startsWith('policy'))state.policy=i+1
    if(act.startsWith('goal'))state.goal=i
    if(act.startsWith('eps'))changeLimit(i?'0.10':'0.05')
    if(act==='add')return addPairs([[$('metric').value,$('op').value]])
    if(act.startsWith('probe:'))return addPairs([[arg,'>']])
    if(act.startsWith('drop:'))selections.get(ref()).splice(Number(arg),1)
    if(act==='reset')selections.delete(ref())
    if(act==='model'||act==='strict'){
        const p=historical().plan
        return act==='strict'?addPairs(p.map(([k,o])=>[k,o==='<='?'<':o]),'人工复核原句'):
            addPairs(p,'Qwen 历史建议 · 人工采用')
    }
    if(act==='save')return saveReport()
    if(act.startsWith('remove:'))log.splice(Number(arg),1)
    if(act==='export')return download('# 会员增长专题分析\n\n'+disclaimer+'\n\n'+log.map(markdown).join('\n\n---\n\n'),'review')
    if(act==='daily')return showDialog('统计模板 · 日报预览',`<pre>${esc(dailyText())}</pre>${btn('导出日报','dayexport','primary')}`)
    if(act==='dayexport')return download(dailyText(),'daily-'+db.cases[Number($('daily').value)].date)
    render()
})
$('run').textContent=`${db.run}　·　标签截止 ${db.through}`
render()
