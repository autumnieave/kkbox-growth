from pathlib import Path
import sys
root=Path(__file__).resolve().parent
import pandas as pd
import numpy as np
from html import escape

def render(folder):
    m=pd.read_csv(folder/'scores.csv');a=pd.read_csv(folder/'attribution.csv');s=pd.read_csv(folder/'shap.csv')
    assert len(m)==24 and not m.duplicated(['h','model']).any()
    assert m.groupby('h')[['n','k','events']].nunique().eq(1).all().all()
    assert np.allclose(m.recall,m.hits/m.events) and np.allclose(m.lift,m.hits*m.n/m.k/m.events)
    assert np.allclose(m.k,np.maximum(1,m.n//10))
    diff=sum(a.n1*a.rate1)/sum(a.n1)-sum(a.n0*a.rate0)/sum(a.n0)
    assert np.isclose(diff,(a.composition+a.within).sum())
    x=m[m.h==7].set_index('model');f=x.loc['full'];b=x.loc['stats']
    decision='符合离线替换条件，建议另选月份复验' if f.recall>b.recall and f.logloss<=b.logloss else '未达到替换条件，保留统计基线'
    title='演示数据，非真实结果' if folder.name=='demo' else 'KKBOX · 2017 年 2 月到期队列'
    def table(d):return d.to_html(index=False,border=0,float_format=lambda n:f'{n:.5f}')
    bars=''.join(f'<p>{escape(row.model)}　{row.recall:.2%}<i style="width:{row.recall*100:.4f}%"></i></p>' for row in x.reset_index().itertuples())
    html=f'''<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>body{{font:16px/1.7 system-ui;color:#183449;max-width:1080px;margin:auto;padding:4vw;background:#f5f8fa}}i{{display:block;background:#168477;height:9px;border-radius:4px}}table{{display:block;overflow:auto;border-collapse:collapse;background:white}}td,th{{padding:.6em;border-bottom:1px solid #dae6ea;text-align:right}}h2{{margin-top:2em}}b{{color:#08685a}}</style>
<h1>{title}</h1>会员预警分析 · 用户哈希抽样 1/16 · 非官方比赛标签
<h2>到期前 7 天，优先联系谁？</h2>候选 {int(f.n):,} 条，流失 {int(f.events):,} 条（{f.events/f.n:.2%}）。全月统一排序，取风险最高的 {int(f.k):,} 条，统计基线命中 {int(b.hits):,} 条，完整模型命中 {int(f.hits):,} 条（差额 {int(f.hits-b.hits):+} 条）。<b>{decision}</b>。
<p>建议方案的名单流失率为 {(f if f.recall>b.recall and f.logloss<=b.logloss else b).hits/f.k:.2%}。每条记录对应一次到期机会，同一会员可能出现多次。实际每日触达效果需要另行验证。</p>
<p>下图为流失覆盖率。lr / tx 为交易基线，stats 加行为统计，trend 加趋势，full 加 CUSUM，masked 移除自动续费与取消状态。</p>{bars}
<h2>提前量与名单质量</h2>各提前量候选不同。Lift 为相对随机抽取的风险浓度，并非实际挽回人数。AP 越大越好，Log Loss 和 Brier 越小越好。{table(m)}
<h2>后半月与前半月流失率差异</h2>总变化 {100*diff:+.3f} 个百分点；自动续费人群结构贡献 {100*a.composition.sum():+.3f}，组内贡献 {100*a.within.sum():+.3f}。{table(a)}
<h2>预测依据 · T−7</h2>平均绝对 SHAP（原始分数），不代表干预效果。{table(s[s.h==7].sort_values('mean_abs_shap',ascending=False))}</html>'''
    (folder/'report.html').write_text(html,encoding='utf8');print(title,decision)
if __name__=='__main__':render(root/'out'/sys.argv[1])
