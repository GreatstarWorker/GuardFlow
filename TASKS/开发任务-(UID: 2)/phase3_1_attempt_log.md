# Phase 3.1 尝试记录

## 文档目的

记录 `UID: 2` 在 `Phase 3.1` 中已经尝试过的重训、校准、阈值调整路径，以及对应的数据结果、失败原因和当前结论。

用途：

- 避免后续重复尝试已经证明无效的方案。
- 保留每轮 `Model Bundle` 和 `metadata` 的对照依据。
- 为下一轮方案设计提供明确的失败边界。

## 验收目标

本阶段目标来自 [proposal.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/TASKS/开发任务-(UID:%202)/proposal.md:1)：

- `FPR <= 5%`
- `Known Attack FNR <= 3%`

关注对象主要是测试集中的 `Infilteration` 已知攻击族。

## 共性前提

- 训练数据主目录：`data/train/*.csv`
- 测试数据主目录：`data/test/*.csv`
- 初始树模型训练脚本： [python/train_model.py](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/train_model.py:1)
- 训练脚本在早期版本中存在两个问题：
  - 树模型默认使用训练集随机切分出来的 in-time 验证集做校准和阈值搜索。
  - `engine1_low_threshold` 曾被强制覆盖为 `engine1_high_threshold`。
- 后续已修正为要求树模型显式提供 `validation_data`，并移除了 `low_threshold` 覆盖逻辑。
- 由于所有未达标模型都不应成为默认运行模型，`config.json` 中的 `model_sha256` 已在每轮实验后恢复到原始值。

## 尝试总览

| 尝试编号 | 方案摘要 | 产物 | 关键结果 | 结论 |
| :--- | :--- | :--- | :--- | :--- |
| A1 | 原始 `xgboost` 路径，未显式独立验证集 | `guardflow_xgboost_fnr_opt` | `FPR≈1.0`，`Known FNR≈0`，阈值约 `0.003` | 失败 |
| A2 | 原始 `lightgbm` 路径，未显式独立验证集 | `guardflow_lightgbm_fnr_opt` | `FPR≈1.0`，`Known FNR≈0`，阈值约 `0.0024` | 失败 |
| A3 | 修正训练链路后，整天 `2028-02-28` 作为独立验证集 | `guardflow_xgboost_phase3_v2` | 阈值回到 `0.47~0.51`，但训练集丢失 `Infilteration` | 失败 |
| A4 | `2028-02-28` 分层拆分为训练/验证子集 | `guardflow_xgboost_phase3_v3` | `high` 阈值 FPR 合理，但 `low` 阈值导致 `FPR=100%` | 失败 |
| A5 | 在 A4 基础上，将 `2028-02-23` benign 日加入验证集 | `guardflow_xgboost_phase3_v4` | 结果仍然是 `low` 阈值全量告警 | 失败 |
| A6 | 双验证集阈值搜索 + Engine2 联动 | `guardflow_xgboost_phase3_a6` | `block FPR` 极低，但 `alert FPR≈92.2%`，`end-to-end known FNR≈4.03%` | 失败 |

注：
这里的 `2028` 为笔误风险较高，实际文件日期均以仓库文件名为准，即 `2026-02-28` 不适用，本项目数据集文件名是 `Wednesday-28-02-2018` 等，以下统一使用文件名。

## 详细记录

### A1：原始 `xgboost` 路径，无显式独立验证集

产物：

- [guardflow_xgboost_fnr_opt.pkl](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_fnr_opt.pkl:1)
- [guardflow_xgboost_fnr_opt_metadata.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_fnr_opt_metadata.json:1)

结果：

- `algorithm = xgboost.XGBClassifier`
- `train_rows = 683221`
- `thresholds.engine1_high_threshold = 0.002996498279741802`
- `thresholds.engine1_low_threshold = 0.002996498279741802`
- `roc_auc = 0.83358948228427`
- `average_precision = 0.7010874534143614`
- `system_fpr = 0.999862058073551`
- `known_attack_fnr = 0.0000322362270719835`
- `known_attack_families = ["Infilteration"]`
- `unknown_attack_families = ["Bot"]`

失败原因：

- 阈值被压到 `0.002~0.003`。
- 测试集几乎所有 benign 都高于该阈值，`system_fpr` 接近 `1.0`。
- 后续定位确认：根因不是 `_select_thresholds()` 算法本身，而是树模型校准和阈值搜索基于训练集随机切分出来的 in-time 验证分布，导致阈值无法迁移到 OOT 测试集。

明确结论：

- 不要再在树模型路径上使用“训练集随机切分 + 校准 + 阈值搜索”的默认链路。

### A2：原始 `lightgbm` 路径，无显式独立验证集

产物：

- [guardflow_lightgbm_fnr_opt.pkl](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_lightgbm_fnr_opt.pkl:1)
- [guardflow_lightgbm_fnr_opt_metadata.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_lightgbm_fnr_opt_metadata.json:1)

结果：

- `algorithm = lightgbm.LGBMClassifier`
- `train_rows = 683221`
- `thresholds.engine1_high_threshold = 0.0024211980769444476`
- `thresholds.engine1_low_threshold = 0.0024211980769444476`
- `roc_auc = 0.7966923405127997`
- `average_precision = 0.6779798281603591`
- `system_fpr = 0.9998670559694368`
- `known_attack_fnr = 0.00005372704511997249`

失败原因：

- 与 A1 同类问题。
- 虽然模型类型从 `xgboost` 改为 `lightgbm`，但问题没有改善，说明“阈值被压到极低值”不是某个单一树模型实现的问题，而是整个校准/阈值链路的问题。

明确结论：

- 单纯在 `xgboost` 和 `lightgbm` 间切换，没有解决价值。

### A3：修正训练链路后，整天 `Wednesday-28-02-2018` 作为独立验证集

背景：

- 已修复 [train_model.py](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/train_model.py:1085)：
  - 树模型必须显式传 `validation_data`
  - 不再强制把 `engine1_low_threshold` 覆盖成 `engine1_high_threshold`

产物：

- [guardflow_xgboost_phase3_v2.pkl](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_v2.pkl:1)
- [guardflow_xgboost_phase3_v2_metadata.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_v2_metadata.json:1)

结果：

- `algorithm = xgboost.XGBClassifier`
- `train_rows = 785156`
- `thresholds.engine1_high_threshold = 0.5082350782127861`
- `thresholds.engine1_low_threshold = 0.47320394000194965`
- `roc_auc = 0.8201696722875322`
- `system_fpr = 0.9999990004208228`
- `known_attack_fnr = null`
- `known_attack_families = []`
- `unknown_attack_families = ["Bot", "Infilteration"]`

失败原因：

- 阈值量级恢复正常，说明三段式独立验证确实修复了“阈值过小”的问题。
- 但将 `Wednesday-28-02-2018` 整天拿去做验证后，训练集不再包含 `Infilteration`。
- 结果测试集中的 `Infilteration` 被视为 unknown，无法用于 `Known Attack FNR` 验收。

明确结论：

- `Wednesday-28-02-2018` 不能整天直接拿去做验证集。
- 必须保留 `Infilteration` 在训练集中的存在。

### A4：`Wednesday-28-02-2018` 分层拆分为训练/验证子集

辅助产物：

- [Wednesday-28-02-2018_train_split.csv](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/data/tmp_phase3/Wednesday-28-02-2018_train_split.csv:1)
- [Wednesday-28-02-2018_validation_split.csv](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/data/tmp_phase3/Wednesday-28-02-2018_validation_split.csv:1)

拆分结果：

