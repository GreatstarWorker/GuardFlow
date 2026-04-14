# Phase 1.2 FNR 诊断分析

更新时间: 2026-04-12

## 诊断目标

解释当前 `Phase 1.2` 中 `Known Attack FNR` 异常偏高的原因，确认问题主要来自训练分布、阈值校准还是流特征辨识力不足。

本次诊断基于以下真实数据与产物：

- 训练集: `data/train/*.csv` + `/tmp/guardflow_phase12_validation_split/Wednesday-28-02-2018_train_split.csv`
- 验证集: `/tmp/guardflow_phase12_validation_split/Wednesday-28-02-2018_validation_split.csv`
- 测试集: `data/test/Thursday-01-03-2018_TrafficForML_CICFlowMeter.csv`, `data/test/Friday-02-03-2018_TrafficForML_CICFlowMeter.csv`
- 模型: `python/model/guardflow_xgboost.pkl`, `python/model/guardflow_lightgbm.pkl`

## 数据分布

训练集攻击家族分布并不稀疏，且攻击样本总量高于 benign 采样上限：

- `Benign`: `12,375,446`
- `DoS attacks-Hulk`: `461,912`
- `DDoS attacks-LOIC-HTTP`: `576,191`
- `DDOS attack-HOIC`: `686,012`
- `FTP-BruteForce`: `193,360`
- `SSH-Bruteforce`: `187,589`
- `Infilteration`: `55,097`

验证集只包含两类：

- `Benign`: `108,841`
- `Infilteration`: `13,774`

测试集则是：

- `Benign`: `1,000,421`
- `Infilteration`: `93,063`
- `Bot`: `286,191`

这意味着当前 `Known Attack FNR` 几乎完全由 `Infilteration` 决定，`Bot` 被按协议视为未知攻击，不影响已知攻击漏报指标。

## 分数分布

### XGBoost

- 阈值: `0.5636621298903204`
- `Benign`:
  - 均值: `0.4616`
  - `P99`: `0.5636637266306807`
  - 命中率: `1.0496%`
- `Infilteration`:
  - 均值: `0.5077`
  - `P50`: `0.4978`
  - `P90`: `0.5636132199871813`
  - `P99`: `0.5636792829231349`
  - 命中率: `3.1645%`
- `Bot`:
  - 均值: `0.5095`
  - `P99`: `0.5534837408946005`
  - 命中率: `0.0%`

### LightGBM

- 阈值: `0.6378870276435454`
- `Benign`:
  - 均值: `0.4414`
  - `P99`: `0.637915431865149`
  - 命中率: `2.4898%`
- `Infilteration`:
  - 均值: `0.5271`
  - `P50`: `0.5993`
  - `P90`: `0.6378060325715487`
  - `P99`: `0.6379267451463799`
  - 命中率: `4.7892%`
- `Bot`:
  - 均值: `0.4736`
  - `P99`: `0.5987354746690661`
  - 命中率: `0.0%`

## 关键发现

### 1. 阈值几乎贴着 benign 的 `P99`

无论是 `XGBoost` 还是 `LightGBM`，为了满足 `FPR <= 5%`，最终阈值都被推到了接近 benign 尾部极值的位置：

- XGBoost 阈值 `0.5636621`，而 benign `P99` 是 `0.5636637`
- LightGBM 阈值 `0.6378870`，而 benign `P99` 是 `0.6379154`

这说明模型想要守住低误报，只能把阈值顶到 benign 分数分布的最右边。

### 2. `Infilteration` 分数分布与 benign 高度重叠

`Infilteration` 的高分尾部并没有明显高出 benign：

- XGBoost 下 `Infilteration P90 = 0.5636132`，甚至低于阈值 `0.5636621`
- LightGBM 下 `Infilteration P90 = 0.6378060`，也低于阈值 `0.6378870`

这不是“少量边界样本漏掉”，而是 `Infilteration` 的绝大多数样本整体落在阈值左侧，所以一旦约束 `FPR`，已知攻击召回会整体坍塌。

### 3. 未知攻击 `Bot` 同样被压在阈值左侧

两种树模型对 `Bot` 的检测率都是 `0.0%`，且 `Bot` 的 `P99` 也明显低于阈值。这说明当前主问题不是“known/unknown 协议切分不当”，而是模型分数空间本身没有把异常家族整体推高。

### 4. 当前单特征对 `Infilteration` 几乎没有辨识力

在验证集上对 `Benign vs Infilteration` 做单特征诊断，最好的若干特征 `AUC` 也只有 `0.50x`：

- `init_bwd_win_bytes`: `AUC = 0.5134`
- `fwd_pkt_len_mean`: `AUC = 0.5092`
- `fwd_pkts_per_sec`: `AUC = 0.5091`
- `flow_iat_max`: `AUC = 0.5083`
- `pkts_per_sec`: `AUC = 0.5080`

同时这些特征的效应量普遍很小，多数低于 `0.1`。这说明当前流级统计特征即使单独看，也几乎无法把 `Infilteration` 和正常流量拉开。

## 根因判断

综合上述证据，`Known Attack FNR` 异常的主因排序如下：

1. 当前特征空间中，`Infilteration` 与 `Benign` 的统计分布严重重叠，特征可分性不足。
2. 树模型在训练阶段对攻击样本给出较高先验，但校准阶段为了满足 `FPR <= 5%`，阈值被迫推到 benign 尾部极值区间。
3. 当前二分类目标把多种更易识别的攻击家族与 `Infilteration` 混在一起优化，模型更容易学到“强攻击模式”，而不是专门照顾 `Infilteration`。

## 结论

当前高 `FNR` 不是简单的阈值调参问题，也不是 `XGBoost/LightGBM` 跑不起来的问题。核心瓶颈是：

