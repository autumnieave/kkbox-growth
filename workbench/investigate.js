const dimensions={silent:'沉默至少 7 天',listening:'近七天听歌时长下降',plan:'28–31 天套餐',cancelled:'取消标记为 1'}
function listView(){
    const [a,b]=db[state.window],effects=db[state.window+'Effects']
    const rows=[['总体流失率','rate','population'],['名单命中率','precision','selected'],['流失覆盖率','recall'],['风险集中度 Lift','lift'],['全队列 AP','ap']]
    function field(w,k,source){
        if(source)return fraction(sum(w[source]))
        if(k==='recall')return fraction([w.e,w.h])
        return k==='lift'?w.lift.toFixed(2)+' 倍':w.ap.toFixed(4)
    }
    return `<section class="box"><div class="spread"><h2>先核对名单与总体</h2>${tabs(['完整两周','各取前六天'],state.window==='weeks'?0:1,'win')}</div>
    <p class="caption">${scope()}</p>
    ${table(['指标','前期','后期','变化'],rows.map(([label,k,s])=>[label,field(a,k,s),field(b,k,s),k==='ap'||k==='lift'?sign(b[k]-a[k],k==='ap'?4:2):pp(100*(b[k]-a[k]))]),1)}
    <div class="note">两周各去掉最后一个星期二（2 月 21 日、28 日），命中率降幅从 16.68 缩小至 3.53 个百分点，AP 仍然下降。这是事后敏感性检查，不能据此确认月末效应。</div></section>
    <section class="box"><h2>命中率下降了多少，变化集中在哪？</h2>
    <p class="caption">视角一　/　命中率 = 总体流失率 × Lift</p>
    ${bar(['总体风险变化','Lift 变化'],effects.product)}
    <p class="caption">视角二　/　按入选名单中的续费状态拆解</p>
    ${bar(['名单结构','非自动组内','自动组内'],effects.group)}
    <p class="small">两种分解各自还原同一变化，不能跨视角相加。条长仅在各自视角内可比。</p>
    <details><summary>核对分解公式及使用边界</summary><p>对两因子乘积，用一个因子的两期均值乘另一个因子的变化。名单分组用占比 × 组内命中率分组求和。Lift 来自同一组计数，贡献是恒等式拆分，不能解释因果。用未舍入数值计算。</p></details></section>
    <section class="box"><h2>名单变化与组内排序</h2>
    ${table(['群体','前期命中 / 入选','后期命中 / 入选','全组 AP 变化'],groups.map((t,i)=>[t,fraction(a.selected[i]),fraction(b.selected[i]),`${a.segment_ap[i].toFixed(4)} → ${b.segment_ap[i].toFixed(4)}`]))}
    <p class="caption">AP 在各组全部到期事件上计算，受流失比例影响。名单行为分桶缺少入选标记，不能用全体分桶替代。</p></section>`
}
function groupView(){
    const c=db.cases[state.day],g=state.group
    return `<section class="box"><div class="spread"><h2>总体变化与续费群体</h2>
    <label>到期日 <select id="date">${db.cases.map((v,i)=>`<option value="${i}" ${i===state.day?'selected':''}>${v.date}</option>`).join('')}</select></label></div>
    <p class="caption">基线：${c.start} 至 ${c.end} 合并计数。选择任一成熟到期日查看当日流失率。</p>
    ${table(['到期群体','基期流失 / 到期','当日流失 / 到期','变化'],[...groups,'总体'].map((t,i)=>{
        const [a,b]=[c.base,c.current].map(v=>i===2?sum(v):v[i])
        return [t,fraction(a),fraction(b),pp(100*(rate(b)-rate(a)),3)]
    }),g)}
    <h3 class="section">流失率贡献分解</h3>${bar(['会员结构','非自动组内','自动组内'],c.effects)}
    <div class="note">结构贡献 ${pp(c.effects[0],3)}，组内合计 ${pp(c.effects[1]+c.effects[2],3)}。${c.effects[0]*(c.effects[1]+c.effects[2])<0?'两个方向互相抵消，需分别查看。':'分别检查占比和组内流失率变化。'}</div></section>
    <section class="box"><div class="spread"><h2>到期前 7 天的行为快照</h2>${tabs(groups,g,'group')}</div>
    ${table(['独立切面','基期流失 / 到期','当日流失 / 到期','核验'],Object.entries(dimensions).map(([k,l])=>{
        const [a,b]=c.probes[g][k]
        return [l,fraction(a),fraction(b),btn('比较','probe:'+k,'text')]
    }))}
    <p class="caption">听歌下降比较最近七天与此前七天。每个切面与该组单独对账，成员可能重叠，不可相加。无样本不等于零流失；小分母波动较大。</p></section>`
}
function diagnosis(){
    const isList=state.scene==='B'
    return header(isList?'名单命中率下降，模型失效了吗？':'总体变化掩盖了群体风险吗？','T−7 模拟选取　/　到期后 30 天确认标签',
        tabs(['名单表现','群体异动'],isList?0:1,'scene'))+
        `<div class="columns"><div class="stack">${isList?listView():groupView()}</div>${assistant()}</div>`
}

