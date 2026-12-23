import json,time,math
from pathlib import Path

def facts(pair):
    a,b=pair['auto0'],pair['auto1']
    def stats(i):
        n=a[i]+b[i]
        return a[i]/n,a[i+1]/a[i],b[i+1]/b[i],(a[i+1]+b[i+1])/n
    p,x,y,r=stats(0); q,u,v,s=stats(2)
    c=round(50*(q-p)*(x+u-y-v),3)
    w=round(50*((p+q)*(u-x)+(2-p-q)*(v-y)),3)
    return dict(delta=round(100*(s-r),3),mix=c,within=w,driver='tie' if abs(c)==abs(w) else 'mix' if abs(c)>abs(w) else 'within')

def check(text,gold):
    def unique(items):
        obj=dict(items)
        if len(obj)!=len(items): raise ValueError
        return obj
    try: d=json.loads(text,object_pairs_hook=unique)
    except ValueError: d={}
    if not isinstance(d,dict): d={}
    bad=[k for k,v in gold.items() if not (d.get(k)==v and type(d[k])!=bool)]
    return bad+sorted(d.keys()-gold.keys()),len(d),len(gold)-len(bad),int('driver' not in bad)

def prompt(i,date,pair,mode):
    q=['解释当日流失率异动','拆解流失率变化','分析流失率波动'][i%3]
    g=facts(pair)
    labels=['总变化','结构贡献','组内贡献']
    vals=[g[k] for k in ('delta','mix','within')]
    table='；'.join(f'{l}={v}' for l,v in zip(labels,vals))
    if mode=='direct': table+='；分组计数(前期人数,前期流失,当日人数,当日流失)'+json.dumps(pair)
    if mode=='bound': table=json.dumps(dict(zip(['delta','mix','within'],vals)))
    return f'{date} {q}，对比前七日合并，单位百分点。统计结果：{table}。只输出一个JSON对象，不要代码围栏。delta总变化、mix结构贡献、within组内贡献原样填数值，保留正负号；driver字符串取mix或within中绝对值更大者的键名，相等填tie。仅这四个字段。'

def run(rows,generate):
    dates=sorted(rows); logs=[]
    for mode in ['direct','tool','bound','retry']:
        jobs={}
        for i,d in enumerate(dates):
            p=prompt(i,d,rows[d],mode if mode!='retry' else 'bound')
            if mode=='retry':
                last=logs[-len(dates)+i]; errors=check(last['text'],facts(rows[d]))[0]
                if not errors: continue
                p+=' 上次回答：'+last['text']+'。检查未通过的字段：'+','.join(errors)+'。核对数值、符号和绝对值，重新输出完整JSON。'
            jobs[d]=p
        t=time.monotonic(); outputs=dict(zip(jobs,generate(list(jobs.values())),strict=True))
        elapsed=time.monotonic()-t
        prev=logs[-len(dates):]
        for i,d in enumerate(dates):
            text,tokens=outputs[d] if d in outputs else (prev[i]['text'],0)
            logs.append(dict(date=d,mode=mode,text=text,tokens=tokens,seconds_total=elapsed))
        print(mode,len(jobs),elapsed,flush=True)
        Path('runs.json').write_text(json.dumps(logs))


def publish(pair, draft, retry=None):
    """Keep the source explicit so fallback is never scored as model success."""
    gold = facts(pair)
    for source, text in [('first', draft), ('retry', retry)]:
        if text is not None and not check(text, gold)[0]:
            return source, json.loads(text)
    return 'rule', gold


if __name__ == '__main__':
    sample = {'auto0': [100, 40, 150, 60], 'auto1': [100, 10, 50, 5]}
    print(prompt(0, 'demo', sample, 'bound'))
    wrong = '{"delta":7.5,"mix":7.5,"within":0,"driver":"within"}'
    print('invalid fields:', check(wrong, facts(sample))[0])
    print('published:', publish(sample, wrong))
