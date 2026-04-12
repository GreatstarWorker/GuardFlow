# UID: 2 特征效果人工诊断及测试指南

## 1. 文档目的

本指南用于对 `UID: 2` 当前结项成果做人工复核，重点覆盖：

- Go 侧新增特征是否正确输出
- Phase 2 特征门控结果是否可复现
- Phase 3 双引擎离线指标是否可复现
- 当前结项模型链路下的四类最终判定语义是否清晰

说明：

- 项目涉及抓包能力，任何需要 `sudo` 的验证均改为人工执行
- 本指南不要求评审者重新推进模型迭代，只用于复核当前结项成果

## 2. 当前结项基线

当前 `UID: 2` 以如下成果结项：

- `Engine1` 工作基线：`A6`
- routed 专项子模型工作基线：`S3`
- 当前任务结论：保留现有成果，后续模型迭代另开新任务

关键参考产物：

- [guardflow_xgboost_phase3_a6.pkl](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_a6.pkl:1)
- [guardflow_xgboost_phase3_a6_metadata.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_a6_metadata.json:1)
- [infilteration_routed_specialist_s3_mixed50k_spillover5k.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/infilteration_routed_specialist_s3_mixed50k_spillover5k.json:1)
- [phase3_1_attempt_log.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/TASKS/开发任务-(UID:%202)/phase3_1_attempt_log.md:1)

## 3. Go 特征输出人工检查

目标：

- 确认新增特征已进入 Go 导出的流记录

关注特征：

- `fwd_iat_min`
- `fwd_iat_max`
- `fwd_iat_std`
- `bwd_iat_min`
- `bwd_iat_max`
- `bwd_iat_std`
- `active_mean`
- `active_max`
- `active_min`
- `active_std`
- `idle_mean`
- `idle_max`
- `idle_min`
- `idle_std`
- `subflow_fwd_bytes`
- `subflow_bwd_bytes`
- `fwd_pkt_len_max`
- `fwd_pkt_len_min`
- `bwd_pkt_len_max`
- `bwd_pkt_len_min`

人工验证步骤：

1. 准备一份可控的测试流量或单个 PCAP。
2. 用具备抓包权限的环境启动服务或单独运行采集逻辑。
3. 让流量通过采集器，观察导出的 flow JSON 或日志。
4. 人工确认上述字段全部存在，且数值非空。
5. 重点确认存在长间隔流时，`active_*` / `idle_*` 不为全零。

通过标准：

- 新增字段全部存在
- 字段值与流量形态一致
- 没有因新增特征导致序列化失败或字段缺失

## 4. Phase 2 门控结果复现

目标：

- 复核“新增特征确实通过门控，而不是直接跳过”

执行命令：

```bash
./.venv/bin/python python/feature_diagnostic.py \
  --input-data "data/cic-ids2018/raw/Processed Traffic Data for ML Algorithms/Thursday-01-03-2018_TrafficForML_CICFlowMeter.csv" \
  "data/cic-ids2018/raw/Processed Traffic Data for ML Algorithms/Friday-02-03-2018_TrafficForML_CICFlowMeter.csv" \
  --max-rows-per-class 20000 \
  --output-json python/model/infilteration_feature_diagnostic.json
```

人工检查点：

1. 输出文件 [infilteration_feature_diagnostic.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/infilteration_feature_diagnostic.json:1) 成功生成
2. `best_feature_auc > 0.55`
3. `diagnostic_model_fnr < 0.80`

当前参考结果：

- `best_feature_auc = 0.56168304`
- `diagnostic_model_fnr = 0.3456666667`

通过标准：

- 门控脚本可运行
- 结果与记录量级一致

## 5. Phase 3 离线指标复现

目标：

- 复核当前结项链路的离线结果

### 5.1 routed manifest 复现

执行命令：

```bash
./.venv/bin/python python/prepare_infilteration_routed_manifest.py \
  --engine1-bundle python/model/guardflow_xgboost_phase3_a6.pkl \
  --train-data data/train/*.csv \
  --validation-low-data data/tmp_phase3/a6_validation/validation_low.csv \
  --test-data data/test/*.csv \
  --output-dir data/tmp_phase3/infilteration_routed_manifest_a6
```

人工检查点：

- [manifest.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/data/tmp_phase3/infilteration_routed_manifest_a6/manifest.json:1) 生成成功
- routed 样本分布存在：
  - `Benign`
  - `Infilteration`
  - spillover 攻击 family

### 5.2 `S3` routed specialist 结果复现

执行命令：

```bash
./.venv/bin/python python/infilteration_routed_specialist_baseline.py \
  --manifest data/tmp_phase3/infilteration_routed_manifest_a6/manifest.json \
  --algorithm xgboost \
  --benign-sampling-strategy mixed_hard_negative \
  --hard-negative-ratio 0.8 \
  --max-benign-rows 50000 \
  --include-spillover-attack-negatives \
  --max-spillover-negative-rows 5000 \
  --output-json python/model/infilteration_routed_specialist_s3_mixed50k_spillover5k.json
```

人工检查点：

1. 输出文件成功生成
2. 关注以下字段：
   - `test_full_linked.known_attack_fnr_improvement`
   - `test_full_linked.alert_fpr_delta`
   - `test_routed.roc_auc`
3. 结果量级应与当前记录一致

当前参考结果：

- `known_attack_fnr_improvement ≈ 0.01473`
- `alert_fpr_delta ≈ 0.01346`
- `test_routed.roc_auc ≈ 0.57987`

通过标准：

- routed specialist 能稳定跑出与日志一致的量级
- 不要求优于当前成果

## 6. 四类最终判定语义核对

当前双引擎链路建议按以下语义理解：

1. `known_attack`
   - `Engine1` 高置信命中并直接进入拦截语义

2. `suspect_attack`
   - `Engine1` 未高置信命中，但 routed/suspect 区域经二级判定后保留攻击嫌疑

3. `unknown_suspect`
   - 未被识别为已知高置信攻击，但进入后续异常检测或人工研判范围

4. `benign`
   - 未触发最终攻击判定

人工核对方式：

1. 随机抽取一批：
   - 高分 block 样本
   - routed specialist 命中样本
   - `Engine2` routed 命中样本
   - 完整放行样本
2. 对照原始标签或原始流量上下文检查其最终归类是否符合语义
3. 不要求逐条完美，但要确认：
   - 高置信 block 样本主要来自已知攻击
   - benign 未被大量误归到最终 block
   - routed specialist 主要作用于边界样本，而不是替代 `Engine1`

## 7. 结项说明

本任务当前结项口径为：

- 保留 `A6 Engine1 + S3 specialist` 作为当前成果
- 认可当前开发分支已完成能力边界识别
- 后续模型迭代与训练方案重设计，另开新任务推进
