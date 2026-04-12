# GuardFlow 开发任务进度 - Engine1 Infilteration FNR 模型效果攻坚 (UID: 2)

> 最后更新: 2026-04-12
> 当前状态: 🟨 进行中（Phase 0、Phase 1、Phase 2.1 已完成；Phase 3.1 已完成 A1-A6 探索并转入双引擎职责重构；Phase 4 未开始）

## 文件导航

```text
GuardFlow/
├── internal/
│   └── capture/
│       └── collector.go                 🟨 补充IAT、Active/Idle及方向性特征
├── python/
│   ├── train_model.py                   🟨 双验证集阈值搜索与双引擎评估口径
│   ├── eval_framework.py                🟨 双阈值 / Engine2 联动评估
│   └── feature_diagnostic.py            ✅ 新增特征增益诊断与AUC计算门控脚本
└── TASKS/
    └── 开发任务-(UID: 2)/
        ├── proposal.md                  ✅ 已保留原始指标并切换到当前执行版指标
        ├── engine1_engine2_design.md    ✅ 新增 UID: 2 专项双引擎设计方案
        └── plan.md                      🟨 同步执行计划与验收口径
```

---

## Phase 0: 环境准备与分支创建

### [x] 0.1 准备特性开发分支
**描述**: 基于双引擎架构分支创建用于本次 Infilteration 特征攻坚的分支。
**文件**: 无
**预计耗时**: 5 分钟
**依赖**: 无
**验收标准**:
- [x] 执行 `git checkout feature/dual-engine-architecture` 切换到基准分支。
- [x] 执行 `git checkout -b feature/infilteration-fnr-optimization` 创建攻坚分支。
- [x] 确认通过 `git branch` 显示当前所处分支正确。
**完成时间**: 2026-04-12
**备注**: 已按要求从 `feature/dual-engine-architecture` 创建 `feature/infilteration-fnr-optimization`，后续合并目标也是 `feature/dual-engine-architecture`，不涉及 `main`。

---

## Phase 1: Go 与 Python 端的特征补齐

### [x] 1.1 导出已计算的统计极值与补齐方向性特征
**描述**: 在 Go 采集端导出已计算的包长、IAT 极值与标准差，并输出方向性流量字节数。
**文件**: `internal/capture/collector.go`
**预计耗时**: 30 分钟
**依赖**: 0.1
**验收标准**:
- [x] 在 `toFlowRecord` 的 `features` 中新增 `fwd_pkt_len_max`, `fwd_pkt_len_min`, `bwd_pkt_len_max`, `bwd_pkt_len_min` 字段输出。
- [x] 在 `toFlowRecord` 的 `features` 中新增 `fwd_iat_max`, `fwd_iat_min`, `fwd_iat_std`, `bwd_iat_max`, `bwd_iat_min`, `bwd_iat_std` 字段输出。
- [x] 在 `features` 中新增 `subflow_fwd_bytes`, `subflow_bwd_bytes` 的输出。
**完成时间**: 2026-04-12
**备注**: 开始执行时已发现 `subflow_fwd_bytes` / `subflow_bwd_bytes` 先前已存在，本次已补齐 `fwd/bwd_pkt_len_{max,min}` 与 `fwd/bwd_iat_{max,min,std}` 输出，并通过 `go test ./...` 验证。

### [x] 1.2 实现 Active/Idle 周期计算
**描述**: 在 Go 采集端引入基于 5 秒空闲阈值的活跃度时序计算。
**文件**: `internal/capture/collector.go`
**预计耗时**: 45 分钟
**依赖**: 1.1
**验收标准**:
- [x] 在 `flowSession` 引入 `activeStats`, `idleStats` 和对应的时间记录变量。
- [x] 在 `consume` 中添加 5 秒超时切分逻辑，记录活跃时长和空闲时长。
- [x] 在 `toFlowRecord` 输出 `active_mean`, `active_max`, `active_min`, `active_std`。
- [x] 在 `toFlowRecord` 输出 `idle_mean`, `idle_max`, `idle_min`, `idle_std`。
**完成时间**: 2026-04-12
**备注**: Active/Idle 切分阈值复用采集器 `idleTimeout`（默认 5 秒），并新增单元测试覆盖同一流内长间隔触发的 active/idle 统计输出；已通过 `go test ./...` 验证。

