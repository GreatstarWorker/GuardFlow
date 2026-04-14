# GuardFlow 开发任务进度 - Engine1 Infilteration FNR 模型效果攻坚 (UID: 2)

> 最后更新: 2026-04-12
> 当前状态: ✅ 已完成（以当前成果结项：保留 `A6 Engine1 + S3 routed 专项子模型` 作为本任务最终成果；后续模型迭代方案另开新任务推进）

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
        ├── go_no_go.md                  ✅ 已固化阶段性 Go/No-Go 裁决
        ├── infilteration_specialist_training_plan.md
        │                               ✅ 已新增 routed 专项子模型训练改造方案
        └── plan.md                      ✅ 已完成结项收口与当前成果冻结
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

### [x] 3.1 保留 A6 基线并完成 routed 专项子模型增强的阶段性收敛
**描述**: 门控通过后，不再继续逼统一 Engine1 单独达成原始总指标，而是保留 `A6 Engine1` 作为当前主基线，并完成 routed `Infilteration` 专项子模型的可行性验证、训练改造和阶段性收敛判断。本阶段以“冻结当前最优可保留成果，模型迭代另开新任务”为收口方式。
**文件**: `python/train_model.py`, `python/eval_framework.py`
**预计耗时**: 1 天
**依赖**: 2.1
**验收标准**:
- [x] 保留 `A6 Engine1` 作为当前统一主基线，并确认其 `engine1_block_fpr` 已满足当前执行版硬门槛。
- [x] 完成 A7 双验证集、双引擎评估口径和专项子模型联动框架落地。
- [x] 完成 A8-A10，证明专项子模型适合作为 routed 二级判定器，但继续缩触发范围收益有限。
- [x] 生成 routed 专项训练 manifest，作为专项子模型新训练入口。
- [x] 完成 routed 子空间重训基线（S1），并与 A9 联动结果做并排比较。
- [x] 完成 hard negative / spillover negative 增强（S2/S3），并得出当前最佳可保留工作基线为 `S3`。
- [x] 完成正类增强试探（S4），确认当前继续线性微调训练策略的收益已明显下降。
- [x] 形成阶段性失败结论与重分析建议，并确定本任务以当前成果结项。
**完成时间**: 2026-04-12
**备注**: 已执行两轮全量评估路径重训：
1. `xgboost` 产物 `python/model/guardflow_xgboost_fnr_opt.pkl` / `python/model/guardflow_xgboost_fnr_opt_metadata.json`，结果 `roc_auc=0.8335894823`、`system_fpr=0.9998620581`、`known_attack_fnr=0.0000322362`。
2. `lightgbm` 产物 `python/model/guardflow_lightgbm_fnr_opt.pkl` / `python/model/guardflow_lightgbm_fnr_opt_metadata.json`，结果 `roc_auc=0.7966923405`、`system_fpr=0.9998670560`、`known_attack_fnr=0.0000537270`。
3. 修正 `train_model.py` 后，基于独立验证集重跑三段式 `xgboost`：
   - `python/model/guardflow_xgboost_phase3_v2.pkl`：将 `Wednesday-28-02-2018` 整天作为验证集，阈值恢复到正常量级（`high=0.5082350782`、`low=0.4732039400`），但由于训练集不再包含 `Infilteration`，测试中的 `Infilteration` 被视为 unknown，无法用于 `known_attack_fnr` 验收。
   - `python/model/guardflow_xgboost_phase3_v3.pkl`：将 `Wednesday-28-02-2018` 分层拆分为训练/验证子集后，结果 `roc_auc=0.2113231376`、`system_fpr=1.0`、`known_attack_fnr=0.0`、`known_attack_high_confidence_fnr=0.9777784941`。说明 `high_threshold=0.5284603744` 时 benign FPR 已降至约 2.26%，但大量 `Infilteration` 只落在 `low/high` 区间，导致低阈值下全量 benign 告警、高阈值下已知攻击高漏报。
   - `python/model/guardflow_xgboost_phase3_v4.pkl`：在验证集中加入更靠近测试期的 `Friday-23-02-2018` benign 日后，结果仍为 `roc_auc=0.1860254842`、`system_fpr=1.0`、`known_attack_fnr=0.0`、`known_attack_high_confidence_fnr=0.9487229081`。