- 训练子集：`Benign = 435359`，`Infilteration = 55097`
- 验证子集：`Benign = 108841`，`Infilteration = 13774`

产物：

- [guardflow_xgboost_phase3_v3.pkl](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_v3.pkl:1)
- [guardflow_xgboost_phase3_v3_metadata.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_v3_metadata.json:1)

结果：

- `algorithm = xgboost.XGBClassifier`
- `train_rows = 840253`
- `thresholds.engine1_high_threshold = 0.5284603744070769`
- `thresholds.engine1_low_threshold = 0.1429958129078262`
- `roc_auc = 0.21132313757762045`
- `average_precision = 0.18738531293888566`
- `system_fpr = 1.0`
- `known_attack_fnr = 0.0`
- `known_attack_high_confidence_fnr = 0.9777784941383794`
- `unknown_attack_detection_rate_at_high_threshold = 0.0`

进一步分析得到的关键信号：

- `high_threshold = 0.5284603744`
  - 对 benign 的 `FPR_high ≈ 2.26%`
- `low_threshold = 0.1429958129`
  - 对 benign 的 `FPR_low = 100%`
- `known_attack_high_confidence_fnr ≈ 97.78%`
  - 说明大量 `Infilteration` 只落在 `low/high` 区间，无法越过 `high_threshold`

失败原因：

- 三段式链路下，阈值量级已经正常。
- 但当前 `low_threshold` 的离线评估语义与 `predictor.py` 的在线双阈值语义不一致。
- 离线指标里把 `low_threshold` 当成最终阳性边界，导致 `system_fpr = 1.0`。
- 另一方面，如果只看 `high_threshold`，benign FPR 是合格的，但 `Infilteration` 高置信命中率极差。

明确结论：

- 问题不再是“阈值过小”，而是：
  - `high_threshold` 可以控误报，但会高漏报；
  - `low_threshold` 可以兜住 `Infilteration`，但会让 benign 几乎全量告警。
- 下一轮不能再把 `system_fpr` 只按 `low_threshold` 直接解释成最终 block 误报。

### A5：在验证集中加入更靠近测试期的 benign 日

做法：

- 在 A4 基础上，将 `Friday-23-02-2018_TrafficForML_CICFlowMeter.csv` 加入验证集
- 目标是让校准和阈值搜索见到更接近测试期的 benign 分布

产物：

- [guardflow_xgboost_phase3_v4.pkl](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_v4.pkl:1)
- [guardflow_xgboost_phase3_v4_metadata.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_v4_metadata.json:1)

结果：

- `algorithm = xgboost.XGBClassifier`
- `train_rows = 839687`
- `thresholds.engine1_high_threshold = 0.4710620912430843`
- `thresholds.engine1_low_threshold = 0.23746054605457206`
- `roc_auc = 0.18602548416977072`
- `average_precision = 0.17744502091041375`
- `system_fpr = 1.0`
- `known_attack_fnr = 0.0`
- `known_attack_high_confidence_fnr = 0.9487229081374983`

失败原因：

- 即使给验证集补了更接近测试期的 benign 分布，结构性矛盾仍然没有解决。
- `high_threshold` 仍不足以高置信识别 `Infilteration`。
- `low_threshold` 仍然会触发几乎全量 benign 告警。

明确结论：

- 单纯“往验证集里加更像测试期的 benign”不够。
- 当前问题不是验证集选得还不够像，而是双阈值下模型分数分布本身无法同时满足：
  - `high_threshold` 低漏报
  - `low_threshold` 低告警率

### A6：双验证集阈值搜索 + Engine2 联动

做法：

- 将 Phase 3 离线评估口径重构为与在线双阈值语义一致，区分：
  - `engine1_block_fpr`
  - `engine1_alert_fpr`
  - `end_to_end_alert_fpr`
  - `end_to_end_known_attack_fnr`
- 新增 A6 双验证集：
  - `validation_high = data/tmp_phase3/a6_validation/validation_high.csv`
  - `validation_low = data/tmp_phase3/a6_validation/validation_low.csv`
- 其中：
  - `validation_high` 由 `Wednesday-28-02-2018_validation_split.csv` 中 `100000` 条 benign 与 `Friday-23-02-2018_TrafficForML_CICFlowMeter_benign.csv` 中 `150000` 条 future benign 组成，总计 `250000` 条 benign。
  - `validation_low` 直接复用 `Wednesday-28-02-2018_validation_split.csv`，包含 `Benign = 108841`、`Infilteration = 13774`。
- 训练命令：
  - `./.venv/bin/python python/train_model.py --algorithm xgboost --train-data data/train/*.csv --validation-high-data data/tmp_phase3/a6_validation/validation_high.csv --validation-low-data data/tmp_phase3/a6_validation/validation_low.csv --baseline-data data/baseline/*.csv --test-data data/test/*.csv --output python/model/guardflow_xgboost_phase3_a6.pkl --target-fpr 0.05 --target-known-alert-fnr 0.03 --max-low-threshold-benign-fpr 0.40`

产物：

- [guardflow_xgboost_phase3_a6.pkl](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_a6.pkl:1)
- [guardflow_xgboost_phase3_a6_metadata.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_a6_metadata.json:1)
- [guardflow_xgboost_phase3_a6_score_diagnostic.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_a6_score_diagnostic.json:1)
- [a6_validation/manifest.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/data/tmp_phase3/a6_validation/manifest.json:1)

结果：

- `algorithm = xgboost.XGBClassifier`
- `train_rows = 854027`
- `thresholds.engine1_high_threshold = 0.5420509989814497`
- `thresholds.engine1_low_threshold = 0.541892513764343`
- `thresholds.engine2_anomaly_threshold = 0.8137243044014386`
- `roc_auc = 0.5216442812880349`
- `average_precision = 0.318109813050314`
- `engine1_block_fpr = 0.0000019991583543`
- `engine1_alert_fpr = 0.9181704502404487`
- `end_to_end_alert_fpr = 0.9222577294958823`
- `engine1_known_attack_block_fnr = 1.0`
- `engine1_known_attack_alert_fnr = 0.04051110865013948`
- `end_to_end_known_attack_fnr = 0.040263253650587735`
- `engine2_routed_benign_alert_rate = 0.04994869539724421`
- `engine2_routed_attack_detection_rate = 0.006118198385837021`

分数诊断补充结论：

- `overall_raw_roc_auc = 0.7984315432146148`
- `overall_calibrated_roc_auc = 0.7984315432146148`
- `train raw/calibrated roc_auc = 0.8418248995708904`
- `validation raw/calibrated roc_auc = 0.5745016213721286`
- `test raw/calibrated roc_auc = 0.5216442812880349`
- 在测试集上，`Benign`、`Bot`、`Infilteration` 的 calibrated score 中位数都集中在 `0.542046` 左右，三者分布明显塌缩到同一区间。

失败原因：

- A6 解决了 `block` 级误报问题，但没有解决 `alert` 面积过大的结构性问题。
- `high_threshold` 已足够保守，`engine1_block_fpr` 近似为 `0`，但 `low_threshold` 与 `high_threshold` 几乎重合，导致：
  - benign 大量落入 `suspect_attack`
  - `engine1_alert_fpr` 和 `end_to_end_alert_fpr` 仍在 `92%` 左右
- `end_to_end_known_attack_fnr` 降到了约 `4.03%`，比 A5 明显更接近目标，但仍未达到 `<= 3%`。
- Engine2 在 routed 子集上的已知攻击补偿能力极弱，`engine2_routed_attack_detection_rate` 只有约 `0.61%`，说明当前主矛盾仍在 Engine1 分数分布，而不是 Engine2 阈值。
- `raw_roc_auc` 与 `calibrated_roc_auc` 完全一致，说明这轮失败不是校准器反转或压扁分数导致，而是训练/验证/测试间分布不匹配与排序能力退化。
- `validation_high` 为纯 benign 集，导致 `high_threshold` 选择缺少正样本约束，这一路线本身存在设计缺陷。

