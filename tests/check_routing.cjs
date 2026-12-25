// Run with Node: replay saved Qwen options. No inference or external dependencies.
const Planner=require('../workbench/planner.js')
const dataset=require('./desk_cases.json')
const assert=require('node:assert/strict')
const metrics={}
for(const method of ['rule','direct','plan','hybrid']){
    let correct=0,groups=0,falseClaim=0,missed=0,misrefuted=0,invalid=0,plans=0,calls=0,total=0
    for(const row of dataset){
        const q=Planner.request('test',row.scene,row.scene,row.text)
        const plan=Planner.resolve(q,row.proposal,method)
        if(method!=='direct'&&JSON.stringify(plan)===JSON.stringify(row.expected))plans++
        if(method==='direct')calls+=row.cases.length
        if(method==='plan'||method==='hybrid')row.calls.forEach((n,i)=>{if(method==='plan'||!q.base[i])calls+=n})
        let complete=true
        for(const {facts,answer,direct} of row.cases){
            total++
            assert.equal(Planner.judge(row.expected,facts),answer)
            const pred=method==='direct'?direct:Planner.judge(plan,facts)
            if(pred===answer)correct++;else complete=false
            if(pred==='!')invalid++
            if(answer==='U'&&['S','R'].includes(pred))falseClaim++
            if(answer==='R'&&pred!=='R')missed++
            if(answer!=='R'&&pred==='R')misrefuted++
        }
        if(row.cases.length===4&&complete)groups++
    }
    assert.equal(total,102)
    metrics[method]={correct,groups,plans:method==='direct'?null:plans,falseClaim,missed,misrefuted,invalid,calls}
}
console.table(metrics)
assert.deepEqual(Object.values(metrics).map(x=>Object.values(x)),[
    [51,12,15,0,24,0,51,0],[42,0,null,6,31,13,0,102],
    [58,9,8,1,19,3,34,99],[86,18,21,0,6,0,13,38]])
