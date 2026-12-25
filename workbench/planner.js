// Shared by the offline desk and the locked replay. No scores or labels at planning time.
const Planner=(()=>{
    const labels={A:{k:'入选人次',h:'命中流失事件次数',p:'名单命中率',v:'流失覆盖率'},
        B:{precision:'名单命中率',recall:'流失覆盖率',risk:'总体流失率',lift:'风险集中度 Lift',ap:'全队列 AP',ap0:'非自动续费组 AP',ap1:'自动续费组 AP'},
        C:{all:'总体流失率',g0:'非自动续费组流失率',g1:'自动续费组流失率',silent:'所选组沉默至少七天群体流失率',listening:'所选组听歌时长下降群体流失率',plan:'所选组月套餐群体流失率',cancelled:'所选组有取消标记群体流失率'}}
    const directions={'<':'下降|减少|降低|下滑|缩小|变少|回落|更低','>':'提高|上升|增加|增多|增长|提升|扩大|变多|更高',
        '=':'持平|相同|不变|一致|一样','>=':'没有减少|未减少|未降|不减少|不下降|没有下降|未下滑|不减|不降','<=':'没有增加|未增加|不增加|没有上升|不升|未升|不上升'}
    const common={p:'名单命中率|命中率',v:'流失覆盖率|覆盖率',g:'总体流失率|整体流失率|全体流失率|全体到期事件流失率'}
    const names={A:{k:'入选人次|入选量|名单规模|计划触达量|入选人数|名单人数|入选数',h:'命中次数|命中数|命中事件数|命中流失事件数|识别出的流失次数',p:common.p,v:common.v},
        B:{precision:common.p,recall:common.v,risk:common.g,lift:'Lift|风险集中度',ap:'全队列AP|AP|平均精确率',ap0:'非自动续费组AP|非自动组AP',ap1:'自动续费组AP|自动组AP'},
        C:{all:common.g,g0:'非自动续费组流失率|非自动组流失率|手动续费组流失率|非自动续费会员流失率',g1:'自动续费组流失率|自动组流失率|自动续费会员流失率',silent:'沉默组流失率',listening:'听歌时长下降组流失率',plan:'月套餐组流失率',cancelled:'取消标记组流失率'}}
    function parse(scene,text){
        const t=text.replace(/\s/g,'')
        if(/导致|造成|因果|因为|归因于|未来|下个月|挽回|实际续费增量|一定能|保证|重训后/.test(t))return ['X','']
        for(const [k,metric] of Object.entries(names[scene]))for(const [op,d] of Object.entries(directions)){
            if(new RegExp(`^(?:${metric})(?:也|却|仍|反而|有所|则)?(?:${d})了?$`,'i').test(t))return [k,op]
        }
        return null
    }
    function request(run,scope,scene,claim){
        claim=claim.trim()
        const parts=claim.replace(/[。？！?!]+$/,'').split(/[，,；;]?\s*(?:同时|并且|而且|且|但是|但|以及)|[，,；;]/).map(s=>s.trim())
        if(!claim||claim.length>160||parts.length>3||parts.some(s=>!s)||/[\r\n]|或者|或是|还是|[0-9%]|百分点|昨天|去年|上月|跨月|为什么|怎么办|是否需要|一定要/.test(claim))throw Error('限当前范围内 1–3 项方向判断。请拆开复杂问题，阈值请在策略页单独设置。')
        return {run,scope,scene,claim,parts,metrics:labels[scene],base:parts.map(p=>parse(scene,p))}
    }
    function resolve(q,answer,mode='hybrid'){
        if(answer&&(!Array.isArray(answer)||answer.length!==q.parts.length))throw Error('候选与原句长度不符')
        const pairs=q.base.map((v,i)=>mode==='rule'?v:mode==='plan'?answer?.[i]:v??answer?.[i])
        const seen=new Set()
        for(const row of pairs){
            if(!Array.isArray(row)||row.length!==2)return null
            const [k,op]=row
            if(typeof k!=='string'||typeof op!=='string'||seen.has(k)||(k==='X'?op!=='':!Object.hasOwn(q.metrics,k)||!Object.hasOwn(directions,op)))return null
            seen.add(k)
        }
        return pairs
    }
    function judge(pairs,facts){
        if(!pairs)return '!'
        const verdicts=pairs.map(([k,op])=>{
            const [a,b]=facts[k]||[]
            if(k==='X'||!Number.isFinite(a)||!Number.isFinite(b))return 'U'
            return ({'<':b<a,'>':b>a,'=':b===a,'>=':b>=a,'<=':b<=a})[op]?'S':'R'
        })
        return verdicts.includes('R')?'R':verdicts.includes('U')?'U':'S'
    }
    return {request,resolve,judge}
})()
if(typeof module!=='undefined')module.exports=Planner