明确结论：

- A6 证明“双验证集 + Engine2 联动”比 A4/A5 更接近真实线上语义，但当前配置仍无法通过验收。
- 下一轮不应继续在 A6 这组阈值上细调，而应进入 A7：
  - 重构 `validation_high`，加入少量 held-out `Infilteration`
  - 对训练集做 `Infilteration` family-aware 重采样或加权
  - 暂时不要把主要精力放在 Engine2 阈值微调上

### A7：真实 future benign + held-out Infilteration + family-aware weighting

做法：

- 新增 A7 future benign 提取：
  - 从 `Thursday-01-03-2018_TrafficForML_CICFlowMeter.csv` 中提取 `Benign = 238037`
  - 从 `Friday-02-03-2018_TrafficForML_CICFlowMeter.csv` 中提取 `Benign = 762384`
  - 总计 `1000421` 条 OOT future benign，产物位于 `data/tmp_phase3/a7_future_benign/`
- 新增 A7 双验证集：
  - `validation_high = data/tmp_phase3/a7_validation/validation_high.csv`
  - `validation_low = data/tmp_phase3/a7_validation/validation_low.csv`
- 其中：
  - `validation_high` 由 `Wednesday-28-02-2018_validation_split.csv` 中 `100000` 条 benign、`10000` 条 held-out `Infilteration`，再加 `2026-03-01/03-02` OOT future benign 中各 `75000` 条 benign 组成，总计 `260000` 条
  - `validation_low` 继续复用 `Wednesday-28-02-2018_validation_split.csv`，包含 `Benign = 108841`、`Infilteration = 13774`
- 训练命令：
  - `./.venv/bin/python python/train_model.py --algorithm xgboost --train-data data/train/*.csv --validation-high-data data/tmp_phase3/a7_validation/validation_high.csv --validation-low-data data/tmp_phase3/a7_validation/validation_low.csv --baseline-data data/baseline/*.csv --test-data data/test/*.csv --output python/model/guardflow_xgboost_phase3_a7.pkl --target-fpr 0.05 --target-known-alert-fnr 0.05 --max-low-threshold-benign-fpr 0.40 --balance-attack-families`
- 分数诊断命令：
  - `./.venv/bin/python python/phase3_score_diagnostic.py --bundle python/model/guardflow_xgboost_phase3_a7.pkl --validation-data data/tmp_phase3/a7_validation/validation_high.csv data/tmp_phase3/a7_validation/validation_low.csv --test-data data/test/*.csv --output-json python/model/guardflow_xgboost_phase3_a7_score_diagnostic.json`

产物：

- [guardflow_xgboost_phase3_a7.pkl](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_a7.pkl:1)
- [guardflow_xgboost_phase3_a7_metadata.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_a7_metadata.json:1)
- [guardflow_xgboost_phase3_a7_score_diagnostic.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_a7_score_diagnostic.json:1)
- [a7_future_benign/manifest.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/data/tmp_phase3/a7_future_benign/manifest.json:1)
- [a7_validation/manifest.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/data/tmp_phase3/a7_validation/manifest.json:1)

结果：

- `algorithm = xgboost.XGBClassifier`
- `thresholds.engine1_high_threshold = 0.507798416586875`
- `thresholds.engine1_low_threshold = 0.5076691593596968`
- `thresholds.engine2_anomaly_threshold = 0.7881743674062986`
- `roc_auc = 0.36764180454497486`
- `average_precision = 0.2165746120765145`
- `engine1_block_fpr = 0.028519993082912094`
- `engine1_alert_fpr = 0.8971253102443871`
- `end_to_end_alert_fpr = 0.9022531514232508`
- `engine1_known_attack_block_fnr = 0.9634548639093947`
- `engine1_known_attack_alert_fnr = 0.14844782566648398`
- `end_to_end_known_attack_fnr = 0.1437198456959264`
- `engine2_routed_benign_alert_rate = 0.04984550807438932`
- `engine2_routed_known_attack_detection_rate = 0.031849439015562794`

分数诊断补充结论：

- `overall_raw_roc_auc = 0.371309579234167`
- `validation raw/calibrated roc_auc = 0.5403186033596459`
- `test raw/calibrated roc_auc = 0.36764180454497486`
- 在 A7 验证集上，`Benign` 与 `Infilteration` 的 calibrated score 中位数分别为：
  - `Benign p50 = 0.5077922892233541`
  - `Infilteration p50 = 0.5077934534226032`
- 在测试集上，`Benign`、`Bot`、`Infilteration` 的 calibrated score 中位数分别为：
  - `Benign p50 = 0.507790512287495`
  - `Bot p50 = 0.5077686375782213`
  - `Infilteration p50 = 0.5077895931826631`

失败原因：

- A7 修复了 `validation_high` 设计缺陷，也引入了真实 OOT future benign，但 `Engine1` 排序能力没有提升，反而明显退化。
- 开启 `family-aware weighting` 后，模型输出几乎把所有样本都压到接近 `1.0` 的 raw score，再经校准后塌缩到 `0.50779` 附近的极窄区间。
- `validation` 上虽然还能维持 `0.54` 左右的弱区分，但 `test roc_auc` 已经跌到 `0.3676`，说明不是简单阈值问题，而是更严重的 OOT 排序崩坏。
- `engine1_block_fpr` 虽然仍低于 `5%`，但 `end_to_end_known_attack_fnr` 从 A6 的 `4.03%` 恶化到 `14.37%`，说明这轮训练方向不可接受。
- `engine2_routed_known_attack_detection_rate` 虽然从 A6 的 `0.80%` 提升到约 `3.18%`，但仍远不足以弥补 Engine1 的整体退化。

明确结论：

- A7 第一轮证实，“加入 held-out `Infilteration` + 真实 future benign”本身是必要修正，但当前这版 `family-aware weighting` 实现不能作为继续推进的主路径。
- 问题已经不是 A6 那种“离线评估口径不对”，而是训练目标改变后，模型整体排序被进一步破坏。
- 下一轮如果继续 A7，不应直接沿用当前 weighting 强度；应优先排查：
  - 是否要仅对 `Infilteration` 定向加权，而不是对所有攻击族统一 family-aware weighting
  - 是否要改成受限重采样，而不是全局样本权重放大
  - 是否需要将 `Infilteration` 专项模型拆出为独立 Engine1 子模型，而不是继续把它塞进当前统一二分类器

### A7.2：纠偏实验 1 - 保持 A7 验证集，关闭攻击加权

做法：

- 保持 `A7 validation_high/validation_low` 与双引擎评估口径不变
- 关闭攻击加权，仅做 A7 数据口径下的重训
- 训练命令：
  - `./.venv/bin/python python/train_model.py --algorithm xgboost --train-data data/train/*.csv --validation-high-data data/tmp_phase3/a7_validation/validation_high.csv --validation-low-data data/tmp_phase3/a7_validation/validation_low.csv --baseline-data data/baseline/*.csv --test-data data/test/*.csv --output python/model/guardflow_xgboost_phase3_a7_noweighting.pkl --target-fpr 0.05 --target-known-alert-fnr 0.05 --max-low-threshold-benign-fpr 0.40 --attack-weighting-strategy none`

产物：

- [guardflow_xgboost_phase3_a7_noweighting.pkl](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_a7_noweighting.pkl:1)
- [guardflow_xgboost_phase3_a7_noweighting_metadata.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_a7_noweighting_metadata.json:1)

