from pathlib import Path
import sys,json,shutil,subprocess,tempfile,os
import numpy as np
import pandas as pd
import duckdb,lightgbm as lgb
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import average_precision_score,log_loss,brier_score_loss

def features(db):
    setup,tail=SQL.split('create temp table panel as')
    db.execute('set preserve_insertion_order=false')
    db.execute(setup)
    audit=db.sql('select split,h,quality,count(*) n from outcomes group by all order by all').df()
    print(audit,flush=True)
    bounds=db.sql('select min(d),max(d),count(distinct d) from activity').fetchall()[0]
    assert db.sql('select count(distinct d) from activity where d between (select min(cutoff)-29 from outcomes) and (select max(cutoff) from outcomes)').fetchall()[0][0]==db.sql('select max(cutoff)-min(cutoff)+30 from outcomes').fetchall()[0][0],bounds
    assert db.sql('select min(cutoff)-29,max(cutoff) from outcomes').fetchall()[0][0]>=bounds[0]
    assert db.sql('select max(cutoff) from outcomes').fetchall()[0][0]<=bounds[1]
    assert not (audit.quality=='short').any(), 'incomplete outcome period'
    parts=[]
    for key in '0123456789abcdef':
        batch=tail.replace("where quality='ok'",f"where quality='ok' and right(uid,1)='{key}'").replace('left join activity a',f"left join (select * from activity where right(uid,1)='{key}') a")
        db.execute('create temp table panel as'+batch)
        parts.append(db.sql('select * from features').df())
        db.execute('drop table features;drop table panel')
        print('bucket',key,len(parts[-1]),flush=True)
    df=pd.concat(parts,ignore_index=True).sort_values(['uid','t','h'])
    assert len(df)==audit.loc[audit.quality=='ok','n'].sum()
    assert not df.duplicated(['uid','t','h']).any()
    assert df[df.split=='train'].maturity.max()<df[df.split=='test'].cutoff.min()
    x=np.stack(df['seq']).astype(float)
    if 'extra' not in globals(): df.pop('seq')
    ref=x[:,:14].mean(1); shift=np.zeros(len(x)); peak=shift.copy()
    for v in x[:,14:].T:
        shift=np.maximum(0,shift+.9*ref-v);peak=np.maximum(peak,shift)
    df['cusum']=peak/(ref+1)
    return df,audit

