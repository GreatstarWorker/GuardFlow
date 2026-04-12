# GuardFlow 开发任务 - Engine1 Infilteration FNR 模型效果攻坚

## 1. 架构目标与验收指标 (Architecture Goals and Metrics)
在双引擎架构的 Phase 1.2 阶段，主防线 (Engine 1) 对于 `Infilteration` 家族的 Known Attack FNR 高达 95%+。本次攻坚任务的目标是通过“先诊断后重训”的特征工程门控闭环，寻找真正高区分度的时序与活跃度流特征，并在必要时将 Engine 1 的职责收敛为“高置信已知攻击拦截”，由 Engine 2 承接 `suspect` 区间样本的补召回与异常判定。

### 原始核心指标与门控标准（保留用于结项变更对比）：
*   **单特征 AUC 门槛 (Original Target Value)**：新增特征在 `Benign vs Infilteration` 上的单特征 AUC 必须 **> 0.55**。
*   **专项模型 FNR 门槛 (Original Target Value)**：轻量级 `Benign vs Infilteration` 专项诊断模型的漏报率必须 **< 80%**。
*   **全局主防线指标 (Original Target Value)**：仅在通过门控后触发的全量重训中，要求最终主防线的 `Known Attack FNR` **<= 3%**，且 `FPR` **<= 5%**。

### 当前执行版核心指标与门控标准（2026-04-12 调整）：
*   **单特征 AUC 门槛 (Current Target Value)**：新增特征在 `Benign vs Infilteration` 上的单特征 AUC 必须 **> 0.55**。
*   **专项模型 FNR 门槛 (Current Target Value)**：轻量级 `Benign vs Infilteration` 专项诊断模型的漏报率必须 **< 80%**。
*   **Engine 1 高置信拦截指标 (Current Target Value)**：`score >= engine1_high_threshold` 的 `block FPR` 必须 **<= 5%**。
*   **双引擎端到端指标 (Current Target Value)**：在 Engine 1 与 Engine 2 联动评估中，`Known Attack FNR` 应 **<= 5%**，后续收敛目标为 **<= 3%**。
*   **双引擎告警面积指标 (Current Target Value)**：端到端 `alert/suspect rate` 应 **<= 40%**，后续收敛目标为 **<= 20%**。

### 指标调整说明：
*   保留原始指标用于结项时输出“指标变更幅度与影响分析”报告，不作为当前 Phase 3 的唯一执行口径。
*   当前执行版指标采用双阈值真实语义：`high_threshold` 负责高置信拦截，`low_threshold ~ high_threshold` 负责 `suspect` 路由，`score < low_threshold` 进入 Engine 2。
*   现阶段若 `Engine 1` 已满足 `block FPR <= 5%`，但仍需通过 Engine 2 才能把 `Known Attack FNR` 压到目标范围，则视为符合双引擎职责设计。

**测试协议说明**：
在特征诊断门控阶段，只选取测试/验证集中的 `Benign` 与 `Infilteration` 类别作为对象，排开其他攻击族的干扰。若特征增益门控未通过，不触发主模型的整轮训练。进入全量重训后，离线评估必须同时输出 `Engine 1 block FPR`、`Engine 1 suspect/alert rate`、`Engine 2 routed detection rate` 与 `end-to-end Known Attack FNR`，禁止再将 `low_threshold` 下的告警面积直接等价为最终拦截误报率。

## 2. 核心设计与决策管线 (Core Design and Pipeline)
本次方案采取严谨的**三步走策略**：
1.  **特征补齐**：在 Go 采集端提取完整的 IAT 极值与标准差、Active/Idle 周期统计、包长极值，以及方向性流量字节数（`subflow_fwd/bwd_bytes`）。
2.  **特征增益门控**：在 Python 端引入独立的特征诊断与门控机制。编写专项诊断脚本计算新特征 AUC、分布重叠程度、及 Permutation Importance。
3.  **视门控结果重训主模型**：若新特征成功将 `Infilteration` 分布推离 `Benign`，则更新训练特征集并重新走 XGBoost/LightGBM 的全量二分类训练。

## 3. 固定数据结构定义 (Fixed Schema Definitions)
新增的时序与活跃度特征在 Go 的 `features` Map 和 Python 的模型输出特征集 `FEATURE_KEYS` 中，必须采用如下固定名称：

```json
{
  "fwd_iat_min": "float",
  "fwd_iat_max": "float",
  "fwd_iat_std": "float",
  "bwd_iat_min": "float",
  "bwd_iat_max": "float",
  "bwd_iat_std": "float",
  "active_mean": "float",
  "active_max": "float",
  "active_min": "float",
  "active_std": "float",
  "idle_mean": "float",
  "idle_max": "float",
  "idle_min": "float",
  "idle_std": "float",
  "subflow_fwd_bytes": "float",
  "subflow_bwd_bytes": "float",
  "fwd_pkt_len_max": "float",
  "fwd_pkt_len_min": "float",
  "bwd_pkt_len_max": "float",
  "bwd_pkt_len_min": "float"
}
```

## 4. 实施阶段划分 (Implementation Phases)
*   **Phase 0：环境准备与分支创建**
    - 创建用于特征补齐的新分支，由于是针对双引擎的改进，必须从 `feature/dual-engine-architecture` 拉取新分支。
*   **Phase 1：Go 与 Python 端的特征补齐**
    - 在 Go 的 `collector.go` 中导出 IAT 与包长极值，补充 Active/Idle 超时计算逻辑。
    - 在 Python 的 `train_model.py` 中更新 `SOURCE_FEATURE_MAP` 映射关系。
*   **Phase 2：特征增益门控专项诊断**
    - 编写诊断脚本对新增特征提取 `Benign vs Infilteration` 数据，进行 AUC、分布图和重要性评估。
*   **Phase 3：主防线模型重训与双引擎评估验证**
    - 门控通过后，带上新特征重新在全量训练集上完成 Engine1 训练闭环，并按双阈值真实语义完成 Engine1 + Engine2 联动验收。
*   **Phase 4：手工测试、代码 Review 与合并**
    - 编写《特征效果人工诊断及测试指南》。
    - 提供抓包测试指南，以及合并回 `feature/dual-engine-architecture` 的流程。