// Available checks depend on the active population. Never reuse a cohort across scopes.
function registry(){
    const s=active(), tools={}
    const put=(id,label,method,a,b,unit='rate')=>{tools[id]={label,method,a,b,unit}}
    if(s==='B'){
        const [a,b]=db[state.window]
        put('risk','总体流失率','队列对照 · 全部到期',a.rate,b.rate)
        put('precision','名单命中率','名单命中 / 入选',a.precision,b.precision)
        put('recall','流失覆盖率','命中 / 全部流失',a.recall,b.recall)
        put('lift','Lift','命中率 / 总体流失率',a.lift,b.lift,'number')
        put('ap','全队列 AP','全部到期事件风险排序',a.ap,b.ap,'number')
        groups.forEach((label,i)=>put('ap'+i,label+'组 AP','仅该组全体到期事件',a.segment_ap[i],b.segment_ap[i],'number'))
        put('train','重训后表现','缺同一未训练队列、同一预算的新旧模型结果',null,null)
    }else if(s==='C'){
        const c=db.cases[state.day]
        put('all','总体流失率','当日对比前七日合并',rate(sum(c.base)),rate(sum(c.current)))
        groups.forEach((label,i)=>put('g'+i,label+'组流失率','分组流失 / 分组到期',rate(c.base[i]),rate(c.current[i])))
        for(const [k,l] of Object.entries(dimensions)){
            const [a,b]=c.probes[state.group][k]
            put(k,groups[state.group]+' · '+l+'流失率','行为分桶 · '+fraction(a)+' → '+fraction(b),rate(a),rate(b))
        }
    }else{
        const [[k,h],[m,j]]= [db.policies[0], db.policies[state.policy]]
        put('k','入选人次','每日入选人次求和',k,m,'count')
        put('h','命中次数','成熟标签回接',h,j,'count')
        put('v','流失覆盖率','分母为 5,545 次流失',h/5545,j/5545)
        put('p','名单命中率','命中 / 入选',h/k,j/m)
        put('effect','实际续费增量','缺少真实触达、随机分流与续费结果',null,null)
    }
    return tools
}
const ops={'<':'下降','<=':'不升','>':'上升','>=':'不降','=':'不变'}
function check(key,op,origin='预置条件'){
    const tool=registry()[key]
    if(!tool||!Object.hasOwn(ops,op))throw Error('当前范围不支持此检查')
    const {label,method,a,b,unit}=tool
    const present=Number.isFinite(a)&&Number.isFinite(b)
    const pass={'<':b<a,'<=':b<=a,'>':b>a,'>=':b>=a,'=':b===a}[op]
    const show=v=>unit==='rate'?pct(v):unit==='count'?fmt(v):v.toFixed(4)
    return {key,op,origin,title:label+ops[op],status:present?(pass?'支持':'反驳'):'证据不足',
        proof:method+(present?`：${show(a)} → ${show(b)}`:method.startsWith('缺')?'':' · 缺少有效分母')}
}
function defaults(){
    if(active()==='B')return [['risk','<'],['ap','<'],['ap0','<'],['train','>']]
    if(active()==='A')return [['k','<'],['h','>='],['effect','>']]
    return [['all','<'],['g'+state.group,'<']]
}
function checks(){
    if(!selections.has(ref()))selections.set(ref(),defaults())
    return selections.get(ref()).map(pair=>check(...pair))
}
