# Phase 2.2 LOAFO 诊断分析

更新时间: 2026-04-12

## 诊断目标

解释当前 `Phase 2.2` 中双引擎在 `LOAFO` 评估下未达标的核心原因，并判断这一问题是否与 `Phase 1.2` 的高 `FNR` 问题属于同一根因链条。

本次诊断基于以下真实数据与产物：

- 训练集: `data/train/*.csv`
- 测试集: `data/test/*.csv`
- 基线集: `data/baseline/*_benign.csv`
- 评估脚本: `python/eval_framework.py`
- 双引擎评估 Bundle: `python/model/guardflow_phase2.pkl`
- LOAFO 报告: `python/model/guardflow_phase2_loafo_report.json`
- 参考诊断: `TASKS/开发任务-(UID: 1)/phase-1.2-fnr-diagnostic.md`

## LOAFO 实测结果

本轮 `LOAFO` 评估聚合结果如下：

- `unknown_attack_detection_rate_mean = 4.4825%`
- `unknown_attack_detection_rate_min = 0.0%`
- `system_fpr_mean = 12.086%`
- `system_fpr_max = 19.168%`
- `known_attack_fnr_mean = 69.645%`

聚合后的阈值为：

- `engine1_high_threshold = 0.9268675179120572`
- `engine1_low_threshold = 0.9268675179120572`
- `engine2_anomaly_threshold = 0.8752768145459582`

按留出家族拆分后的关键结果：

### Holdout: `Bot`

- `unknown_attack_detection_rate = 0.0%`
- `system_fpr = 19.168%`
- `engine2_only_detection_rate = 0.0%`
- `known_attack_fnr = 69.645%`

### Holdout: `Infilteration`

- `unknown_attack_detection_rate = 8.965%`
- `system_fpr = 5.004%`
- `engine2_only_detection_rate = 0.0%`

## 关键发现

### 1. 引擎 2 没有真正补到引擎 1 漏掉的流量

本轮两个 holdout split 中，`engine2_only_detection_rate` 都是 `0.0%`。这说明：

- 问题不在于双引擎没有串联起来；
- 问题也不在于 `LOAFO` 协议实现有误；
- 而在于进入引擎 2 的那部分流量，在当前特征空间下依然无法与 benign 基线显著分离。

换句话说，兜底引擎看到的“引擎1漏网样本”，本身就已经是更像正常流量的一批边界样本，而当前无监督特征空间并不能把它们再拉出来。

### 2. `Bot` 与 `Infilteration` 都没有形成有效的异常偏离

按设计，`Phase 2.2` 期待引擎 2 利用纯净 benign 基线把未知家族从正常流量中分离出来。但真实结果显示：

- `Bot` holdout 下未知检测率为 `0.0%`
- `Infilteration` holdout 下未知检测率只有 `8.965%`

这说明当前问题不是单个家族特例，而是：

- 至少对测试集中最关键的两个攻击族，当前流级统计特征都没有在“异常性”维度上提供足够分离度；
- 因此无监督模型即使只学 benign，也无法在 `FPR <= 5%` 的约束下稳定检出这些家族。

### 3. 双引擎失败模式与 `Phase 1.2` 完全同向

`Phase 1.2` 已经证明：

- `Infilteration` 与 `Benign` 在主防线分数空间高度重叠；
- `Bot` 在主防线上的分数也整体偏低；
- 继续换树模型、调阈值、做重采样都不能从根本上解决问题。

而 `Phase 2.2` 进一步证明：

- 即使把这些样本放到无监督兜底引擎里，它们依然没有显著偏离 benign 基线；
- 因此问题不是“单引擎分类器能力不够”，而是“当前输入特征对这些目标家族整体缺乏可分性”。

## 与 Phase 1.2 的关系判断

结论非常明确：`Phase 2.2` 未达标的核心原因，与 `Phase 1.2` 的高 `Known Attack FNR` 问题属于同一根因链条，不是新的独立问题。

两阶段之间的关系可以概括为：

1. `Phase 1.2` 暴露出主防线对 `Infilteration` 的可分性不足。
2. `Phase 2.2` 又验证了同样的特征空间在 benign 基线建模下，对 `Bot` / `Infilteration` 的异常偏离也不敏感。
3. 因此，双引擎当前失败的本质不是“融合逻辑设计错误”，而是“两个引擎共享的输入特征空间，对关键家族都不具备足够分离度”。

也就是说：

- `Phase 1.2` 失败表现为已知攻击高漏报；
- `Phase 2.2` 失败表现为未知攻击低检出且系统误报压不住；
- 但两者的根因都是同一个：`Bot` / `Infilteration` 与 benign 在当前流级特征上的统计分布过于接近。

## 根因判断

综合 `Phase 1.2` 与 `Phase 2.2` 的真实结果，当前未达标的主因排序如下：

1. 当前流级特征对 `Bot`、`Infilteration` 等关键家族缺乏足够区分度，导致分类空间与异常空间同时失效。
2. 在 `FPR <= 5%` 约束下，阈值被迫推到 benign 分布尾部，直接压垮召回率。
3. 引擎 1 放行到引擎 2 的样本天然更接近 benign，进一步放大了特征不可分带来的问题。

## 不建议继续优先投入的方向

基于现有证据，以下方向不应继续作为近期主攻：

- 在现有特征集上反复微调 `engine1_low_threshold` / `engine2_anomaly_threshold`
- 在现有特征集上继续做 `IsolationForest` 参数微调，期待显著提升未知检出率
- 仅通过重新组合双引擎决策顺序或简单调整级联策略来解决当前指标问题

这些动作可能改变数字细节，但不能改变当前特征空间整体不可分这一事实。

## 后续建议

当前无需再单独拆分新的跟踪任务。更合理的处理方式是：

1. 将 `Phase 2.2` 视为对 `Phase 1.2` 问题的再次验证，而不是新增问题来源。
2. 等待 `Phase 1.2` 的特征工程与模型效果攻坚取得实质改进后，再回到 `Phase 2.2` 重新执行 `LOAFO` 评估。
3. 后续 `Phase 2.2` 的再次推进，应直接复用本轮沉淀的评估脚本、阈值固化链路和报告格式，不再重复搭建基础设施。

换言之，当前最有价值的下一步仍然是：

- 围绕 `Bot` / `Infilteration` 提升特征可分性；
- 等 `Phase 1.2` 有新的强特征或专项模型结果后，再重新跑 `Phase 2.2` 验证闭环。

## 最终结论

`Phase 2.2` 没有达到设计目标，不是因为双引擎架构无法落地，而是因为：

- 当前输入特征无法支撑关键未知家族与 benign 的有效分离；
- 这一问题与 `Phase 1.2` 的高漏报问题本质一致；
- 因此当前应把 `Phase 2.2` 视作“已完成框架与评估闭环，但等待 `Phase 1.2` 特征攻坚结果回流”的状态，而不是继续拆分新的独立攻坚面。