结果：

- `roc_auc = 0.5216442812880349`
- `engine1_block_fpr = 0.025692183590708313`
- `engine1_alert_fpr = 0.8957199019212911`
- `end_to_end_known_attack_fnr = 0.14462246005394194`
- `engine2_routed_known_attack_detection_rate = 0.009056103666617582`

结论：

- 关闭加权后，`test roc_auc` 恢复到与 A6 持平的 `0.5216`，说明 A7 第一轮的大幅退化确实主要来自 `family_balance` 加权策略本身。
- 但 `end_to_end_known_attack_fnr` 仍停留在 `14.46%`，远差于 A6 的 `4.03%`，说明仅仅修正验证集设计并不能自然把 A6 的召回结果保留下来。
- 当前 A7 新验证口径会把 `high/low threshold` 推到更保守的位置，导致已知攻击漏报显著上升。

### A7.2：纠偏实验 2 - 保持 A7 验证集，仅对 Infilteration 做定向加权

做法：

- 保持 `A7 validation_high/validation_low` 与双引擎评估口径不变
- 仅对 `Infilteration` 定向加权，其他攻击族不加权
- 本轮采用 `target_attack_family_weight = 3.0`
- 训练命令：
  - `./.venv/bin/python python/train_model.py --algorithm xgboost --train-data data/train/*.csv --validation-high-data data/tmp_phase3/a7_validation/validation_high.csv --validation-low-data data/tmp_phase3/a7_validation/validation_low.csv --baseline-data data/baseline/*.csv --test-data data/test/*.csv --output python/model/guardflow_xgboost_phase3_a7_infilteration_boost3.pkl --target-fpr 0.05 --target-known-alert-fnr 0.05 --max-low-threshold-benign-fpr 0.40 --attack-weighting-strategy target_family_boost --target-attack-family Infilteration --target-attack-family-weight 3.0`

产物：

- [guardflow_xgboost_phase3_a7_infilteration_boost3.pkl](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_a7_infilteration_boost3.pkl:1)
- [guardflow_xgboost_phase3_a7_infilteration_boost3_metadata.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_a7_infilteration_boost3_metadata.json:1)

结果：

- `roc_auc = 0.3636786640468632`
- `engine1_block_fpr = 0.0004038299875752308`
- `engine1_alert_fpr = 0.8871345163686088`
- `end_to_end_known_attack_fnr = 0.13212554935903636`
- `engine2_routed_known_attack_detection_rate = 0.008946562424437818`

结论：

- `Infilteration-only boost` 相比 `A7 family_balance` 略有改善，但依然明显差于 A6，也没有恢复到可接受的已知攻击召回水平。
- 这说明问题不只是“全局 family balance 太激进”，而是当前 A7 验证口径下，训练目标和阈值搜索本身已经把模型推向高漏报解。

### A7.2 阶段性比较结论

四轮关键结果对比如下：

- `A6`
  - `roc_auc = 0.5216`
  - `engine1_block_fpr ~= 0.000002`
  - `end_to_end_known_attack_fnr = 4.03%`
- `A7 family_balance`
  - `roc_auc = 0.3676`
  - `engine1_block_fpr = 2.85%`
  - `end_to_end_known_attack_fnr = 14.37%`
- `A7 no_weighting`
  - `roc_auc = 0.5216`
  - `engine1_block_fpr = 2.57%`
  - `end_to_end_known_attack_fnr = 14.46%`
- `A7 Infilteration-only boost x3`
  - `roc_auc = 0.3637`
  - `engine1_block_fpr = 0.04%`
  - `end_to_end_known_attack_fnr = 13.21%`

阶段性判断：

- `A7.2` 证明了两件事：
  - `family_balance` 权重策略会显著破坏排序能力，应停止沿用
  - 但即使关闭加权，A7 新验证口径下的阈值/训练组合仍会让 `Known Attack FNR` 恶化到 `13%~15%`
- 这意味着当前主矛盾已经从“如何加权”升级为：
  - `A7 validation_high/validation_low` 的目标函数是否与最终线上目标冲突
  - 当前统一二分类 Engine1 是否根本不适合同时承担“已知攻击召回”和“高置信低误报 block”

### A8：Infilteration 专项子模型 / 子引擎可行性验证

做法：

- 新增 [infilteration_submodel_experiment.py](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/infilteration_submodel_experiment.py:1)
- 仅使用 `Benign` 与 `Infilteration` 训练专项子模型：
  - `train_benign_rows = 250000`
  - `train_infilteration_rows = 68871`
- 继续复用 A7 验证集进行阈值搜索：
  - `validation_high = data/tmp_phase3/a7_validation/validation_high.csv`
  - `validation_low = data/tmp_phase3/a7_validation/validation_low.csv`
- 在完整 OOT 测试集上额外统计 `Bot` 的 `block/alert rate`，验证专项子模型作为子引擎时的外溢风险
- 执行命令：
  - `./.venv/bin/python python/infilteration_submodel_experiment.py --algorithm xgboost --train-data data/train/*.csv --validation-high-data data/tmp_phase3/a7_validation/validation_high.csv --validation-low-data data/tmp_phase3/a7_validation/validation_low.csv --test-data data/test/*.csv --output-json python/model/infilteration_submodel_experiment_a1.json --target-fpr 0.05 --target-known-alert-fnr 0.05 --max-low-threshold-benign-fpr 0.40`

产物：

- [infilteration_submodel_experiment_a1.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/infilteration_submodel_experiment_a1.json:1)

结果：

- `thresholds.engine1_high_threshold = 0.5087768015181953`
- `thresholds.engine1_low_threshold = 0.508581587026541`
- `test_full.engine1_block_fpr = 0.02407086616534439`
- `test_full.engine1_alert_fpr = 0.7853463691785758`
- `test_full.infilteration_block_fnr = 0.9753715225170047`
- `test_full.infilteration_alert_fnr = 0.14334375638008662`
- `test_full.bot_block_rate = 0.0`
- `test_full.bot_alert_rate = 0.4529317833195314`

与统一 Engine1 A6 的对比：

- 专项子模型在 `Bot` 外溢上更可控：
  - `bot_block_rate = 0`
  - `bot_alert_rate ≈ 45.29%`
- 同时它也把 benign `alert_fpr` 从统一 Engine1 A6 的 `91.82%` 压到了 `78.53%`
- 但它并没有改善 `Infilteration` 本身的召回：
  - `infilteration_alert_fnr = 14.33%`
  - 明显差于统一 Engine1 A6 的 `engine1_known_attack_alert_fnr = 4.05%`

明确结论：

- `Infilteration` 专项子模型 / 子引擎作为“降低 Bot 外溢、缩小告警面”的辅助组件，有一定工程价值。
- 但作为“替代统一 Engine1、单独解决 Infilteration Known Attack FNR”的主路径，当前证据不支持。
- 也就是说：
  - 它更像是一个可选的二级判定器
  - 不是当前统一 Engine1 的更优直接替代品

### A9：`A6 Engine1 + routed Infilteration 专项子模型` 联动验证

做法：

