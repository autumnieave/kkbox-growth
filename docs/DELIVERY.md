# KKBOX 项目交付说明

项目面向音乐订阅平台的会员流失预警与运营资源分配。完整链路为：

```text
交易/听歌日志 → Point-in-Time 特征 → 时间外预测 → 预算名单 → 异常归因 → 证据约束动作
```

核心技术包括 DuckDB、SQL、LightGBM、CatBoost、SHAP、Pydantic/JSON Schema 和 Qwen2.5 受限策略选择。预测模型负责风险识别，规则与预算模块负责名单分配，贡献分解负责统计解释，LLM 只负责在已验证证据上组织允许的运营动作。

项目所有指标均来自离线时间外回测、历史回放或契约测试；没有真实干预数据，因此不宣称真实收入或续费增量。

## 可复现入口

- 演示：`demo/report.html`、`demo/decision.html`、`demo/daily_report.html`
- 结果：`RESULTS.md`
- 统一离线评估：`evaluation.py calibration` / `evaluation.py strategies`
- LLM 证据链路：`evidence.py`、`decision.py`

## 发布包结构

- 发布目录保留可运行脚本、结果文档、Demo 和校验脚本；不包含原始数据、用户明细或 Kaggle 凭据。
- `demo/` 只包含静态页面、必要的聚合结果表和说明，可直接打开页面演示。
