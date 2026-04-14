# GuardFlow 设计方案 - Engine1 / Engine2 职责重构与落地方案

## 1. 方案背景

`UID: 2` 的原始目标是通过新增时序与活跃度特征，将 Engine1 在 `Infilteration` 家族上的 `Known Attack FNR` 从 95%+ 压低到可上线水平。当前 `Phase 3.1` 的多轮尝试表明，问题已经不再是“阈值量级异常”，而是 Engine1 在 OOT 测试上的分数排序能力不足：

* `high_threshold` 可以把 `block FPR` 压到较低水平，但会带来较高的 `Infilteration` 高置信漏报。
* `low_threshold` 能覆盖更多 `Infilteration`，但会让大量 benign 进入告警区。
* 继续单独要求 Engine1 同时满足“低误报拦截”和“低漏报覆盖”，与当前模型分数分布不匹配。

因此，本方案采纳职责重构策略：

* **Engine1**：高置信已知攻击检测与拦截。
* **Engine2**：承接 `suspect` 以外的低分样本，负责未知异常兜底与已知攻击补召回。

## 2. 设计目标

本方案不再把 Engine1 视为“单模型最终解”，而是把双引擎整体作为最终交付对象。

### 2.1 Engine1 目标

Engine1 负责在较低误报前提下，对训练集中出现过的已知攻击族进行高置信识别。

验收关注点：

* `engine1_block_fpr <= 5%`
* `engine1_high_threshold` 以上样本具备稳定可解释性
* `engine1_low_threshold < score < engine1_high_threshold` 的灰区样本允许存在，不再强行要求由 Engine1 单独消灭

### 2.2 Engine2 目标

Engine2 负责接收 `score < engine1_low_threshold` 的样本，对其中的未知异常和被 Engine1 漏掉的已知攻击进行补充检测。

验收关注点：

* 对 routed 子集提供额外检出能力
* 不追求阻断，只输出 `unknown_suspect` 或辅助告警
* 控制 routed benign 的告警面积，避免 Engine2 成为新误报源

### 2.3 双引擎总目标

以端到端决策作为主验收对象：

* `end_to_end_known_attack_fnr <= 5%`
* 收敛目标：`end_to_end_known_attack_fnr <= 3%`
* `engine1_block_fpr <= 5%`
* `end_to_end_alert_or_suspect_rate <= 40%`
* 收敛目标：`end_to_end_alert_or_suspect_rate <= 20%`

## 3. 判定链路设计

### 3.1 在线推理链路

保持现有双阈值语义，与 [predictor.py](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/service/predictor.py:322) 一致：

1. Engine1 计算监督分数 `engine1_score`
2. 若 `engine1_score >= engine1_high_threshold`
   * `final_decision = known_attack`
   * `action = block`
3. 若 `engine1_low_threshold <= engine1_score < engine1_high_threshold`
   * `final_decision = suspect_attack`
   * `action = alert`
   * 进入人工复核池，不阻断
4. 若 `engine1_score < engine1_low_threshold`
   * 路由至 Engine2
5. Engine2 计算异常分数 `engine2_score`
6. 若 `engine2_score > engine2_anomaly_threshold`
   * `final_decision = unknown_suspect`
   * `action = alert`
7. 否则
   * `final_decision = benign`
   * `action = pass`

### 3.2 设计原则

* Engine1 负责“高确定性决策”，不是“全部攻击覆盖”。
* `suspect_attack` 属于有价值的灰区产物，不应再被视为纯失败样本。
* Engine2 只处理 routed 子集，避免与 Engine1 重叠决策。
* `block` 与 `alert` 必须在指标上严格拆分，禁止混淆。

## 4. 训练与评估方案

### 4.1 Engine1 训练策略

Engine1 继续采用监督模型路线，不在 `UID: 2` 中切换到全新的深度学习主模型。

原因：

* 当前任务已完成特征补齐与门控诊断，说明新增特征对 `Benign vs Infilteration` 有增益。
* 当前主要问题是 OOT 排序能力和阈值语义，不是“监督学习路线彻底失效”。
* 直接切换深度学习主模型会扩大任务范围，增加工程与验证风险。

训练改造方向：