def evaluate(y,p):
    k=max(1,len(y)//10); hit=int(y[np.argsort(-p,kind='stable')[:k]].sum())
    return dict(n=len(y),events=int(y.sum()),k=k,hits=hit,recall=hit/y.sum(),lift=hit/k/y.mean(),ap=average_precision_score(y,p),logloss=log_loss(y,p),brier=brier_score_loss(y,p))

def fit(df,out):
    basic='plan_days paid auto_flag cancelled tenure_days'.split()
    stats=basic+' minutes30 active30 songs30 completion'.split()
    trend=stats+' delta7 silent slope'.split(); full=trend+['cusum']
    rows=[];explain=[]
    for h in [7,1,14,30]:
        part=df[df.h==h];train=part[part.split=='train'];test=part[part.split=='test']
        y=test.y.to_numpy();assert len(np.unique(y))==train.y.nunique()==2
        for name,cols in [('lr',basic),('tx',basic),('stats',stats),('trend',trend),('full',full),('masked',[x for x in full if x not in ('auto_flag','cancelled')])]:
            model=make_pipeline(StandardScaler(),LogisticRegression(max_iter=500)) if name=='lr' else lgb.LGBMClassifier(n_estimators=100,num_leaves=15,learning_rate=.06,random_state=42,n_jobs=3,verbosity=-1,deterministic=True,force_col_wise=True)
            model.fit(train[cols],train.y)
            p=model.predict_proba(test[cols])[:,1]
            rows.append(dict(h=h,model=name,**evaluate(y,p)))
            if name=='full':
                a=model.booster_.predict(test[cols],pred_contrib=True,num_threads=3)
                assert np.allclose(1/(1+np.exp(-a.sum(1))),p)
                explain.extend(dict(h=h,feature=c,mean_abs_shap=s) for c,s in zip(cols,np.abs(a[:,:-1]).mean(0)))
    pd.DataFrame(explain).to_csv(out/'shap.csv',index=False)
    return pd.DataFrame(rows)

def attribution(df):
    s=df[(df.h==7)&(df.split=='test')].copy()
    s['late']=s.t.dt.day>14
    g=s.groupby(['late','auto_flag']).y.agg(['size','mean'])
    g['weight']=g['size']/g.groupby(level=0)['size'].transform('sum')
    a,b=g.loc[False],g.loc[True]
    assert a.index.equals(b.index)
    r=pd.DataFrame({'n0':a['size'],'n1':b['size'],'rate0':a['mean'],'rate1':b['mean'],'composition':(b.weight-a.weight)*(a['mean']+b['mean'])/2,'within':(b['mean']-a['mean'])*(a.weight+b.weight)/2})
    assert np.isclose(r.composition.sum()+r.within.sum(),s[s.late].y.mean()-s[~s.late].y.mean())
    return r.reset_index()

def run(out):
    out.mkdir(exist_ok=True,parents=True)
    db=duckdb.connect(config={'threads':3,'memory_limit':'6GB'})
    df,audit=features(db);db.close()
    audit.to_csv(out/'audit.csv',index=False)
    attribution(df).to_csv(out/'attribution.csv',index=False)
    metrics=fit(df,out);metrics.to_csv(out/'scores.csv',index=False)
    print(metrics[metrics.h==7].to_string(index=False),flush=True)
    if 'extra' in globals(): extra(df,out)

if __name__=='__main__' and '--demo' in sys.argv:
    from demo import make,ROOT
    SQL=(ROOT/'features.sql').read_text(encoding='utf-8-sig')
    make(ROOT/'data/demo');os.chdir(ROOT/'data/demo');run(ROOT/'out/demo')


def cloud():
    out=Path.cwd()
    with tempfile.TemporaryDirectory() as td:
        os.chdir(td)
        try:
            con=duckdb.connect(config={'threads':3,'memory_limit':'3GB'})
            for name in ['transactions','transactions_v2','user_logs']:
                z=next(Path('/kaggle/input').rglob(name+'.csv.7z'))
                target='user_logs.csv' if name=='user_logs' else 'transactions.csv'
                cond={'transactions':'true','transactions_v2':'transaction_date between 20170301 and 20170331','user_logs':'date between 20160501 and 20170228'}[name]
                with subprocess.Popen(['7z','x','-so',str(z)],stdout=subprocess.PIPE) as p,open(target,'ab') as dst:
                    header=p.stdout.readline()
                    if not dst.tell(): dst.write(header)
                    if name=='user_logs' and 'validate' in globals():
                        with open('transactions.csv','rb') as tx:
                            next(tx)
                            ids={line.split(b',',1)[0] for line in tx}
                        assert all(len(uid)==44 for uid in ids)
                        for i,line in enumerate(p.stdout,1):
                            if line.startswith(b'"'):
                                line=line.replace(b'"',b'')
                            if line[:44] in ids and b'20160501'<=line[45:53]<=b'20170228':
                                dst.write(line)
                            if i%25000000==0: print('logs',i,dst.tell(),flush=True)
                        assert p.wait()==0 and dst.tell()>len(header)
                        continue
                    i=0
                    while True:
                        chunk=p.stdout.read(96*1024**2)
                        if not chunk: break
                        with open('part.csv','wb') as f:
                            f.write(header);f.write(chunk)
                            if not chunk.endswith(b'\n'): f.write(p.stdout.readline())
                        con.execute(f"copy (select * from read_csv('part.csv',header=true,auto_detect=true) where {cond} and starts_with(md5(msno),'0')) to 'sample.csv' (format csv,header false)")
                        with open('sample.csv','rb') as f: shutil.copyfileobj(f,dst)
                        i+=1
                        if i%40==0: print(name,i,flush=True)
                    assert p.wait()==0
                    print(name,'bytes retained',dst.tell(),flush=True)
            con.close()
            run(out)
        finally:os.chdir(out)
if __name__=='__main__' and '--demo' not in sys.argv:cloud()