- 新增 [infilteration_routed_linkage_eval.py](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/infilteration_routed_linkage_eval.py:1)
- 固定主基线为 [guardflow_xgboost_phase3_a6.pkl](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_a6.pkl:1)
- 不替换统一 `Engine1`
- 仅对 `score < engine1_low_threshold` 的 routed 样本追加 `Infilteration` 专项子模型复判
- 专项子模型训练仍只使用 `Benign + Infilteration`
- 阈值在 `A6 validation_low` 的 routed 子集上搜索，限制 routed 子集内 benign 额外告警率不超过 `20%`
- 执行命令：
  - `./.venv/bin/python python/infilteration_routed_linkage_eval.py --engine1-bundle python/model/guardflow_xgboost_phase3_a6.pkl --train-data data/train/*.csv --validation-high-data data/tmp_phase3/a6_validation/validation_high.csv --validation-low-data data/tmp_phase3/a6_validation/validation_low.csv --test-data data/test/*.csv --output-json python/model/infilteration_routed_linkage_eval_a6_a1.json`

产物：

- [infilteration_routed_linkage_eval_a6_a1.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/infilteration_routed_linkage_eval_a6_a1.json:1)

结果：

- `summary.specialist_threshold = 0.5463884924012479`
- `validation_low.baseline_end_to_end_known_attack_fnr = 0.029475824016262524`
- `validation_low.linked_end_to_end_known_attack_fnr = 0.018876143458690285`
- `validation_low.known_attack_fnr_improvement = 0.010599680557572239`
- `validation_low.alert_fpr_delta = 0.01298224014847349`

- `test_full.engine1_block_fpr = 0.0000019991583543328257`
- `test_full.baseline_end_to_end_known_attack_fnr = 0.12551712280927974`
- `test_full.linked_end_to_end_known_attack_fnr = 0.10142591577748407`
- `test_full.known_attack_fnr_improvement = 0.024091207031795667`
- `test_full.baseline_end_to_end_alert_fpr = 0.9222577294958823`
- `test_full.linked_end_to_end_alert_fpr = 0.9333580562583152`
- `test_full.alert_fpr_delta = 0.011100326762433`
- `test_full.routed_specialist_infilteration_detection_rate = 0.1926963906581741`
- `test_full.routed_specialist_benign_alert_rate = 0.14047688849799667`
- `test_full.routed_specialist_bot_alert_rate = 0.13875731401504598`
- `decision.conditional_go = true`

关键观察：

- 这轮联动验证支持“`Infilteration` 专项子模型可以作为 routed 二级判定器继续试验”的 `Conditional Go` 判断。
- 在当前联动口径下，它对 `Known Attack FNR` 带来了约 `2.41` 个百分点的改善，同时只带来约 `1.11` 个百分点的 benign `alert_fpr` 增幅。
- `engine1_block_fpr` 不受影响，因为该子模型只接 routed 样本，不参与高置信 block 链路。

重要异常：

- 复放 `A6 bundle` 时，以下指标与旧 metadata 可对齐：
  - `engine1_block_fpr`
  - `end_to_end_alert_fpr`
  - `engine2_routed_known_attack_detection_rate`
- 但 `baseline_end_to_end_known_attack_fnr = 12.55%` 与旧记录中的 `A6 end_to_end_known_attack_fnr = 4.03%` 明显不一致。
- 当前更应把这轮联动实验理解为：
  - “基于当前代码与当前 bundle 的可复现 replay 结果”
  - 而不是对旧 `A6 metadata` 数值的逐项复现

阶段性结论：

- `Infilteration` 专项子模型不适合替代统一 `Engine1`
- 但将其挂到 `A6 Engine1` 的 routed 链路后，已经表现出可量化的净收益，因此“作为 routed 二级判定器继续推进”是合理的
- 下一轮若继续，应优先验证：
  - routed 子模型是否可以进一步压低 benign 额外告警面积
  - 是否值得只对 `Engine2` 未命中的 routed 样本再触发专项子模型，减少 `Bot` 外溢

### A10：只对 `Engine2` 未命中的 routed 样本触发专项子模型

做法：

- 扩展 [infilteration_routed_linkage_eval.py](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/infilteration_routed_linkage_eval.py:1)，同时输出两种联动模式：
  - `all_routed`
  - `engine2_missed_only`
- 对 `engine2_missed_only`，只在：
  - `score < engine1_low_threshold`
  - 且 `Engine2` 未命中
  的 routed 子集上触发 `Infilteration` 专项子模型
- 执行命令：
  - `./.venv/bin/python python/infilteration_routed_linkage_eval.py --engine1-bundle python/model/guardflow_xgboost_phase3_a6.pkl --train-data data/train/*.csv --validation-high-data data/tmp_phase3/a6_validation/validation_high.csv --validation-low-data data/tmp_phase3/a6_validation/validation_low.csv --test-data data/test/*.csv --specialist-scope engine2_missed_only --output-json python/model/infilteration_routed_linkage_eval_a6_a2.json`

产物：

- [infilteration_routed_linkage_eval_a6_a2.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/infilteration_routed_linkage_eval_a6_a2.json:1)

结果：

- `summary.specialist_thresholds.all_routed = 0.5463884924012479`
- `summary.specialist_thresholds.engine2_missed_only = 0.5463884924012479`

`test_full_all_routed`：

- `known_attack_fnr_improvement = 0.024091207031795667`
- `alert_fpr_delta = 0.011100326762433`
- `specialist_candidate_benign_rate = 0.08182954975955123`
- `specialist_candidate_infilteration_rate = 0.12652719125753523`
- `specialist_candidate_bot_rate = 0.012540576048862473`

`test_full_engine2_missed_only`：

- `known_attack_fnr_improvement = 0.024091207031795667`
- `alert_fpr_delta = 0.011100326762433`
- `specialist_candidate_benign_rate = 0.07774227050411776`
- `specialist_candidate_infilteration_rate = 0.12551712280927974`
- `specialist_candidate_bot_rate = 0.012540576048862473`

关键观察：

- 收窄到 `Engine2` 未命中的 routed 子集后，专项子模型的候选面积确实略有下降：
  - benign 候选率从 `8.18%` 降到 `7.77%`
  - `Infilteration` 候选率从 `12.65%` 降到 `12.55%`
- 但最终端到端结果几乎完全不变：
  - `Known Attack FNR` 改善幅度没有继续提升
  - benign `alert_fpr` 增量没有继续下降
  - `Bot` 外溢也没有改善

阶段性结论：

- “只对 `Engine2` 未命中的 routed 样本再触发专项子模型”这个收敛策略，在当前模型能力下没有带来实质性额外收益。
- 当前主要瓶颈已经不是触发范围，而是专项子模型在 routed 子空间内的排序能力不够强。
- 因此如果继续推进，下一步不应再继续缩触发范围，而应转向：
  - 调整专项子模型本身的训练目标或样本构造
  - 或者直接接受当前 `A9` 作为 `Conditional Go` 结论，不再在 `A10` 方向继续投入

## 已确认的代码层结论

### 1. 不能再回到老的树模型训练路径

禁止回退到以下做法：

- 不传 `validation_data`
- 依赖训练集随机切分出来的 in-time 验证集做校准
- 再次把 `engine1_low_threshold` 覆盖成 `engine1_high_threshold`

这些路径已经被证明会导致阈值异常压缩到 `0.002~0.003`。

### 2. 当前 Phase 3 的主要矛盾已经变化

当前矛盾不是“阈值量级异常”，而是：

- `high_threshold` 能把 benign FPR 压到可接受范围，但已知攻击 `Infilteration` 的高置信命中率很差。
- `low_threshold` 能兜住 `Infilteration`，但会让 benign 基本全量进入告警/嫌疑区间。

### 3. 离线评估语义需要重新定义

当前 [train_model.py](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/train_model.py:983) 仍把 `low_threshold` 当作 `system_fpr` / `known_attack_fnr` 的直接判定边界，而 [predictor.py](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/service/predictor.py:322) 是双阈值语义：

