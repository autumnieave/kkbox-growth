# KKBOX 项目交付说明

项目面向音乐订阅平台的会员流失预警与运营资源分配。完整链路为：

```text
交易/听歌日志 → Point-in-Time 特征 → 时间外预测 → 预算名单 → 异常归因 → 证据约束动作
```

核心技术包括 DuckDB、SQL、LightGBM、CatBoost、SHAP、Pydantic/JSON Schema 和 Qwen2.5 受限策略选择。预测模型负责风险识别，规则与预算模块负责名单分配，贡献分解负责统计解释，LLM 只负责在已验证证据上组织允许的运营动作。

项目所有指标均来自离线时间外回测、历史回放或契约测试；没有真实干预数据，因此不宣称真实收入或续费增量。

## 可复现入口

- 演示：`out/demo/report.html`
- 简历：`RESUME_FINAL_CN.md`
- 结果：`RESULTS.md`
- 主线冻结：`MAINLINE_FREEZE.md`
- 统一离线评估：`evaluation.py calibration` / `evaluation.py strategies`
- LLM 证据链路：`phase51.py`、`phase54.py`

## 发布包结构

- `dist/kkbox-source.zip`：根目录保留可运行脚本，`docs/` 放结果与面试材料，`tests/` 放校验脚本；不包含原始数据、用户明细或 Kaggle 凭据。
- `dist/kkbox-demo.zip`：只包含 `demo/report.html`、必要的聚合结果表和简短说明，可直接打开页面演示，不包含阶段计划和中间实验文件。

根目录中的阶段计划、Kaggle Kernel 和历史实验输出作为研究留档，不进入公开 Demo 包。
