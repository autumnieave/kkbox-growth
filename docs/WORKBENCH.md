# 工作台的证据与构建

[操作指南](../workbench/README.md) · [分析工具适用范围](ANALYSIS_CATALOG.md) · [动态图表以外的离线回放](REPLAY.md)

从仓库根目录运行 `python workbench/build.py`，仅需 Python 3.11 标准库。构建器验证固定历史汇总的 SHA-256、窗口、流失分子、名单和到期分母，再执行两套贡献分解，将页面、样式、交互及汇总结果写入 `demo/workbench.html`。原始记录不进入页面。`run.py --demo` 使用独立合成数据，不修改历史工作台。

| 模块 | 输入 → 输出 |
|---|---|
| `workbench/snapshot.py` | 已有本地评分、行为分桶、频控表 → 固定历史聚合。复用 `replay_core`、`weekly.audit`、`signals.validated` 和 `investigation.execute`，逐个日期和续费组校验。 |
| `workbench/build.py` | 校验 52 天、45 个滚动窗口、两组周对照；分解名单命中率、群体流失率。 |
| `app.js` / `investigate.js` | 按案例、窗口、群体或策略定位证据；为该范围注册可选检查条件。 |
| `assistant.js` | 匹配历史建议、按分析师选择核验、区分条件来源。 |
| `planner.js` / `review.js` | 在所选窗口拆句、保留规则条件、校验候选；分析师确认后逐项比较，反例优先，记录修订。 |
| `qwen_batch.py` / `examples.json` | 可选 GPU 推理脚本与三个已保存样例。脚本只为未解析项建议指标和方向，浏览器不加载权重。 |
| `decision.js` | 对比候选策略和固定名单，保存独立证据快照，导出专题或单日日报。 |

完整的策略对照中，业务规则 9,858/3,464 与模型选型、价值代理结果采用 [历史汇总](../README.md)；52 天三种模型配额来自评分回放，9 个预算频控组合采用独立实验汇总。AP 在生成聚合时由全部成熟分数计算，不能从每日命中数重新推导。

已有同一批私有输入时，在本地另存汇总，不覆盖公开快照：

```powershell
python workbench/snapshot.py --scores data/user_scores_min.csv --signals data/signals.csv --budgets data/budgets.csv --out data/review.json
```

评分与分桶字段见复盘指南；频控表需含 `pct,gap,k,repeat,hits,events`。快照仅适用于此历史案例。新月份须重新核对全套证据、文字与模型适用范围，不能沿用本次建议。

装有 Playwright 和 Chromium 时，执行 `python tests/check_workbench.py` 验证离线交互并生成两张桌面截图。测试覆盖桌面、窄屏、不同窗口下的模型可见性、缺证、额度边界、快照隔离和 Markdown 下载。

新判断的操作顺序为“拆解判断 → 手选或导入离线候选 → 确认条件并核验 → 加入报告”。测试也检查错期候选、改写规则条件和人工修订。另用 `node tests/check_routing.cjs` 复算[四种核验方式](SELECTIVE_REVIEW.md)，不需要模型权重。