- `score >= high_threshold`：`known_attack`
- `low_threshold <= score < high_threshold`：`suspect_attack`
- `score < low_threshold`：再交给 Engine2

所以后续如果继续推进，不应再直接把 `low_threshold` 下的告警率等价成最终 block 误报率。

## 后续尝试时不要重复的路线

以下路线已经证明不应重复：

1. 再跑一轮“无显式独立验证集”的 `xgboost/lightgbm`。
2. 再把整天 `Wednesday-28-02-2018` 全部拿去做验证集。
3. 仅通过“给验证集补一点更像测试期的 benign”来期待问题自然消失。
4. 把 `low_threshold` 重新强制覆盖成 `high_threshold`。
5. 继续沿用“纯 benign 的 `validation_high`”来选择 `high_threshold`。
6. 在 `engine1_alert_fpr ≈ 92%`、`test roc_auc ≈ 0.52` 的前提下，仅靠微调 `low/high threshold` 期待达标。

## 建议的下一步方向

下一步更合理的方向是：

1. 重定义 Phase 3 离线验收口径，区分：
   - `high_threshold` 下的 block 级误报率
   - `low_threshold` 下的 suspect / route 率
2. 结合 `predictor.py` 的真实双阈值语义，评估：
   - benign 进入 `suspect_attack` 的比例
   - benign 被真正 `block` 的比例
   - `Infilteration` 落在 `high`、`low-high`、`low` 以下三段的占比
3. 重构 A7 验证集：
   - `validation_high` 中保留 future benign，同时加入少量 held-out `Infilteration`，避免高阈值选择缺乏正样本约束。
4. 在训练侧对 `Infilteration` 做 family-aware 重采样或损失加权，优先提升 OOT 测试上的排序能力。
5. 如果仍然希望满足现有验收目标，则需要优先解决 `test roc_auc` 和已知攻击/benign 分数塌缩问题，而不是继续直接调阈值。

### A11：生成 routed 专项训练 manifest 并执行 routed 子空间专项重训基线

做法：

- 新增 [prepare_infilteration_routed_manifest.py](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/prepare_infilteration_routed_manifest.py:1)，用当前 [guardflow_xgboost_phase3_a6.pkl](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_xgboost_phase3_a6.pkl:1) 回放训练集、`validation_low` 和测试集，仅保留 `score < engine1_low_threshold` 的 routed 样本，并固化为统一列集合的 routed CSV 与 manifest。
- 新增 [infilteration_routed_specialist_baseline.py](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/infilteration_routed_specialist_baseline.py:1)，直接基于 routed manifest 做 `S1` 基线重训：
  - 训练仅使用 routed `Benign + Infilteration`
  - 校准与阈值搜索也仅使用 routed `Benign + Infilteration`
  - `Bot` 只在 routed 测试与联动评估中作为 spillover 观察项
- 执行命令：
  - `./.venv/bin/python python/prepare_infilteration_routed_manifest.py --engine1-bundle python/model/guardflow_xgboost_phase3_a6.pkl --train-data data/train/*.csv --validation-low-data data/tmp_phase3/a6_validation/validation_low.csv --test-data data/test/*.csv --output-dir data/tmp_phase3/infilteration_routed_manifest_a6`
  - `./.venv/bin/python python/infilteration_routed_specialist_baseline.py --manifest data/tmp_phase3/infilteration_routed_manifest_a6/manifest.json --algorithm xgboost --output-json python/model/infilteration_routed_specialist_s1.json`

产物：

- [infilteration_routed_manifest_a6/manifest.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/data/tmp_phase3/infilteration_routed_manifest_a6/manifest.json:1)
- [infilteration_routed_specialist_s1.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/infilteration_routed_specialist_s1.json:1)

manifest 规模：

- `train_routed.rows = 1632592`
  - `Benign = 1625411`
  - `Infilteration = 2104`
  - 其余 routed spillover 攻击族总计 `5077`
- `validation_low_routed.rows = 7723`
  - `Benign = 7310`
  - `Infilteration = 413`
- `test_routed.rows = 97228`
  - `Benign = 81864`
  - `Bot = 3589`
  - `Infilteration = 11775`

`S1` routed 子空间基线结果：

- `validation_routed.roc_auc = 0.7472723026932492`
- `validation_routed.average_precision = 0.12029492648592414`
- `validation_routed.benign_alert_rate = 0.199452804377565`
- `validation_routed.infilteration_detection_rate = 0.513317191283293`

- `test_routed.roc_auc = 0.24649295252879663`
- `test_routed.average_precision = 0.09819041727787035`
- `test_routed.benign_alert_rate = 0.25061076908042607`
- `test_routed.infilteration_detection_rate = 0.11125265392781317`
- `test_routed.bot_alert_rate = 0.0025076623014767345`

联动结果：

- `test_full_linked.baseline_end_to_end_known_attack_fnr = 0.12551712280927974`
- `test_full_linked.linked_end_to_end_known_attack_fnr = 0.11144063698784694`
- `test_full_linked.known_attack_fnr_improvement = 0.014076485821432796`
- `test_full_linked.baseline_end_to_end_alert_fpr = 0.9222577294958823`
- `test_full_linked.linked_end_to_end_alert_fpr = 0.9427650958946283`
- `test_full_linked.alert_fpr_delta = 0.020507366398746063`

与 `A9` 的对比结论：

- `A11` 相比 `A9` 的 routed 专项子模型联动收益更弱：
  - `Known Attack FNR` 改善从约 `2.41` 个百分点下降到约 `1.41` 个百分点
  - benign `alert_fpr` 增量从约 `1.11` 个百分点上升到约 `2.05` 个百分点
- 虽然 routed validation 上排序指标明显更好，但 routed test 上 `roc_auc` 反而塌到 `0.2465`，说明这版 routed 专项重训基线出现了明显的 OOT 泛化失效。
- 当前 routed 专项训练的主要问题不是“没有对齐 routed 子空间”，而是 routed 训练集极端不平衡：
  - routed `Benign` 超过 `162` 万
  - routed `Infilteration` 仅 `2104`
  - 直接用这套 routed 子集做朴素基线重训，会把模型推向更强的保守判别，无法在测试 routed 子空间内稳定排序 `Infilteration`

阶段性结论：

- routed manifest 的方向是对的，后续 `S2/S3` 应继续建立在这份 routed manifest 之上。
- 但 `S1` 这版“只做 routed 子空间对齐，不做 hard negative / spillover negative 设计”的朴素基线不通过。
- 下一步不应重复 `S1` 同配方重训，而应直接进入：
  - `S2 hard negative`：从 routed benign 中挑最难分的一段做训练增强
  - `S3 bot spillover`：把 routed `Bot` 显式纳入专项负样本约束

### A12：S2 Hard Negative 增强

做法：

- 扩展 [infilteration_routed_specialist_baseline.py](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/infilteration_routed_specialist_baseline.py:1)，支持 routed benign 的三种采样策略：
  - `none`
  - `engine1_topk`
  - `mixed_hard_negative`
- `engine1_topk`：按 routed manifest 中的 `engine1_score` 选取最高分 benign，作为最强 hard negative 集合
- `mixed_hard_negative`：保留固定比例 hard negative，并混入少量随机 benign，避免样本过窄
- 在 routed manifest、联动评估和阈值搜索均不变的前提下，只替换 benign 采样策略，作为 `S2` 的控制变量实验
- 执行命令：
  - `./.venv/bin/python python/infilteration_routed_specialist_baseline.py --manifest data/tmp_phase3/infilteration_routed_manifest_a6/manifest.json --algorithm xgboost --benign-sampling-strategy engine1_topk --max-benign-rows 50000 --output-json python/model/infilteration_routed_specialist_s2_topk50k.json`
  - `./.venv/bin/python python/infilteration_routed_specialist_baseline.py --manifest data/tmp_phase3/infilteration_routed_manifest_a6/manifest.json --algorithm xgboost --benign-sampling-strategy mixed_hard_negative --hard-negative-ratio 0.8 --max-benign-rows 50000 --output-json python/model/infilteration_routed_specialist_s2_mixed50k.json`

