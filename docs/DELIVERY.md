# KKBOX 项目交付说明

项目面向音乐订阅平台的会员流失预警与运营资源分配。当前可运行链路为：

```text
交易/听歌日志 → Point-in-Time 特征 → 时间外预测 → 预算名单 → 统计异动拆解 → 规则生成排查线索
```

核心技术包括 DuckDB、SQL、LightGBM、CatBoost 和 SHAP。预测模型负责风险排序，预算模块负责离线名单回放，统计分解与规则负责日报和排查线索生成。

工作台支持输入当前范围内的新判断，规则优先，缺项可手选或导入 Qwen2.5-7B 离线候选。分析师确认后由统计程序核验并导出报告。[合成题对照](SELECTIVE_REVIEW.md)显示限定场景中完整解析数增加，不能据此认定模型会自主调查。历史日报复述与开放问题建议单独保留作回放。

项目所有指标均来自离线时间外回测、历史回放或契约测试；没有真实干预数据，因此不宣称真实收入或续费增量。

## 可复现入口

- 主入口：`demo/workbench.html`，运行 `python workbench/build.py` 从固定汇总表重新构建
- 核验评测：`node tests/check_routing.cjs`，复算模型已选选项；新判断的可选推理见[操作指南](../workbench/README.md)
- 专题演示：`demo/report.html`、`demo/decision.html`、`demo/daily_report.html`
- 结果：`RESULTS.md`
- 统一离线评估：`evaluation.py calibration` / `evaluation.py strategies`
- 统计证据卡片：`evidence.py`、`decision.py`

## 发布包结构

- 发布目录保留可运行脚本、结果文档、Demo 和校验脚本；不包含原始数据、用户明细或 Kaggle 凭据。
- `demo/` 只包含静态页面、必要的聚合结果表和说明，可直接打开页面演示。