* 重构 `validation_high`
  * 保留 future benign
  * 加入少量 held-out `Infilteration`
  * 避免高阈值选择缺乏正样本约束
* 对 `Infilteration` 做 family-aware 重采样或损失加权
* 继续使用显式独立验证集，禁止回到训练集随机切分校准

### 4.2 Engine2 训练策略

Engine2 维持“正常流量基线建模”的兜底思路，算法可继续使用现有异常检测实现。

训练要求：

* 仅使用高置信 benign 构建 baseline
* baseline 数据优先来自：
  * 多天稳定 benign 样本
  * 被 Engine1 长期低分通过的 benign 流
* 必须单独评估 routed benign 的告警率和 routed attack 的检出率

### 4.3 离线评估指标重构

Phase 3 评估必须输出以下指标，而不是只保留单一 `FPR` 与 `Known Attack FNR`：

* `engine1_block_fpr`
* `engine1_alert_fpr`
* `engine1_known_attack_block_fnr`
* `engine1_known_attack_alert_fnr`
* `engine2_routed_benign_alert_rate`
* `engine2_routed_known_attack_detection_rate`
* `engine2_routed_unknown_attack_detection_rate`
* `end_to_end_known_attack_fnr`
* `end_to_end_alert_or_suspect_rate`

### 4.4 验收解释规则

* `block FPR` 用于判断是否允许自动阻断
* `alert/suspect rate` 用于判断人工复核压力
* `end_to_end_known_attack_fnr` 用于判断双引擎是否达到最终已知攻击保护能力
* 不再允许把 `low_threshold` 以上全部样本直接等价为“最终误报”

## 5. 数据与模型产物要求

### 5.1 数据集拆分

建议保留三类数据集：

* `train_data`
  * 用于 Engine1 主训练
* `validation_high_data`
  * 用于 `engine1_high_threshold` 选择
  * 必须包含 future benign 和少量 held-out `Infilteration`
* `validation_low_data`
  * 用于 `engine1_low_threshold` 和 Engine2 联动阈值搜索
  * 必须同时包含 benign 与 `Infilteration`

### 5.2 模型 Bundle

单个模型包必须同时包含：

* `engine1_model`
* `engine2_model`
* `feature_keys`
* `label_mapping`
* `thresholds.engine1_high_threshold`
* `thresholds.engine1_low_threshold`
* `thresholds.engine2_anomaly_threshold`
* 训练元数据与评估摘要

## 6. 落地改造清单

### 6.1 代码层

* [python/train_model.py](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/train_model.py:1292)
  * 固化双验证集阈值搜索
  * 补充 family-aware 重采样或类别加权入口
  * 默认输出双引擎分层指标
* [python/eval_framework.py](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/eval_framework.py:258)
  * 统一离线评估口径，避免旧版单阈值语义残留
* [python/service/predictor.py](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/service/predictor.py:322)
  * 维持当前在线双阈值逻辑
  * 补充 `suspect_attack`、`unknown_suspect` 的统计字段输出

### 6.2 文档层

* 在 `proposal.md` 中保留原始指标，并将双引擎端到端指标作为当前执行口径
* 在 `plan.md` 中把 Phase 3 的目标从“Engine1 单独达标”改为“双引擎联动达标”
* 补充人工测试指南，说明 `block`、`alert`、`pass` 三类结果的验证方法

## 7. 风险与边界

### 7.1 当前已知风险

* Engine1 仍可能在 OOT 测试上出现分数塌缩
* Engine2 若 baseline 被污染，会明显放大误报
* 若 `alert/suspect rate` 长期居高不下，人工复核成本会成为新的瓶颈

### 7.2 明确不做的事项

本方案在 `UID: 2` 范围内不做以下扩展：

* 不将 Engine1 主路线切换为全新的深度学习模型
* 不把 Engine2 扩展为自动阻断引擎
* 不在当前任务中引入复杂联邦或分布式训练框架

## 8. 预期产出

本方案落地后，`UID: 2` 的预期产出包括：

* 一版满足双引擎真实语义的 `Model Bundle`
* 一组可复现的双引擎分层评估报表
* 一份说明原始指标与调整后指标差异的结项报告输入材料
* 一套面向人工复核与上线验证的测试指南
