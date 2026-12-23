from pathlib import Path
ROOT=Path(__file__).resolve().parent
import csv,hashlib,random,datetime as dt

def make(path):
    path.mkdir(parents=True,exist_ok=True)
    rng=random.Random(42)
    with (path/'transactions.csv').open('w',newline='') as ft,(path/'user_logs.csv').open('w',newline='') as fl:
        tx=csv.writer(ft); log=csv.writer(fl)
        tx.writerow('msno transaction_date membership_expire_date payment_plan_days actual_amount_paid is_auto_renew is_cancel payment_method_id plan_list_price'.split())
        log.writerow('msno date total_secs num_25 num_50 num_75 num_985 num_100 num_unq'.split())
        def date(d):return d.strftime('%Y%m%d')
        n=0
        for i in range(100000):
            u=f'demo{i}'
            if not hashlib.md5(u.encode()).hexdigest().startswith('0'):continue
            t=dt.date(2016,7,1)+dt.timedelta(days=n%150) if n<800 else dt.date(2017,2,1)+dt.timedelta(days=n%28)
            auto=n%3!=0; decline=rng.random()<.35
            tx.writerow([u,date(t-dt.timedelta(days=65)),date(t),65,149,int(auto),0,1,149])
            if rng.random()>.08+.3*decline+.15*(not auto):
                tx.writerow([u,date(t+dt.timedelta(days=3)),date(t+dt.timedelta(days=63)),60,149,int(auto),0,1,149])
            for k in range(60):
                v=rng.randint(1,25) if not decline or k>20 else rng.randint(0,5)
                log.writerow([u,date(t-dt.timedelta(days=k)),v*180,1,1,1,0,v,v])
            n+=1
            if n==1200: break
        for j in range(300): log.writerow([u,date(dt.date(2016,5,1)+dt.timedelta(days=j)),0,0,0,0,0,0,0])
        tx.writerow([u,20170331,20170501,31,149,1,0,1,149])
if __name__=='__main__':make(ROOT/'data/demo')

