// A review is separate from the general checklist; a counterexample refutes a conjunction.
const inquiries=new Map()
const candidateModel='Qwen/Qwen2.5-7B-Instruct', candidateRevision='a09a35458c702b33eeacc393d103063234e8bc28'
const phrase=()=>({A:'入选人次下降，命中次数不降',B:'总体流失率下降，名单命中率下降',C:'总体流失率下降，非自动续费组流失率上升'})[active()]
const inquiry=()=>inquiries.get(ref())||{}
function makeRequest(text){return Planner.request(db.run,ref(),active(),text)}
function reviewBox(){
    const {text,q,pairs,from,confirmed,hint}=inquiry(), demo=db.examples.find(e=>e.request.scope===ref())
    const title=active()==='A'?names[state.policy]+' 对比固定配额（不含下方独立频控）':scope()
    return `<div class="review"><b>核验一句业务判断</b><p class="small">${esc(title)}。限当前范围，逗号连接 1–3 项，全部成立才支持。</p>
    <textarea aria-label="待核验判断" id="claim" maxlength="160" rows="2">${esc(text??phrase())}</textarea>
    <div class="row">${btn('拆解判断','parse','primary')}${demo?btn('试用 Qwen 样例','sample','text'):''}</div>
    <div id="reviewPlan" aria-live="polite">
    ${hint?`<div class="note gray"><b>样例复核提示</b>　${esc(hint)}</div>`:''}
    ${q?`<p class="caption">${esc(from)} · 请核对指标和方向</p>`+q.parts.map((s,i)=>{
        const p=pairs[i],key=p?.[0],op=p?.[1]
        return `<div class="part"><small>${esc(s)} · ${inquiry().original&&JSON.stringify(inquiry().original[i])!==JSON.stringify(p)?'人工修订':q.base[i]?'规则':p?'模型候选':'待补充'}</small><div class="row">
        <select aria-label="第${i+1}项指标" id="term${i}"><option value="">选择指标</option>${Object.keys(q.metrics).map(k=>`<option value="${k}" ${key===k?'selected':''}>${esc(registry()[k].label)}</option>`).join('')}<option value="X" ${key==='X'?'selected':''}>缺少外部证据</option></select>
        <select aria-label="第${i+1}项方向" id="dir${i}" ${key==='X'?'disabled':''}><option value="">方向</option>${Object.entries(ops).map(([k,v])=>`<option value="${esc(k)}" ${op===k?'selected':''}>${v}</option>`).join('')}</select></div></div>`
    }).join('')+`<div class="section">${btn('确认条件并核验','verify','primary')}</div>
    ${q.base.includes(null)?`<details><summary>用离线模型补充缺项</summary><p class="small">仅导出判断原文、范围键与指标词表，不含会员数据。用 qwen_batch.py 生成候选，再在这里导入；也可以直接手选。</p>
    ${btn('下载请求 JSON','request','text')}<label class="small">导入候选 JSON<input type="file" id="candidate" accept=".json,application/json"></label></details>`:''}`:''}
    ${confirmed?`<div class="note gray verdict"><b>合并判断 · ${confirmed.verdict}</b>${confirmed.items.map(v=>`<p>${esc(v.title)}：${v.status}<br><small>${esc(v.proof)} · ${esc(v.origin)}</small></p>`).join('')}<small>点击下方「加入报告」保留原句与证据。</small></div>`:''}</div></div>`
}
function updateReview(data){
    inquiries.set(ref(),data)
    document.querySelector('.review').outerHTML=reviewBox()
}
function planQuestion(text,response,source){
    const q=makeRequest(text)
    let pairs=q.base,from=q.base.includes(null)?'规则未完全覆盖 · 手选或导入候选':'本地规则'
    if(response){
        const r=response.request
        if(response.model!==candidateModel||response.revision!==candidateRevision||!r||
           Object.keys(q).some(k=>JSON.stringify(r[k])!==JSON.stringify(q[k])))throw Error('原句、窗口、指标或版本不符，请重新导出请求。')
        if(!Array.isArray(response.pairs)||response.pairs.length!==q.parts.length)throw Error('候选数量不符')
        pairs=q.base.map((p,i)=>{
            const v=response.pairs[i]
            if(p&&JSON.stringify(p)!==JSON.stringify(v))throw Error('候选试图改写已识别条件')
            if(Array.isArray(v)&&v.length===2&&(v[0]==='?'||v[1]==='?'))return null
            if(!Planner.resolve({...q,parts:[q.parts[i]],base:[null]},[v]))throw Error('候选指标或方向无效')
            return v
        })
        from=source
    }
    updateReview({text:q.claim,q,pairs,from,hint:db.examples.includes(response)?response.review:''})
}
function verifyQuestion(){
    const {q,pairs,from}=inquiry()
    const selected=q.parts.map((_,i)=>{
        const key=$('term'+i).value
        return [key,key==='X'?'':$('dir'+i).value]
    })
    if(!Planner.resolve(q,selected,'plan'))throw Error('请逐项选定不同指标和方向。外部因素请选择缺少外部证据。')
    const facts=Object.fromEntries(Object.entries(registry()).map(([k,t])=>[k,[t.a,t.b]]))
    const verdict={R:'反驳',U:'证据不足',S:'支持'}[Planner.judge(selected,facts)]
    const items=selected.map(([k,o],i)=>{
        const origin=JSON.stringify((inquiry().original||pairs)[i])!==JSON.stringify([k,o])?'分析师修订':q.base[i]?'词典规则':from
        const v=k==='X'?{key:k,title:'外部主张',status:'证据不足',proof:'缺干预、外部事件或未来对照',origin}:check(k,o,origin)
        const old=(inquiry().original||pairs)[i]
        if(origin==='分析师修订'&&old)v.origin+='（原'+(q.base[i]?'规则':from)+'：'+(old[0]==='X'?'缺证':check(...old).title)+'）'
        return v
    })
    updateReview({...inquiry(),pairs:selected,from,original:inquiry().original||pairs,confirmed:{claim:q.claim,verdict,items}})
}
function requestFile(){
    const a=document.createElement('a')
    a.href=URL.createObjectURL(new Blob([JSON.stringify(inquiry().q)],{type:'application/json'}))
    a.download='request.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
document.addEventListener('input',e=>{
    if(e.target.id==='claim'){
        inquiries.set(ref(),{text:e.target.value})
        $('reviewPlan').replaceChildren()
    }
})
document.addEventListener('change',async e=>{
    const el=e.target
    if(el.id==='candidate'){
        const old=inquiry(),file=el.files[0]
        if(!file)return
        try{
            if(file.size>32768)throw Error('仅接受小于 32 KB 的单题候选')
            const candidate=JSON.parse(await file.text())
            if(old!==inquiry()||!el.isConnected)return
            if(!candidate||typeof candidate!=='object')throw Error('候选格式错误')
            planQuestion(old.text,candidate,'导入候选 · 自报 Qwen2.5-7B')
        }catch(err){el.value='';notify(err instanceof SyntaxError?'请导入合法 JSON':err.message)}
    }
    if(/^(term|dir)\d$/.test(el.id)){
        const draft=inquiry(),i=el.id.at(-1)
        $('dir'+i).disabled=$('term'+i).value==='X'
        if(draft.confirmed){delete draft.confirmed;document.querySelector('#reviewPlan .verdict')?.remove()}
    }
})
document.addEventListener('click',e=>{
    const a=e.target.closest('[data-act]')?.dataset.act
    try{
        if(a==='parse')planQuestion($('claim').value)
        if(a==='sample'){
            const example=db.examples.find(t=>t.request.scope===ref())
            planQuestion(example.request.claim,example,'Qwen2.5-7B 离线样例')
        }
        if(a==='verify')verifyQuestion()
        if(a==='request')requestFile()
    }catch(err){notify(err.message)}
})
function caseReport(r){
    if(!r.review)return ''
    const {claim,items,verdict}=r.review
    return `原句：${claim}\n合并判断：${verdict}\n`+items.map((v,i)=>`条件 ${i+1}：${v.title} · ${v.status}。${v.proof}（${v.origin}）[${r.key}/${v.key}]`).join('\n')
}