4. A6 双验证集 + Engine2 联动结果已整理至 `phase3_1_attempt_log.md`：`engine1_block_fpr` 已接近 0，`end_to_end_known_attack_fnr` 已降至约 `4.03%`，但 `end_to_end_alert_fpr` 仍约 `92.2%`，说明问题已从“阈值量级错误”转变为“Engine1 OOT 分数塌缩与职责错位”。
当前结论已更新为：
1. Phase 3.1 已完成 `A1-A10`。
2. 不再把统一 `Engine1` 当作单模型最终解。
3. 当前主方向固定为：`A6 Engine1 + 更强的 routed Infilteration 专项子模型`。
4. `A9` 已证明 routed 二级判定器存在净收益，`A10` 已证明继续收窄触发范围收益有限，因此下一步不再优先改联动逻辑，而是按 [infilteration_specialist_training_plan.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/TASKS/开发任务-(UID:%202)/infilteration_specialist_training_plan.md:1) 进入专项子模型训练策略改造。
5. 后续已完成 `S1-S4`：
   - `S1` routed 子空间重训基线不通过
   - `S2` hard negative 验证方向成立
   - `S3` spillover attack negative 成为当前最佳可保留 routed specialist 基线
   - `S4` 正类增强仅带来有限局部改善，未能超过 `S3`
6. 本任务最终以当前成果结项：
   - 统一主基线：`A6 Engine1`
   - routed 专项子模型基线：`S3`
   - 阶段性失败与重分析结论见 [phase_failure_reanalysis.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/TASKS/开发任务-(UID:%202)/phase_failure_reanalysis.md:1)
   - 后续模型迭代方案另开新任务推进
训练脚本默认会回写 `config.json`，由于模型未达标，已将配置恢复到原始 `model_sha256`。

---

## Phase 4: 手工测试、代码 Review 与合并

### [x] 4.1 编写人工测试与特征验证指南
**描述**: 为测试人员提供特征抽取、双引擎指标复现和 `block/alert/pass` 决策验证的手工确认步骤。
**文件**: `docs/feature_diagnostic_guide.md`
**预计耗时**: 30 分钟
**依赖**: 3.1
**验收标准**:
- [x] 提供如何使用 Go 采集器跑单一 PCAP 并提取 JSON 看特征输出的命令行指南。
- [x] 提供如何复现 Phase 2 单特征 AUC 诊断的操作指南。
- [x] 提供如何复现 `engine1_block_fpr`、`end_to_end_known_attack_fnr`、`alert/suspect rate` 的离线验证步骤。
- [x] 提供如何手工核对 `known_attack`、`suspect_attack`、`unknown_suspect`、`benign` 四类最终判定的操作指南。
**完成时间**: 2026-04-12
**备注**: 已新增 [docs/feature_diagnostic_guide.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/docs/feature_diagnostic_guide.md:1)，用于复核当前结项成果，不再要求评审者继续推进模型迭代。

### [x] 4.2 代码 Review 与结项归档
**描述**: 完成任务文档、设计文档、尝试记录、阶段性失败结论与人工验证指南的收口归档，明确本任务以当前成果结项，后续模型迭代另开任务。
**文件**: `TASKS/开发任务-(UID: 2)/*.md`, `docs/feature_diagnostic_guide.md`
**预计耗时**: 15 分钟
**依赖**: 4.1
**验收标准**:
- [x] 确认 `proposal.md`、`engine1_engine2_design.md`、`plan.md`、`go_no_go.md`、`current_status_summary.md` 已对齐到同一结项口径。
- [x] 明确当前最终成果为 `A6 Engine1 + S3 routed specialist`。
- [x] 明确当前开发分支以阶段性收敛结项，后续模型迭代方案另开新任务。
**完成时间**: 2026-04-12
**备注**: 本任务未执行分支合并动作；当前工作区仍存在其他未收口改动，集成与合并不在本次结项范围内。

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
└─ 3.1 保留 A6 基线并完成 routed 专项子模型增强的阶段性收敛 (依赖 2.1)

Phase 4 (手工测试、代码 Review 与结项归档)
├─ 4.1 编写人工测试与特征验证指南 (依赖 3.1)
└─ 4.2 代码 Review 与结项归档 (依赖 4.1)
```

---

- [x] 本任务已按当前成果结项：`A6 Engine1 + S3 routed 专项子模型`
- [x] 后续模型迭代方案另开新任务推进