产物：

- [infilteration_routed_specialist_s2_topk50k.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/infilteration_routed_specialist_s2_topk50k.json:1)
- [infilteration_routed_specialist_s2_mixed50k.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/infilteration_routed_specialist_s2_mixed50k.json:1)

结果摘要：

`S1` 基线回顾：

- `test_routed.roc_auc = 0.24649295252879663`
- `test_full_linked.known_attack_fnr_improvement = 0.014076485821432796`
- `test_full_linked.alert_fpr_delta = 0.020507366398746063`

`S2 engine1_topk (50k hard benign)`：

- `test_routed.roc_auc = 0.5740498575338975`
- `test_routed.average_precision = 0.13138075736509672`
- `test_routed.benign_alert_rate = 0.18027460177855956`
- `test_routed.infilteration_detection_rate = 0.09537154989384289`
- `test_routed.bot_alert_rate = 0.0`
- `test_full_linked.known_attack_fnr_improvement = 0.012056348924921828`
- `test_full_linked.alert_fpr_delta = 0.014751789496621925`

`S2 mixed_hard_negative (40k hard + 10k random benign)`：

- `test_routed.roc_auc = 0.5540235672316968`
- `test_routed.average_precision = 0.13053027931817238`
- `test_routed.benign_alert_rate = 0.1644556825955243`
- `test_routed.infilteration_detection_rate = 0.10131634819532909`
- `test_routed.bot_alert_rate = 0.0`
- `test_full_linked.known_attack_fnr_improvement = 0.012819272965625433`
- `test_full_linked.alert_fpr_delta = 0.013456334883014232`

与 `S1` 的对比结论：

- `S2` 明显修复了 `S1` 的 routed test 泛化崩塌：
  - `roc_auc` 从 `0.2465` 提升到 `0.55~0.57`
  - `alert_fpr_delta` 从 `2.05` 个百分点降到 `1.35~1.48` 个百分点
  - `Bot` 额外告警被压到 `0`
- 但 `S2` 还没有把联动收益拉回 `A9`：
  - `A9 known_attack_fnr_improvement ≈ 0.02409`
  - `S2` 目前仅在 `0.0121~0.0128`
- 说明当前 hard negative 路线是有效的，但还不够。主要问题已经从“模型完全排不动 routed 样本”变成“排得更稳了，但对 `Infilteration` 的增益还不够高”

阶段性结论：

- `S2` 应视为通过方向性验证：
  - hard negative 是正确方向
  - `mixed_hard_negative` 略优于纯 `engine1_topk`
- 下一步应进入 `S3`，把 routed spillover 攻击样本显式纳入负类训练约束，同时保留 `mixed_hard_negative` 作为当前最优 benign 采样基线

### A13. `S3` spillover attack negative（在当前 routed train 无 `Bot` 的现实下，扩展为非 `Infilteration` 攻击负样本）

背景修正：

- 原始 `S3` 设想是把 routed `Bot` 显式纳入训练负约束
- 但检查 [data/tmp_phase3/infilteration_routed_manifest_a6/manifest.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/data/tmp_phase3/infilteration_routed_manifest_a6/manifest.json:1) 后确认：
  - `train_routed` 中不存在 `Bot`
  - 真实可用的 routed spillover 攻击主要是 `DDoS attacks-LOIC-HTTP`、`SSH-Bruteforce`、`Brute Force -Web` 等
- 因此本轮 `S3` 收敛为：
  - 保持 `S2 mixed_hard_negative` 基线不变
  - 额外加入 routed 非 `Benign` / 非 `Infilteration` 攻击样本作为 spillover negatives

实现变更：

- 扩展 [python/infilteration_routed_specialist_baseline.py](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/infilteration_routed_specialist_baseline.py:1)
- 新增参数：
  - `--include-spillover-attack-negatives`
  - `--max-spillover-negative-rows`
- spillover 样本按 routed manifest 中的 `engine1_score` 优先选取高分样本，避免再次引入 easy negative 主导训练

执行命令：

- `./.venv/bin/python python/infilteration_routed_specialist_baseline.py --manifest data/tmp_phase3/infilteration_routed_manifest_a6/manifest.json --algorithm xgboost --benign-sampling-strategy mixed_hard_negative --hard-negative-ratio 0.8 --max-benign-rows 50000 --include-spillover-attack-negatives --max-spillover-negative-rows 5000 --output-json python/model/infilteration_routed_specialist_s3_mixed50k_spillover5k.json`

结果：

- 产物：[infilteration_routed_specialist_s3_mixed50k_spillover5k.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/infilteration_routed_specialist_s3_mixed50k_spillover5k.json:1)
- `train summary.family_counts`：
  - `Benign = 55000`
  - `Infilteration = 2104`
  - spillover 攻击样本共 `5000`
    - `DDoS attacks-LOIC-HTTP = 4732`
    - `SSH-Bruteforce = 169`
    - `DoS attacks-GoldenEye = 68`
    - 其余 family 为个位数
- `test_routed.roc_auc = 0.5798738496015244`
- `test_routed.average_precision = 0.13846646791520154`
- `test_routed.benign_alert_rate = 0.16460226717482654`
- `test_routed.infilteration_detection_rate = 0.1165180467091295`
- `test_routed.bot_alert_rate = 0.0`
- `test_full_linked.known_attack_fnr_improvement = 0.014731955771896454`
- `test_full_linked.alert_fpr_delta = 0.01346433151643156`

与 `S2 mixed_hard_negative` 的对比：

- `test_routed.roc_auc`：`0.5540 -> 0.5799`
- `test_routed.infilteration_detection_rate`：`0.1013 -> 0.1165`
- `known_attack_fnr_improvement`：`0.01282 -> 0.01473`
- `alert_fpr_delta`：`0.013456 -> 0.013464`

结论：

- `S3` 证明 spillover attack negative 是有效的：
  - routed 子空间排序进一步改善
  - 端到端 `Known Attack FNR` 净收益小幅提升
  - `alert_fpr_delta` 基本不变
- 但 `S3` 的收益增幅仍然较小，未接近 `A9 ≈ 0.02409` 的历史最好水平
- 因此当前主瓶颈仍然不是负类设计，而是 routed 子空间下 `Infilteration` 正类信号不足
- 下一步应进入 `S4`，优先考虑：
  - routed `Infilteration` 的受限过采样
  - 或针对 `Infilteration` 的轻量目标加权
  - 且继续保持 `S3` 这套负类构造不变，避免再次丢失归因能力

### A14. `S4` 正类增强实验（保持 `S3` 负类构造不变）

目标：

- 在不改 `S3` 负类构造的前提下，只增强 routed `Infilteration` 正类信号
- 验证“正类样本量不足”与“训练损失强调不足”哪个更接近当前主瓶颈

实现变更：

- 扩展 [python/infilteration_routed_specialist_baseline.py](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/infilteration_routed_specialist_baseline.py:1)
- 新增参数：
  - `--infilteration-oversample-factor`
  - `--attack-weighting-strategy`
  - `--target-attack-family-weight`
- 保持 `S3` 的以下设定不变：
  - `mixed_hard_negative`
  - `spillover attack negative`
  - 同一份 routed manifest

执行命令：

