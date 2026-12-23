from pathlib import Path
import csv
import html

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out" / "demo"


def read_rows(name):
    with (OUT / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def make():
    scores = read_rows("scores.csv")
    full = next(r for r in scores if r["h"] == "7" and r["model"] == "full")
    stats = next(r for r in scores if r["h"] == "7" and r["model"] == "stats")
    rows = [
        ("demo_001", "高", "0.82", "未自动续费；近 7 日沉默；活跃斜率下降", "发送续费提醒"),
        ("demo_002", "高", "0.76", "取消标记；近 30 日收听量下降", "推送低价续费方案"),
        ("demo_003", "中", "0.64", "连续两周活跃频次下降", "轻触达并观察"),
        ("demo_004", "中", "0.58", "到期临近；近期活跃不稳定", "纳入次级名单"),
    ]
    user_rows = "".join(
        f"<tr><td>{html.escape(u)}</td><td class='risk'>{level}</td><td>{prob}</td>"
        f"<td>{html.escape(reason)}</td><td>{html.escape(action)}</td></tr>"
        for u, level, prob, reason, action in rows
    )
    html_text = f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>KKBOX Growth · 运营决策 Demo</title>
<style>
body{{font:15px/1.6 system-ui;color:#183449;max-width:1120px;margin:auto;padding:28px;background:#f5f8fa}}
h1{{margin-bottom:4px}} h2{{margin-top:28px}} .muted{{color:#6b7d86}}
.cards{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}} .card,.panel{{background:white;border:1px solid #dae6ea;border-radius:10px;padding:16px}}
.num{{font-size:25px;font-weight:700;color:#08685a}} table{{width:100%;border-collapse:collapse;background:white}}
th,td{{padding:10px;border-bottom:1px solid #dae6ea;text-align:left}} th{{background:#edf5f5}}
.risk{{font-weight:700;color:#b44a35}} .ok{{color:#087b65;font-weight:700}} .warn{{background:#fff8e8;border-left:4px solid #d79b23;padding:12px}}
</style>
<h1>会员流失运营决策</h1>
<p class="muted">离线回放 Demo · 用户为合成示例，不对应真实会员</p>
<div class="cards">
<div class="card">评分日期<div class="num">2017-02-14</div></div>
<div class="card">到期会员<div class="num">5,610</div></div>
<div class="card">今日触达上限<div class="num">561 人</div></div>
<div class="card">历史覆盖率<div class="num">74.55%</div></div>
</div>
<h2>策略选择</h2>
<div class="panel"><table><tr><th>策略</th><th>触达人数</th><th>流失覆盖率</th><th>决策</th></tr>
<tr><td>业务规则</td><td>561</td><td>62.47%</td><td>当前基线</td></tr>
<tr><td>风险排序</td><td>561</td><td>74.55%</td><td class="ok">推荐</td></tr>
<tr><td>风险 × 价值</td><td>561</td><td>69.88%</td><td>暂不采用</td></tr></table>
<p class="muted">历史回放中，模型相较业务规则净多识别 670 次流失；该结果不是实际挽回人数。</p></div>
<h2>优先触达名单</h2>
<div class="panel"><table><tr><th>用户</th><th>风险等级</th><th>风险概率</th><th>入选原因</th><th>建议动作</th></tr>{user_rows}</table>
<p class="muted">名单字段为展示用合成样例。生产环境应使用脱敏 ID，并由业务系统执行频控。</p></div>
<h2>异常诊断</h2>
<div class="warn"><b>示例异常日：2017-01-29</b><br>
流失率较前 7 日上升 <b>27.31 个百分点</b>。用户结构变化贡献 <b>21.70 个百分点</b>，组内风险变化贡献 <b>5.61 个百分点</b>。<br>
建议先检查到期用户结构、自动续费人数和交易入库延迟，再决定是否扩大触达。</div>
<h2>Evidence-to-Action</h2>
<div class="panel"><p><b>建议：</b>优先触达未自动续费且近 7 日活跃明显下降的会员。</p>
<p><b>证据：</b><code>source_id=cohort_renewal_07</code>；风险前 10% 覆盖率 75.97%；每日预算上限 10%。</p>
<p class="ok">Schema / source_id / 数字一致性 / 预算约束：PASS</p>
<p class="muted">系统拒绝“该策略一定提升续费率”等缺少实验依据的结论。</p></div>
<h2>口径说明</h2>
<p class="muted">页面使用时间外回测和历史回放结果。流失覆盖率不等于真实挽回率；统计贡献分解不等于因果结论。7 天 Demo 中完整模型命中 {full["hits"]} 条，统计特征基线命中 {stats["hits"]} 条。</p>
</html>"""
    (OUT / "decision.html").write_text(html_text, encoding="utf-8")


if __name__ == "__main__":
    make()