### [x] 1.3 同步升级 Python 训练特征映射
**描述**: 使得新增的高维度时序与活跃度特征能够进入模型训练管线。
**文件**: `python/train_model.py`
**预计耗时**: 15 分钟
**依赖**: 1.2
**验收标准**:
- [x] 将新特征名添加到 `SOURCE_FEATURE_MAP` 字典和 `FEATURE_KEYS` 列表中。
**完成时间**: 2026-04-12
**备注**: 已补齐 `fwd/bwd_pkt_len_{max,min}`、`fwd/bwd_iat_{max,min,std}`、`active_*`、`idle_*`、`subflow_fwd/bwd_bytes` 的训练映射，并更新 `test_train_model.py`、`test_eval_framework.py` 的样本列；已通过 `./.venv/bin/python -m pytest python/tests/test_train_model.py` 与 `./.venv/bin/python -m pytest python/tests/test_eval_framework.py`。

---

## Phase 2: 特征增益门控专项诊断

### [x] 2.1 编写并运行特征增量诊断脚本
**描述**: 开发轻量级脚本，计算新特征对于 Benign 和 Infilteration 的区分度并绘制重叠情况，阻断无增益的训练。
**文件**: `python/feature_diagnostic.py`
**预计耗时**: 1.5 天
**依赖**: 1.3
**验收标准**:
- [x] 脚本能够过滤出仅包含 `Benign` 和 `Infilteration` 的数据集。
- [x] 针对新增特征计算单特征 ROC AUC 值。
- [x] 训练轻量模型（如随机森林或决策树）输出 Permutation Importance 或 Feature Importance。
- [x] 验证必须存在新特征 AUC > 0.55 或专项模型 FNR 降至 80% 以下才算通过诊断。
**完成时间**: 2026-04-12
**备注**: 已新增 `python/feature_diagnostic.py` 与 `python/tests/test_feature_diagnostic.py`。脚本复用训练特征映射，仅保留 `Benign`/`Infilteration` 样本，输出单特征 AUC、分布摘要、ExtraTrees 轻量模型 FNR/FPR/AUC 与 Permutation Importance，并支持 `--max-rows-per-class` 采样上限。已执行 `./.venv/bin/python python/feature_diagnostic.py --input-data 'data/cic-ids2018/raw/Processed Traffic Data for ML Algorithms/Thursday-01-03-2018_TrafficForML_CICFlowMeter.csv' 'data/cic-ids2018/raw/Processed Traffic Data for ML Algorithms/Friday-02-03-2018_TrafficForML_CICFlowMeter.csv' --max-rows-per-class 20000 --output-json python/model/infilteration_feature_diagnostic.json`，结果显示 `best_feature_auc=0.56168304`、`diagnostic_model_fnr=0.3456666667`，门控通过。

---

## Phase 3: 主防线模型重训与双引擎评估验证

### [ ] 3.1 运行全量 XGBoost/LightGBM 重训并完成双引擎职责校准
**描述**: 门控通过后，携带全部生效特征完成 Engine1 重训，并按双阈值真实语义验证 Engine1 高置信拦截与 Engine2 routed 补召回的联动效果。
**文件**: `python/train_model.py`, `python/eval_framework.py`
**预计耗时**: 1 天
**依赖**: 2.1
**验收标准**:
- [ ] 执行模型训练脚本生成包含新特征的 `Model Bundle`。
- [ ] 独立验证集校准完成，且 `validation_high` 不再是纯 benign 集，必须同时约束 future benign 与 held-out `Infilteration`。
- [ ] 输出双引擎分层指标：`engine1_block_fpr`、`engine1_alert_fpr`、`engine2_routed_*`、`end_to_end_known_attack_fnr`。
- [ ] 证明 `Engine1 block FPR <= 5%`，且双引擎端到端 `Known Attack FNR <= 5%`；收敛目标为 `<= 3%`。
- [ ] 证明双引擎 `alert/suspect rate <= 40%`；收敛目标为 `<= 20%`。
**完成时间**: 
**备注**: 已执行两轮全量评估路径重训：
1. `xgboost` 产物 `python/model/guardflow_xgboost_fnr_opt.pkl` / `python/model/guardflow_xgboost_fnr_opt_metadata.json`，结果 `roc_auc=0.8335894823`、`system_fpr=0.9998620581`、`known_attack_fnr=0.0000322362`。
2. `lightgbm` 产物 `python/model/guardflow_lightgbm_fnr_opt.pkl` / `python/model/guardflow_lightgbm_fnr_opt_metadata.json`，结果 `roc_auc=0.7966923405`、`system_fpr=0.9998670560`、`known_attack_fnr=0.0000537270`。
3. 修正 `train_model.py` 后，基于独立验证集重跑三段式 `xgboost`：
   - `python/model/guardflow_xgboost_phase3_v2.pkl`：将 `Wednesday-28-02-2018` 整天作为验证集，阈值恢复到正常量级（`high=0.5082350782`、`low=0.4732039400`），但由于训练集不再包含 `Infilteration`，测试中的 `Infilteration` 被视为 unknown，无法用于 `known_attack_fnr` 验收。
   - `python/model/guardflow_xgboost_phase3_v3.pkl`：将 `Wednesday-28-02-2018` 分层拆分为训练/验证子集后，结果 `roc_auc=0.2113231376`、`system_fpr=1.0`、`known_attack_fnr=0.0`、`known_attack_high_confidence_fnr=0.9777784941`。说明 `high_threshold=0.5284603744` 时 benign FPR 已降至约 2.26%，但大量 `Infilteration` 只落在 `low/high` 区间，导致低阈值下全量 benign 告警、高阈值下已知攻击高漏报。
   - `python/model/guardflow_xgboost_phase3_v4.pkl`：在验证集中加入更靠近测试期的 `Friday-23-02-2018` benign 日后，结果仍为 `roc_auc=0.1860254842`、`system_fpr=1.0`、`known_attack_fnr=0.0`、`known_attack_high_confidence_fnr=0.9487229081`。
