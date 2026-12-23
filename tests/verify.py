from pathlib import Path
import sys,os,tempfile,hashlib,csv
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root),str(root/'.deps')]
import pipeline as p
from demo import make
import numpy as np
p.SQL=(root/'features.sql').read_text(encoding='utf-8-sig')

def snapshot():
    db=p.duckdb.connect(config={'threads':2})
    df,a=p.features(db);db.close()
    return df[(df.uid==uid)&(df.h==7)].iloc[0],a

from contextlib import chdir
with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
    os.chdir(tmp); make(Path(tmp))
    with open('transactions.csv') as f:
        row=next(r for r in csv.reader(f) if r[2]=='20170228' and r[3]=='65')
    uid=hashlib.md5(row[0].encode()).hexdigest()
    before,_=snapshot()
    with open('user_logs.csv','a',newline='') as f:csv.writer(f).writerow([row[0],20170222,9999999,1,1,1,1,1,1])
    with open('transactions.csv','a',newline='') as f:csv.writer(f).writerow([row[0],20170330,20170430,31,999,1,0,1,149])
    after,_=snapshot()
    assert before.drop('y').equals(after.drop('y')) and after.y==0
    with open('transactions.csv','a',newline='') as f:csv.writer(f).writerow([row[0],20170330,20170228,31,999,1,1,1,149])
    db=p.duckdb.connect();db.execute(p.SQL)
    assert db.execute('select quality from outcomes where uid=? and h=7',[uid]).fetchall()==[('ambiguous',)]
    db.close();os.chdir(root)
metrics=p.evaluate(np.array([1,0,0,0,1,0,0,0,0,0]),np.full(10,.2))
assert metrics['hits']==1 and metrics['recall']==.5 and metrics['lift']==5
s=p.pd.DataFrame({'t':p.pd.to_datetime(['2017-02-01']*5+['2017-02-20']*5),'h':7,'split':'test','auto_flag':[0,0,0,0,1,0,0,1,1,1],'y':[1,1,0,0,0,1,1,1,0,0]})
r=p.attribution(s)
assert np.isclose(r.composition.sum(),-7/30) and np.isclose(r.within.sum(),13/30)
print('PASS cutoff, maturity, ambiguous dates, tie ranking, exact attribution')

