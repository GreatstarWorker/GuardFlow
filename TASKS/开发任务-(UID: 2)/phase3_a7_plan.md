# GuardFlow A7 子计划 - UID: 2 Phase 3.1 双引擎职责重构落地

> 适用范围: `UID: 2`
> 目标阶段: `Phase 3.1`
> 前置文档:
> - [proposal.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/TASKS/开发任务-(UID:%202)/proposal.md:1)
> - [engine1_engine2_design.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/TASKS/开发任务-(UID:%202)/engine1_engine2_design.md:1)
> - [phase3_1_attempt_log.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/TASKS/开发任务-(UID:%202)/phase3_1_attempt_log.md:1)

## 1. A7 目标

A7 不是继续沿旧口径逼迫 Engine1 单独达标，而是落实“Engine1 高置信拦截 + Engine2 routed 补召回”的双引擎职责重构方案。

本轮要回答的核心问题只有三个：

1. Engine1 能否在 OOT 测试上稳定满足 `block FPR <= 5%`。
2. Engine2 能否对 `score < engine1_low_threshold` 的 routed 样本提供有效补召回。
3. 双引擎端到端能否把 `Known Attack FNR` 压到 `<= 5%`，并显著降低 `alert/suspect rate`。

## 2. A7 验收口径

### 2.1 硬性门槛

* `engine1_block_fpr <= 5%`
* `end_to_end_known_attack_fnr <= 5%`
* `end_to_end_alert_or_suspect_rate <= 40%`

### 2.2 收敛目标

* `end_to_end_known_attack_fnr <= 3%`
* `end_to_end_alert_or_suspect_rate <= 20%`

### 2.3 必须输出的分层指标

* `engine1_block_fpr`
* `engine1_alert_fpr`
* `engine1_known_attack_block_fnr`
* `engine1_known_attack_alert_fnr`
* `engine2_routed_benign_alert_rate`
* `engine2_routed_known_attack_detection_rate`
* `engine2_routed_unknown_attack_detection_rate`
* `end_to_end_known_attack_fnr`
* `end_to_end_alert_or_suspect_rate`

## 3. 实施步骤

### 3.1 A7.1 重构验证集

**目标**: 修正 A6 中 `validation_high` 为纯 benign 的设计缺陷。

**改动点**:

* 新建 A7 验证集清单与 manifest
* `validation_high`
  * 保留 future benign
  * 加入少量 held-out `Infilteration`
* `validation_low`
  * 保持 benign + `Infilteration` 混合集
  * 用于低阈值与 Engine2 联动搜索

**验收标准**:

* 验证集构造脚本可复现
* `validation_high` 不再是纯 benign
* `validation_low` 与 `validation_high` 的职责边界清晰

### 3.2 A7.2 改造 Engine1 训练策略

**目标**: 提升 Engine1 在 OOT 测试上的排序能力，避免继续靠阈值细调。

**改动点**:

* 在训练侧增加 `Infilteration` family-aware 重采样或损失加权
* 保持显式独立验证集
* 禁止回退到训练集随机切分校准

**验收标准**:

* 训练脚本支持开启/关闭重采样或加权策略
* 产出模型 metadata 中明确记录训练配置
* 新模型在验证集与测试集上的排序能力优于 A6 基线

### 3.3 A7.3 固化双引擎评估口径

**目标**: 让离线评估与在线双阈值语义完全一致。

**改动点**:

* 在 `train_model.py` 中默认输出双引擎分层指标
* 在 `eval_framework.py` 中统一：
  * `block`
  * `alert/suspect`
  * `routed`
  * `end-to-end`
* 明确 `low_threshold` 不等于最终拦截边界

**验收标准**:

* 评估输出可直接区分 `block FPR` 与 `alert/suspect rate`
* 评估结果能解释 Engine1 与 Engine2 各自贡献
* 与 `predictor.py` 的在线语义保持一致

### 3.4 A7.4 完成一轮端到端重训与复盘

**目标**: 基于 A7 新口径跑出第一版可比较结果。

**执行要求**:

* 使用 A7 的验证集与训练配置重训 Engine1
* 结合 Engine2 完成阈值搜索与端到端评估
* 输出 Model Bundle、metadata 和 score diagnostic

**验收标准**:

* 至少产出一组完整 A7 模型产物
* 与 A6 结果做并排比较
* 明确写出“是否继续 Go”判断

## 4. 建议产物

A7 完成后至少应新增或更新以下产物：

* `data/tmp_phase3/a7_validation/manifest.json`
* `python/model/guardflow_xgboost_phase3_a7.pkl`
* `python/model/guardflow_xgboost_phase3_a7_metadata.json`
* `python/model/guardflow_xgboost_phase3_a7_score_diagnostic.json`
* `TASKS/开发任务-(UID: 2)/phase3_1_attempt_log.md`

## 5. 退出条件

满足以下任一条件即可结束 A7：

1. 达到当前执行版验收指标，进入 Phase 4。
2. 明确证明在 A7 口径下仍无法显著改善 `end_to_end_known_attack_fnr` 或 `alert/suspect rate`，转入下一轮架构决策。

## 6. 禁止重复路线

A7 中不得重复以下已证伪路线：

* 无显式独立验证集的树模型重训
* 将整天 `Wednesday-28-02-2018` 全量拿去做验证集
* 使用纯 benign 的 `validation_high`
* 单纯微调 `low/high threshold` 期待自然达标
* 将 `engine1_low_threshold` 重新覆盖为 `engine1_high_threshold`