- 现有流级特征对 `Infilteration` 的辨识力太弱；
- 因此模型只能在“低阈值高误报”和“低误报高漏报”之间二选一；
- 在 `FPR <= 5%` 约束下，`Infilteration` 几乎必然被系统性漏掉。

## 当前阶段经验总结

经过本轮 Phase 1.2 的多次真实训练、校准和对照实验，已经可以沉淀出以下经验，后续继续推进时应视为已验证结论，而不是待重复试错的假设：

- 单纯更换主模型类型并不能解决问题。`SGD`、`ExtraTrees`、`XGBoost`、`LightGBM` 都已跑过真实数据闭环，差别主要体现在排序质量和误报形态，但都没有把 `Infilteration` 的漏报压到可用区间。
- 单纯依靠验证集校准和阈值搜索不能补足特征缺口。校准只能把 `FPR` 拉回约束区间，无法创造新的可分性，因此会把 `Known FNR` 暴露得更严重。
- 当前已接入的新增流特征虽有价值，但主要改善了排序稳定性，没有改变 `Infilteration` 与 `Benign` 高度重叠这一事实。
- `Known Attack FNR` 当前几乎等同于 `Infilteration FNR`。只要这一家族没有被有效拉开，`Phase 1.2` 的验收基本不可能通过。
- `Bot` 作为未知家族在当前主防线上的得分同样被压在阈值左侧，这进一步说明当前问题是特征空间整体缺乏足够分离度，而不是某个单一已知家族被误标。

## 不建议继续投入的方向

基于已有实验结果，以下方向短期内不建议继续优先投入：

- 在现有特征集上继续反复微调 `target_fpr`、`high_threshold` 或校准器超参数。
- 在现有特征集上继续做树模型之间的横向切换，期待通过 `XGBoost/LightGBM/ExtraTrees` 的替换获得决定性提升。
- 仅通过正负样本比例重采样、类权重或攻击家族加权来解决高 `FNR`。
- 把问题继续归因于“多家族二分类目标干扰”，因为专项对照实验已经证明仅保留 `Benign vs Infilteration` 时结果仍然不达标。

## 后续建议

下一步不应继续优先做阈值微调，而应先做以下任一方向：

- 增补更有区分度的流特征：`fwd/bwd iat std/min/max`、`active/idle`、`subflow_*_bytes`、方向性 header/segment 统计等。
- 做专项诊断实验：仅用 `Benign vs Infilteration` 训练一个对照模型，验证“模型能力上限是否仍被特征卡死”。
- 调整训练目标：考虑家族感知训练或对 `Infilteration` 做更强的样本权重与单独评估。

## `Benign vs Infilteration` 专项对照实验

为排除“多家族混合目标干扰”这一因素，进一步执行了仅保留 `Benign` 与 `Infilteration` 的专项训练实验，并继续使用验证集阈值搜索约束 `FPR <= 5%`。

### 实验 A: 自然分布训练

训练集保留真实分布，仅抽样到最多 `500,000` 行：

- 训练样本总数: `500,000`
- `Infilteration` 正样本: `2,226`

结果：

- `LogisticRegression`
  - `Test ROC AUC = 0.6222`
  - `Test FPR = 1.4517%`
  - `Infilteration FNR = 91.1759%`
  - `Detect Rate = 8.8241%`
- `XGBoost`
  - `Test ROC AUC = 0.6898`
  - `Test FPR = 1.6363%`
  - `Infilteration FNR = 91.3263%`
  - `Detect Rate = 8.6737%`
- `LightGBM`
  - `Test ROC AUC = 0.6294`
  - `Test FPR = 5.4816%`
  - `Infilteration FNR = 88.5422%`
  - `Detect Rate = 11.4578%`

### 实验 B: 平衡采样训练

训练集强制采样为 `Benign : Infilteration = 1 : 1`：

- 训练样本总数: `110,194`
- `Infilteration` 正样本: `55,097`

结果：

- `LogisticRegression`
  - `Test ROC AUC = 0.6296`
  - `Test FPR = 1.5499%`
  - `Infilteration FNR = 90.8052%`
  - `Detect Rate = 9.1948%`
- `XGBoost`
  - `Test ROC AUC = 0.7046`
  - `Test FPR = 1.2332%`
  - `Infilteration FNR = 90.5279%`
  - `Detect Rate = 9.4721%`

### 专项实验结论

这组结果说明：

- 即使完全去掉其他攻击家族，仅针对 `Benign vs Infilteration` 训练，当前特征下的专项模型仍然无法在 `FPR <= 5%` 约束下取得可用召回。
- 即使把训练样本强制做成正负平衡，`Infilteration FNR` 依然维持在 `90%+`，仅比多家族方案略好。
- 因此，高 `FNR` 的主要矛盾不在于“训练目标里混入了太多其他攻击”，也不在于“正负样本比例没调好”，而仍然是 `Infilteration` 与 `Benign` 在当前流级特征上的可分性不足。

## 下一阶段建议聚焦点

如果继续推进 `Phase 1.2`，更合理的优先级应为：

1. 补更强的时序与活跃度特征，如 `fwd/bwd iat std/min/max`、`active/idle mean/max/std`。
2. 补当前尚未进入训练侧的方向性流量统计，如 `subflow_fwd/bwd_bytes`、方向性 header 长度、段大小均值。
3. 设计更贴近 `Infilteration` 的专项特征诊断脚本，先验证新特征单特征 AUC 是否明显高于 `0.55`，再进入大规模重训。
4. 将“模型效果攻坚”与“架构联调交付”解耦，避免 Phase 1.2 的研究型不确定性阻塞整个双引擎主线。
