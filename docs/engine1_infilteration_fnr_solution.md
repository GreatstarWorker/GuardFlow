# Engine1 模型效果攻坚：Infilteration FNR 高优候选实验方案

**日期**: 2026-04-12
**相关任务**: UID: 1, Phase 1.2
**文档定位**: 下一轮最高优先级实验方案（非已确认解决方案）

## 1. 背景与现况

在 Phase 1.2 的双引擎检测架构升级中，当前主防线（引擎 1，有监督二分类模型）在满足 `FPR <= 5%` 的硬性约束下，**已知攻击漏报率（Known Attack FNR）高达 95%+**。

根据现有的真实实验诊断（`docs/dual-engine-current-status-and-roadmap-2026-04-12.md`），当前的高 FNR 几乎完全是由测试集中的 `Infilteration`（渗透攻击）家族贡献的。核心原因在于：在现有的特征空间下，`Infilteration` 与 `Benign`（正常流量）的数据分布高度重叠，特征区分度严重不足。

目前成本最高的环节并不是修改代码，而是在缺乏高辨识度特征的情况下，盲目进行高成本的整轮模型训练与试错。因此，下一步的行动必须建立在**“先证明增益，再投入重训”**的原则之上。

## 2. 核心假设与代码断层分析

**核心假设**：
`Infilteration` 攻击（如内网渗透、木马外联、Beaconing 行为）与正常业务流量最显著的区别在于“时序模式”（到达时间间隔 IAT 的极值与波动）和“活跃/空闲周期”（Active/Idle time）。如果模型能“看”到这些完整的时序分布，分离度将得到提升。

审查当前的数据集、Go 采集端（`internal/capture/collector.go`）与 Python 训练端（`python/train_model.py`）发现：

1. **原始数据具备这些特征**：`data/cic-ids2018/raw/` 的原始 CSV 文件中存在 `Fwd/Bwd IAT Max/Min/Std` 和 `Active/Idle Mean/Max/Min/Std` 等高优特征。
2. **Go 采集端存在计算与输出断层**：
   - **部分已计算未输出**：当前的 `statsTracker` 已经支持计算 `std/var/min/max`。但 `fwdPktLen/bwdPktLen` 缺少 `min/max` 输出；`fwdIAT/bwdIAT` 仅输出了 `mean`，缺失了关键的 `min/max/std/var`。
   - **核心逻辑缺失**：Go 代码中完全缺失了基于空闲超时切分的 `Active`（活跃）和 `Idle`（空闲）周期追踪逻辑。
3. **Python 训练端未接入**：`train_model.py` 的特征白名单（`SOURCE_FEATURE_MAP`）没有映射上述时序、活跃度及部分方向性特征（如 `subflow_fwd/bwd_bytes`），导致模型未能利用这些潜在的高价值信号。

## 3. 高优候选实验方案（三步走策略）

基于以上判断，这**不是一个直接重训的方案**，而是一个包含严格诊断门控的增量实验计划。

### 方案 A：特征补齐（高优执行）
在 Go 采集端和 Python 训练管线中，同步补充并对齐以下潜在的高价值流特征：
- **高价值时序特征 (高优)**：`fwd_iat_min/max/std/var`, `bwd_iat_min/max/std/var`
- **活跃/空闲特征 (高优)**：`active_mean/max/min/std`, `idle_mean/max/min/std`
- **方向性缺失特征 (必须补)**：`subflow_fwd_bytes`, `subflow_bwd_bytes`，以及视原始数据情况补充 `fwd_header_len`, `bwd_header_len`, `fwd_seg_size_avg`, `bwd_seg_size_avg`。
- **包长极值特征 (中优)**：`fwd_pkt_len_min/max`, `bwd_pkt_len_min/max`

### 方案 B：建立“特征增益门控”（关键拦截点）
特征代码补齐后，**严禁直接进行完整的 XGBoost/LightGBM 重训**。必须先通过以下轻量级专项诊断：
1. **单特征 AUC 验证**：计算新增特征在 `Benign vs Infilteration` 任务上的单特征 ROC AUC。
2. **分布重叠检查**：绘制关键新特征的分布图，直观确认 `Infilteration` 是否被推离 `Benign` 尾部。
3. **小规模专项模型对照**：仅使用 `Benign vs Infilteration` 数据训练一版轻量模型，并输出 `Feature Importance` / `Permutation Importance`，筛除看似合理但毫无信号的“伪特征”。

**通过门控的硬性标准**：
- 必须有新增特征的单特征 AUC 明显高于 **`0.55`**。
- 或专项诊断模型的 FNR 能够实质性降至 **`80%` 以下**（当前为 90%+）。

### 方案 C：主模型重训（视门控结果触发）
只有当方案 B 证明了新特征切实带来了分离度增益后，才触发完整的 Phase 1.2 验收闭环：
1. 更新全量特征集。
2. 运行 XGBoost / LightGBM 在全家族数据上的训练。
3. 进行验证集校准，确认 `Known Attack FNR <= 3%` 且 `FPR <= 5%` 是否达成。

## 4. 阶段性结论

- **当前定性**：这是一个方向正确、优先级合理的高优候选方案，而非已经确认能一击必杀的解决方案。
- **当前核心矛盾**：解决问题的成本不在于改几行特征代码，而在于避免无增益的整轮训练。
- **最佳执行路径**：**“补高价值流特征 -> 执行专项诊断门控 -> 视明确增益再整轮重训”**。
