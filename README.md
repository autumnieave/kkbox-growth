# KKBOX Growth：会员流失预警与触达决策

这是一个基于 Kaggle KKBOX 公开比赛数据的离线分析项目，面向音乐订阅平台的会员运营场景：

> 当平台每天只能触达一小部分即将到期会员时，如何提前识别高风险用户、解释流失率变化，并生成有数据依据的运营建议？

项目重点不是单纯提高分类分数，而是把预测结果接入有限预算下的运营决策。

## 主线流程

```text
交易/听歌日志
    ↓
Point-in-Time 用户快照
    ↓
动态行为特征
    ↓
时间外流失预测
    ↓
每日预算约束下的触达名单
    ↓
流失率结构/组内贡献分解
    ↓
Evidence-to-Action 证据约束分析
```

- **DuckDB / SQL**：分块处理交易与听歌日志，避免把原始明细全部加载到本机内存。
- **Point-in-Time 特征**：每个评分时点只使用当时已可见的数据，避免使用未来行为。
- **LightGBM / CatBoost**：预测到期会员的流失风险。
- **预算回放**：模拟每天只能触达 10% 会员时的名单分配效果。
- **SHAP 与贡献分解**：分别解释单个用户的风险特征和整体流失率的变化来源。
- **Qwen2.5 + Pydantic / JSON Schema**：只根据带 `source_id` 的统计证据组织运营建议，程序负责来源、数字、策略和预算校验。

## 主要结果

所有结果来自时间外回测、历史回放或离线契约测试，不代表真实挽回收益。

| 实验 | 结果 |
|---|---:|
| 交易特征 LightGBM AP | 0.5412 |
| 加入 30 日听歌统计后 AP | 0.6008 |
| 加入沉默、变化窗口和斜率后 AP | 0.6038 |
| 提前 14 天取风险前 10% 的流失覆盖率 | 75.97% |
| 每日 10% 触达预算下模型覆盖率 | 74.55% |
| 同预算业务规则覆盖率 | 62.47% |
| 规则对比净多识别流失事件 | 670 次 |
| Evidence-to-Action 正常案例通过率 | 54/54 |
| 对抗案例拦截率 | 12/12 |

`74.55%` 是历史回放中的流失召回率，不是准确率或真实挽回率；`value` 和 `cost` 仅用于离线策略对照，是代理字段。

## 目录结构

```text
kkbox-growth/
├─ README.md
├─ features.sql
├─ pipeline.py
├─ report.py
├─ evaluation.py
├─ policy.py
├─ decision.py
├─ evidence.py
├─ build.py
├─ accept.py
├─ demo.py
├─ docs/
├─ tests/
├─ out/
├─ dist/
└─ archive/
```

## 本地演示

项目不要求把原始比赛数据下载到本机。安装依赖后可运行合成数据演示：

```powershell
pip install -r requirements.txt
python tests/verify.py
python pipeline.py --demo
python report.py demo
```

若只查看已经生成的页面，打开 `out/demo/report.html` 查看模型评估，打开
`out/demo/decision.html` 查看运营决策页。前者面向算法复盘，后者面向运营决策展示。

仓库内已附带可直接查看的静态 Demo：

- [运营决策页：预算策略、触达名单、异常诊断与证据约束建议](demo/decision.html)
- [模型评估页：预测效果、回放结果与审计信息](demo/report.html)
- [Demo 数据说明](demo/README.md)

## Kaggle 云端复现

原始比赛数据只在 Kaggle 私有任务中读取。使用者需要自行登录 Kaggle、接受比赛规则，并使用自己的账号运行 Kernel。仓库不包含原始数据、用户标识、Kaggle Token、私有运行日志或个人账号配置。

```powershell
python build.py
kaggle kernels push -p kernel -t 3600
```

## 评估入口

```powershell
python evaluation.py calibration predictions.csv
python evaluation.py strategies out/phase57_cloud/user_scores_min.csv
```

## 项目边界

- 这是公开比赛数据上的离线研究与工程演示，不是线上运营系统。
- 统计贡献分解用于解释指标变化，不等同于因果结论。
- 预测模型负责风险评分，LLM 不负责生成数字、计算归因或直接执行运营动作。
- 真实续费提升和商业收益需要后续随机 A/B 实验验证。

详细结果见 [`docs/RESULTS.md`](docs/RESULTS.md)，面试准备见 [`docs/INTERVIEW_FINAL_CN.md`](docs/INTERVIEW_FINAL_CN.md)。
