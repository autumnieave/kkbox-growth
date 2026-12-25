"""Offline constrained commentary. Only verified clause identifiers may be rendered."""
import hashlib
import json


def request(item):
    x = item['explanation']
    if not x or not x['net']:
        return None
    scores = [x[k]*x['net'] for k in ('target','rest','mix')]
    if scores.count(max(scores)) != 1 or not x['target']:
        return None
    prompt = (f"续费组流失率净变化 {x['net']:+.6f} 个百分点。目标群体自身贡献 {x['target']:+.6f}，"
              f"其余群体自身贡献 {x['rest']:+.6f}，构成贡献 {x['mix']:+.6f}。"
              "给运营选择解读和核验建议。第一位：目标自身与净变化同向选A，反向选B。"
              "第二位：选择与净变化同向且绝对值最大的贡献对应的核验项，"
              "T目标群体流失率，R其余群体流失率，M目标群体占比。只输出两个大写字母。")
    payload = [prompt, *[item[k] for k in ('evidence_id','group','dimension','base','day')]]
    key = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    return key, prompt, ('A' if scores[0]>0 else 'B')+'TRM'[scores.index(max(scores))]


def advice(item, cache):
    req = request(item)
    if not req:
        return None
    key, _, expected = req
    answer = cache.get(key)
    verified = answer == expected
    code = answer if verified else expected
    source = ('Qwen2.5-7B 离线选句 · 已核验' if verified else
              '统计规则 · 模型未通过核验' if key in cache else '统计规则')
    note = {'A':'目标群体的风险变化与本组走势一致，但仍需比较各项贡献大小。',
            'B':'目标群体的风险变化抵消了部分波动，不能将本组走势归因于该群体。'}
    action = {'T':'优先复查目标群体。逐日对照流失与到期次数，判断变化是否集中在某一天。',
              'R':'优先复查其余会员。单独比较这部分会员的流失率，避免只关注所选人群。',
              'M':'优先复查会员构成。对比两期目标群体的到期占比，避免把结构变化误读为风险变化。'}
    return dict(source=source, text=note[code[0]]+action[code[1]])
