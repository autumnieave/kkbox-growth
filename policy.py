import calendar
import numpy as np


def allocate(days, policy):
    history=[]
    balance=0
    for date,scores in days:
        quota=max(1,len(scores)//10)
        limit=min(len(scores),quota*2,quota+balance)
        threshold=float(np.quantile(np.concatenate(history),.90)) if history else None
        take=quota
        if policy!='fixed' and history:
            take=int(np.count_nonzero(scores>=threshold))
            if policy=='release':
                left=calendar.monthrange(date.year,date.month)[1]-date.day+1
                floor=quota+balance if left==1 else quota//2+(balance+left-1)//left
                take=max(take,floor)
        take=min(limit,take)
        balance+=quota-take
        history=(history+[scores])[-7:]
        yield date,quota,take,balance,threshold


def validate(out):
    from catboost import CatBoostClassifier
    db=duckdb.connect(config={'threads':3,'memory_limit':'6GB'})
    df,audit=features(db);db.close()
    train=df[df.split=='train']
    assert len(train)==270182
    cols='plan_days paid auto_flag cancelled tenure_days minutes30 active30 songs30 completion'.split()
    model=CatBoostClassifier(iterations=100,depth=5,learning_rate=.06,random_seed=42,thread_count=3,verbose=False,allow_writing_files=False)
    model.fit(train[cols],train.y)
    test=df[df.split=='test'].copy()
    test['prob']=model.predict_proba(test[cols])[:,1]
    # Minimal per-user export for calibration and value/cost policy study.
    test['value']=test['paid'].astype(float).clip(lower=0)
    test['cost']=1.0 + 0.5*(1-test['auto_flag'].astype(float))
    test[['t','uid','y','prob','value','cost']].rename(columns={'t':'date'}).to_csv(out/'user_scores_min.csv',index=False)
    test.groupby(['t','auto_flag']).y.agg(n='size',events='sum').reset_index().to_csv(out/'cohorts.csv',index=False)
    rows=[]
    for month,g in test.groupby(test.t.dt.month):
        by_day={t:d.sort_values('prob',ascending=False,kind='stable') for t,d in g.groupby('t')}
        days=[(t,d.prob.to_numpy()) for t,d in by_day.items()]
        for policy in ['fixed','bank','release']:
            for t,quota,k,balance,threshold in allocate(days,policy):
                d=by_day[t]
                rows.append(dict(date=t,policy=policy,quota=quota,k=k,balance=balance,threshold=threshold,n=len(d),events=d.y.sum(),hits=d.y.iloc[:k].sum()))
    pd.DataFrame(rows).to_csv(out/'replay.csv',index=False)
