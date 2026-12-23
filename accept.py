from pathlib import Path
import sys
import numpy as np
import pandas as pd
from report import render

def check(folder):
    render(folder)
    scores=pd.read_csv(folder/'scores.csv');audit=pd.read_csv(folder/'audit.csv')
    valid=audit.query("split=='test' and quality=='ok'").set_index('h').n
    assert set(scores.h)=={1,7,14,30}
    for h,sub in scores.groupby('h'):
        assert sub.n.eq(valid[h]).all()
        assert set(sub.model)=={'lr','tx','stats','trend','full','masked'}
        assert (sub.hits<=sub.events).all() and (sub.hits<=sub.k).all()
    assert (scores[['ap','recall','brier']].ge(0)&scores[['ap','recall','brier']].le(1)).all().all()
    if not (folder/'extra.csv').exists():return
    e=pd.read_csv(folder/'extra.csv')
    assert e.n.eq(4096).all() and e.events.nunique()==1 and e.k.eq(409).all()
    assert not e.duplicated(['model','train_n']).any()
    assert np.allclose(e.hits/e.events,e.recall)
    assert np.allclose(e.hits*e.n/(e.events*e.k),e.lift)
    base=e.query("model=='lgb'").set_index('train_n')
    assert set(base.index)=={1000,5000,10000}
    for k in ['ap','logloss','recall']:
        e['delta_'+k]=e[k]-e.train_n.map(base[k])
    e['passes']=(e.delta_ap>0)&(e.delta_logloss<=0)
    e.to_csv(folder/'comparison.csv',index=False)
    path=folder/'report.html'
    text=path.read_text(encoding='utf8').split('</html>')[0]
    text+='<h2>独立小样本对照</h2>提前 7 天，各时间段每人仅首次到期。测试 4096 人，按训练规模与同档 LightGBM 比较。不同于上面的全队列；耗时不含 PCA、GRU 的表征训练。'
    if 'tabicl' not in set(e.model):text+='<p>TabICL 无有效结果，未计入比较。</p>'
    text+=e[['model','train_n','hits','ap','logloss','recall','delta_ap','delta_logloss','passes']].sort_values(['train_n','model']).to_html(index=False,float_format=lambda n:f'{n:.5f}')
    path.write_text(text+'</html>',encoding='utf8')
    print(e[['model','train_n','ap','logloss','recall','passes']].round(5).to_string(index=False))
if __name__=='__main__':check(Path(__file__).resolve().parent/'out'/sys.argv[1])
