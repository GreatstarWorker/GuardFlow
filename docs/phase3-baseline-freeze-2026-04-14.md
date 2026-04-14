# Phase 3.1 基线固定记录

> 日期：2026-04-14
> 对应任务：`UID:1` `Phase 3.1`

## 1. 目的

本记录用于明确 `UID:1` 当前工程主线所采用的冻结模型基线，避免运行默认值、文档口径和 `UID:2` 结项结论继续分叉。

## 2. 当前固定口径

当前默认运行基线固定为：

- `Engine1`：`A6`
- routed specialist 工作基线：`S3`

其中默认上线模型文件为：

- `python/model/guardflow_xgboost_phase3_a6.pkl`
- SHA256：`7c2201a3e614119e689a8a655db06498ac319d204484c78b7b03b7c94ec1ff55`

对应元数据文件：

- `python/model/guardflow_xgboost_phase3_a6_metadata.json`

## 3. 当前阈值口径

从 `guardflow_xgboost_phase3_a6_metadata.json` 固化的阈值为：

```json
{
  "engine1_high_threshold": 0.5420509989814497,
  "engine1_low_threshold": 0.541892513764343,
  "engine2_anomaly_threshold": 0.8137243044014386
}
```

当前四类决策语义为：

- `known_attack`: `action=block`
- `suspect_attack`: `action=alert`
- `unknown_suspect`: `action=alert`
- `benign`: `action=pass`

## 4. 已同步位置

以下位置已同步到该基线：

- `start.sh` 默认 `MODEL_PATH`
- `config.json` 默认 `model_sha256`
- `README.md` 当前运行基线说明
- `docs/dual_engine_testing_guide.md`
- `TASKS/开发任务-(UID: 1)/plan.md`

## 5. 结论

`UID:1` 的 `Phase 3.1` 到此收尾：

1. 当前联调所采用的冻结模型基线已固定。
2. 当前主链路已在该基线下完成后端、SSE、REST 和前端展示联调。
3. 后续若继续调整 `Engine1`、routed specialist 或模型职责边界，应另开任务，不直接覆盖当前默认运行基线。