4. A6 双验证集 + Engine2 联动结果已整理至 `phase3_1_attempt_log.md`：`engine1_block_fpr` 已接近 0，`end_to_end_known_attack_fnr` 已降至约 `4.03%`，但 `end_to_end_alert_fpr` 仍约 `92.2%`，说明问题已从“阈值量级错误”转变为“Engine1 OOT 分数塌缩与职责错位”。
当前结论是：Phase 3.1 已完成 A1-A6 的探索，不应再把 Engine1 当作单模型最终解。当前执行方案已切换为“Engine1 高置信拦截 + Engine2 routed 补召回”的双引擎口径，后续应按 [engine1_engine2_design.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/TASKS/开发任务-(UID:%202)/engine1_engine2_design.md:1) 进入 A7 验证集重构、`Infilteration` family-aware 重采样/加权和双引擎联动验收。训练脚本默认会回写 `config.json`，由于模型未达标，已将配置恢复到原始 `model_sha256`。

---

## Phase 4: 手工测试、代码 Review 与合并

### [ ] 4.1 编写人工测试与特征验证指南
**描述**: 为测试人员提供特征抽取、双引擎指标复现和 `block/alert/pass` 决策验证的手工确认步骤。
**文件**: `docs/feature_diagnostic_guide.md`
**预计耗时**: 30 分钟
**依赖**: 3.1
**验收标准**:
- [ ] 提供如何使用 Go 采集器跑单一 PCAP 并提取 JSON 看特征输出的命令行指南。
- [ ] 提供如何复现 Phase 2 单特征 AUC 诊断的操作指南。
- [ ] 提供如何复现 `engine1_block_fpr`、`end_to_end_known_attack_fnr`、`alert/suspect rate` 的离线验证步骤。
- [ ] 提供如何手工核对 `known_attack`、`suspect_attack`、`unknown_suspect`、`benign` 四类最终判定的操作指南。
**完成时间**: 
**备注**: 

### [ ] 4.2 代码 Review 与分支合并
**描述**: 将攻坚阶段修改的代码、双引擎职责重构文档和评估口径合并回双引擎架构主线分支。
**文件**: 无
**预计耗时**: 15 分钟
**依赖**: 4.1
**验收标准**:
- [ ] 确认所有改动已经 Commit (`git status` clean)。
- [ ] 切换回 `feature/dual-engine-architecture` 分支。
- [ ] 执行 `git merge --no-ff feature/infilteration-fnr-optimization`。
- [ ] 确认 `proposal.md`、`engine1_engine2_design.md`、`plan.md` 三份任务文档已对齐。
**完成时间**: 
**备注**: 

---

## 任务依赖关系图

```text
Phase 0 (环境准备与分支创建)
└─ 0.1 准备特性开发分支

Phase 1 (Go 与 Python 端的特征补齐)
├─ 1.1 导出已计算的统计极值与补齐方向性特征 (依赖 0.1)
├─ 1.2 实现 Active/Idle 周期计算 (依赖 1.1)
└─ 1.3 同步升级 Python 训练特征映射 (依赖 1.2)

Phase 2 (特征增益门控专项诊断)
└─ 2.1 编写并运行特征增量诊断脚本 (依赖 1.3)

Phase 3 (主防线模型重训与双引擎评估验证)
└─ 3.1 运行全量 XGBoost/LightGBM 重训并完成双引擎职责校准 (依赖 2.1)

Phase 4 (手工测试、代码 Review 与合并)
├─ 4.1 编写人工测试与特征验证指南 (依赖 3.1)
└─ 4.2 代码 Review 与分支合并 (依赖 4.1)
```

---

- [ ] Phase 3.1 待按双引擎职责重构进入 A7