- `S4 over2x`
  - `./.venv/bin/python python/infilteration_routed_specialist_baseline.py --manifest data/tmp_phase3/infilteration_routed_manifest_a6/manifest.json --algorithm xgboost --benign-sampling-strategy mixed_hard_negative --hard-negative-ratio 0.8 --max-benign-rows 50000 --include-spillover-attack-negatives --max-spillover-negative-rows 5000 --infilteration-oversample-factor 2 --output-json python/model/infilteration_routed_specialist_s4_mixed50k_spillover5k_over2x.json`
- `S4 weight2x`
  - `./.venv/bin/python python/infilteration_routed_specialist_baseline.py --manifest data/tmp_phase3/infilteration_routed_manifest_a6/manifest.json --algorithm xgboost --benign-sampling-strategy mixed_hard_negative --hard-negative-ratio 0.8 --max-benign-rows 50000 --include-spillover-attack-negatives --max-spillover-negative-rows 5000 --attack-weighting-strategy target_family_boost --target-attack-family-weight 2.0 --output-json python/model/infilteration_routed_specialist_s4_mixed50k_spillover5k_weight2x.json`

结果：

`S3 baseline`：

- `test_routed.roc_auc = 0.5798738496015244`
- `test_routed.infilteration_detection_rate = 0.1165180467091295`
- `test_full_linked.known_attack_fnr_improvement = 0.014731955771896454`
- `test_full_linked.alert_fpr_delta = 0.01346433151643156`

`S4 over2x`：

- 产物：[infilteration_routed_specialist_s4_mixed50k_spillover5k_over2x.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/infilteration_routed_specialist_s4_mixed50k_spillover5k_over2x.json:1)
- `train_infilteration_rows = 4208`
- `test_routed.roc_auc = 0.5534426996418689`
- `test_routed.infilteration_detection_rate = 0.11796178343949044`
- `test_full_linked.known_attack_fnr_improvement = 0.01492537313432836`
- `test_full_linked.alert_fpr_delta = 0.014954704069586655`

`S4 weight2x`：

- 产物：[infilteration_routed_specialist_s4_mixed50k_spillover5k_weight2x.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/infilteration_routed_specialist_s4_mixed50k_spillover5k_weight2x.json:1)
- `train_infilteration_rows = 2104`
- `test_routed.roc_auc = 0.5679755901922572`
- `test_routed.infilteration_detection_rate = 0.1124416135881104`
- `test_full_linked.known_attack_fnr_improvement = 0.014216176138744721`
- `test_full_linked.alert_fpr_delta = 0.015500474300319533`

对比结论：

- `S4 over2x`：
  - 端到端 `known_attack_fnr_improvement` 略高于 `S3`
  - 但 `alert_fpr_delta` 也同步恶化约 `0.00149`
  - routed `roc_auc` 反而低于 `S3`
- `S4 weight2x`：
  - routed 端与端到端都不如 `S3`
  - 且 `alert_fpr_delta` 更差

阶段性判断：

- 正类增强方向是有信号的，尤其是受限过采样
- 但当前 `2x` 过采样带来的收益不足以覆盖额外告警面积成本
- `target_family_boost 2x` 不建议继续作为主路径
- 当前最佳可保留版本仍是 `S3`

下一步建议：

- 若继续推进 `S4`，不应继续加大力度
- 更合理的是做更轻量的正类增强对照，例如：
  - `1.5x` 左右的受限过采样
  - 或保持过采样不变，改成更严格的 routed validation 阈值搜索
- 在没有更好证据前，当前 routed 专项子模型的工作基线仍应维持在 `S3`

### A15. `S4` 轻量过采样对照（`1.25x` / `1.5x`）

目标：

- 在确认 `2x` 过采样过重后，验证更保守的正类增强是否能保住 `S3` 的告警面积，同时略微抬升端到端净收益

实现变更：

- 将 [python/infilteration_routed_specialist_baseline.py](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/infilteration_routed_specialist_baseline.py:1) 的 `--infilteration-oversample-factor` 从整数倍扩展为浮点倍率
- 采用“保留原始 routed `Infilteration` 全量样本 + 按比例有放回补样”的实现，而不是整数倍全量重复

执行命令：

- `S4 over1.25x`
  - `./.venv/bin/python python/infilteration_routed_specialist_baseline.py --manifest data/tmp_phase3/infilteration_routed_manifest_a6/manifest.json --algorithm xgboost --benign-sampling-strategy mixed_hard_negative --hard-negative-ratio 0.8 --max-benign-rows 50000 --include-spillover-attack-negatives --max-spillover-negative-rows 5000 --infilteration-oversample-factor 1.25 --output-json python/model/infilteration_routed_specialist_s4_mixed50k_spillover5k_over1p25x.json`
- `S4 over1.5x`
  - `./.venv/bin/python python/infilteration_routed_specialist_baseline.py --manifest data/tmp_phase3/infilteration_routed_manifest_a6/manifest.json --algorithm xgboost --benign-sampling-strategy mixed_hard_negative --hard-negative-ratio 0.8 --max-benign-rows 50000 --include-spillover-attack-negatives --max-spillover-negative-rows 5000 --infilteration-oversample-factor 1.5 --output-json python/model/infilteration_routed_specialist_s4_mixed50k_spillover5k_over1p5x.json`

结果：

`S3 baseline`：

- `test_full_linked.known_attack_fnr_improvement = 0.014731955771896454`
- `test_full_linked.alert_fpr_delta = 0.01346433151643156`

`S4 over1.25x`：

- 产物：[infilteration_routed_specialist_s4_mixed50k_spillover5k_over1p25x.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/infilteration_routed_specialist_s4_mixed50k_spillover5k_over1p25x.json:1)
- `train_infilteration_rows = 2630`
- `test_routed.roc_auc = 0.5881588115797876`
- `test_routed.infilteration_detection_rate = 0.1110828025477707`
- `test_full_linked.known_attack_fnr_improvement = 0.014044249594360805`
- `test_full_linked.alert_fpr_delta = 0.014213016320129168`

`S4 over1.5x`：

- 产物：[infilteration_routed_specialist_s4_mixed50k_spillover5k_over1p5x.json](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/infilteration_routed_specialist_s4_mixed50k_spillover5k_over1p5x.json:1)
- `train_infilteration_rows = 3156`
- `test_routed.roc_auc = 0.6530750047253557`
- `test_routed.infilteration_detection_rate = 0.10980891719745223`
- `test_full_linked.known_attack_fnr_improvement = 0.013883068459000891`
- `test_full_linked.alert_fpr_delta = 0.013799190540782269`

对比结论：

- `1.25x` 和 `1.5x` 都比 `2x` 更温和，告警面积恶化明显收敛
- 但两者都没有超过 `S3`
  - `known_attack_fnr_improvement` 均低于 `S3`
  - `alert_fpr_delta` 均高于 `S3`
- `1.5x` 虽然 routed `roc_auc` 更高，但没有转化为更好的端到端净收益

阶段性判断：

- 轻量过采样比 `2x` 更合理，但当前证据仍不足以替代 `S3`
- routed `Infilteration` 正类增强并非完全无效，但至少在当前 `xgboost + S3` 负类构造下，收益不足以覆盖额外告警成本
- 因此 `S4` 当前应视为：
  - 方向已验证
  - 但暂无优于 `S3` 的可保留版本

当前保留结论：

- routed 专项子模型的工作基线继续保持为 `S3`
- 若后续继续推进，应优先考虑：
  - 更严格的 routed validation 阈值搜索
  - 或新的模型/校准方式
  - 而不是继续在线性范围内微调过采样倍率
