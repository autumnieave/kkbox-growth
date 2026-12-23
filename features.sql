create temp table states as
with raw as (
 select distinct md5(msno) uid,strptime(transaction_date::varchar,'%Y%m%d')::date d,
 strptime(membership_expire_date::varchar,'%Y%m%d')::date t,
 payment_plan_days plan_days,actual_amount_paid paid,is_auto_renew auto_flag,is_cancel cancelled,payment_method_id,plan_list_price
 from read_csv('transactions.csv',header=true) where starts_with(md5(msno),'0')
), daily as (
 select uid,d,count(*) versions,min(t) t,min(plan_days) plan_days,min(paid) paid,min(auto_flag) auto_flag,min(cancelled) cancelled from raw group by uid,d
)
select *,lead(d,1,date '2100-01-01') over(partition by uid order by d) next_d from daily;
create temp table candidates as
select s.*,h,t-h cutoff,t+30 maturity,case when t<date '2017-01-01' then 'train' else 'test' end split
from states s cross join (values(1),(7),(14),(30)) as leads(h)
where versions=1 and t-h>=d and t-h<next_d and
(t between date '2016-07-01' and date '2016-11-30' or t between date '2017-02-01' and date '2017-02-28');
create temp table outcomes as
select c.*,case when maturity>(select max(d) from states) then 'short' when o.versions<>1 then 'ambiguous' else 'ok' end quality,
(o.t<=c.t)::int y from candidates c join states o on c.uid=o.uid and maturity>=o.d and maturity<o.next_d;
create temp table activity as
select md5(msno) uid,strptime(date::varchar,'%Y%m%d')::date d,
 sum(greatest(total_secs,0))/60 mins,sum(num_100) finished,sum(num_25+num_50+num_75+num_985+num_100) plays,sum(num_unq) songs
from read_csv('user_logs.csv',header=true) where starts_with(md5(msno),'0') group by 1,2;
create temp table panel as
select o.uid,t,h,split,cutoff,maturity,y,plan_days,paid,auto_flag,cancelled,cutoff-o.d tenure_days,
 k,coalesce(mins,0) mins,coalesce(finished,0) finished,coalesce(plays,0) plays,coalesce(songs,0) songs
from (select * from outcomes where quality='ok') o cross join range(30) days(k)
left join activity a on o.uid=a.uid and a.d=cutoff-k::int;
create temp table features as
select uid,t,h,split,cutoff,maturity,y,plan_days,paid,auto_flag,cancelled,tenure_days,
 sum(mins) minutes30,sum((mins>0)::int) active30,sum(songs) songs30,sum(finished)/greatest(sum(plays),1) completion,
 sum(case when k<7 then mins when k<14 then -mins else 0 end)/7 delta7,
 coalesce(min(k) filter(mins>0),30) silent,regr_slope(mins,-k) slope,
 list(mins order by k desc) seq
from panel group by all;
