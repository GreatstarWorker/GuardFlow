# GuardFlow 检测模块升级双引擎架构 - 设计方案

## 1. 架构目标与指标重构
目前的单模型（纯 Isolation Forest 无监督检测）和现有的 8 个包级透传特征绝对无法支撑严苛的商业级指标，且跨天泛化能力极差。为打破这一瓶颈，本方案提出“有监督分类模型 + 无监督异常检测模型”的双引擎混合架构 (Hybrid Dual-Engine Architecture)，并要求底层数据采集必须升级为真实的流级聚合特征。

弃用容易失真的“系统总准确率 (Accuracy)”作为核心验收标准，转而关注以下三项绝对指标：
1. **系统总误报率 (System FPR)**：≤ 5%（核心防线与兜底防线的综合误报）。
2. **已知攻击漏报率 (Known Attack FNR)**：≤ 3%（核心防线对已见过的攻击的漏报）。
3. **未知攻击检测率 (Unknown Attack Detection Rate)**：**目标值 ≥ 80%**。在留出攻击族测试中，无监督兜底防线对从未见过的攻击的检出率，且须在 FPR ≤ 5% 的前提下测得。
   * **测试协议说明**：采用 Leave-One-Attack-Family-Out (LOAFO) 交叉验证法。即在每次模型训练时，从训练集中彻底剔除某一特定攻击族（例如所有 Web Attack 流量），训练完成后，在评估阶段仅输入该类未知攻击族及正常的业务流量，以此严格验证无监督兜底引擎对真正“零日/未知”攻击的发现和捕获能力。

## 2. 核心设计：双引擎流水线与融合逻辑

流量检测流水线设计为级联（Cascade）决策结构，其决策边界如下：

### 2.1 引擎 1：有监督分类器（主防线）
*   **定位**：主力防线，识别训练集中出现过的已知攻击及正常业务流量。先做二分类，稳定后扩展至多分类。
*   **算法选型**：XGBoost 或 LightGBM。

### 2.2 引擎 2：无监督异常检测器（兜底防线）
*   **定位**：兜底防线，负责发现骗过引擎 1 的未知流量或零日攻击。
*   **算法选型**：Isolation Forest 或 Autoencoder。
*   **训练数据构造**：仅使用高置信度的纯净正常流量。

### 2.3 决策融合与判定逻辑
当一笔具备流级特征的新数据到来时：
1. **引擎 1 判定**：
   * `engine1_score >= high_threshold`（高置信度攻击）：生成 `known_attack` 告警并阻断，流程结束。
   * `low_threshold <= engine1_score < high_threshold`（灰区疑似）：标记为 `suspect_attack`，仅告警。**注意：此状态直接进入人工复核池，流程结束，不再送入引擎 2。在后续的指标统计中，`suspect_attack` 产生的正常流量误报告警会被计入“系统总误报率 (System FPR)”中；而对于真实的攻击流量，命中 `suspect_attack` 仍视为成功发现，不计入漏报。**
   * `engine1_score < low_threshold`（判定为正常）：放行至引擎 2。
2. **引擎 2 兜底**：
   * 异常分数 `> engine2_threshold`：生成 `unknown_suspect` 告警，进入人工复核。
   * 异常分数 `<= engine2_threshold`：最终判定为 `benign`，完全放行。

## 3. 数据构造与模型产物定义

### 3.1 流级特征提取要求
Go 抓取层必须实现真实流的聚合，严禁包级透传：
*   **流聚合规则**：基于五元组（SrcIP, DstIP, SrcPort, DstPort, Protocol）进行会话聚合。
*   **特征列表**：包含时长、包数、字节数、包长统计、到达时间间隔统计、TCP标志统计、速率等。

### 3.2 模型产物 (Model Bundle) 结构
废弃写死阈值，打包的模型文件必须包含完整运行上下文。模型文件反序列化后的内部必须遵循以下固定 Schema 结构：
```json
{
  "engine1_model": "<bytes/object: 训练好的有监督模型实例>",
  "engine2_model": "<bytes/object: 训练好的无监督模型实例>",
  "feature_list": [
    "flow_duration", "fwd_pkts", "bwd_pkts", "..."
  ],
  "label_mapping": {
    "0": "Benign",
    "1": "DDoS",
    "2": "PortScan"
  },
  "thresholds": {
    "engine1_high_threshold": 0.90,
    "engine1_low_threshold": 0.75,
    "engine2_anomaly_threshold": -0.50
  }
}
```

## 4. 接口与推理协议定义 (Inference Protocol)
推理服务向 Kafka (`guardflow.infer.results`) 输出的判定结果必须严格遵循以下固定 JSON Schema：
```json
{
  "id": "string (流唯一标识，如基于五元组和时间戳的散列值)",
  "ts": "string (ISO8601格式时间戳)",
  "src_ip": "string",
  "dst_ip": "string",
  "src_port": "integer",
  "dst_port": "integer",
  "protocol": "string",
  "engine1_label": "string (引擎1分类结果，如 'Benign' 或 'DDoS')",
  "engine1_score": "float (引擎1预测概率，范围0.0~1.0)",
  "engine2_score": "float | null (引擎2异常分数，若在引擎1被拦截或告警则此项为 null)",
  "final_decision": "string (枚举: known_attack, suspect_attack, unknown_suspect, benign)",
  "action": "string (枚举: block, alert, pass)",
  "reason_code": "string (触发判定的具体原因枚举，如 E1_HIGH_CONFIDENCE, E2_ANOMALY_DETECTED)"
}
```
*(注：为向下兼容旧版前端展示，实际输出中需额外保留 `is_attack` 和 `score` 字段)*

## 5. 验收指标表 (Acceptance Metrics)
*   **System FPR**: ≤ 5% (按时间切分验证，包含核心防线与兜底防线的叠加误报总计)
*   **Known Attack FNR**: ≤ 3% (按时间切分验证)
*   **Unknown Attack Detection Rate**: **目标值 ≥ 80%** (严格采用留出攻击族测试验证)

## 5.1 当前实施进展与已知风险

截至 2026-04-12，`UID:1` 已完成的部分包括：

- Go 抓包链路已从包级透传升级为五元组流级聚合，并补齐基础流统计输出。
- `python/train_model.py` 已完成监督训练管线重构，支持 `Model Bundle` 导出、独立验证集校准和阈值搜索。
- `XGBoost/LightGBM` 已在真实数据集上打通完整训练闭环。

当前最主要的未决风险集中在 `Phase 1.2` 的模型效果，而不是基础设施是否可用。已完成的真实诊断说明：

- 当前 `Known Attack FNR` 几乎完全由测试集中的 `Infilteration` 家族决定。
- 在 `FPR <= 5%` 的约束下，`Infilteration` 与 `Benign` 的分数分布高度重叠，导致主防线一旦压低误报，就会出现系统性高漏报。
- 即使单独执行 `Benign vs Infilteration` 专项训练，并进一步做正负样本平衡采样，`Infilteration FNR` 依然维持在 `90%+`。
- `Phase 2.2` 的 `LOAFO` 实测进一步确认，同样的特征瓶颈也会直接传导到兜底防线：`Bot` holdout 的未知检出率为 `0.0%`，`Infilteration` holdout 的未知检出率仅 `8.965%`，且两个 split 的 `engine2_only_detection_rate` 都为 `0.0%`。

这意味着：当前双引擎架构升级的技术风险，已经从“训练脚本能否跑通”转移为“现有流特征能否支撑目标家族的可分性”。后续继续推进时，应将“架构交付”与“模型效果攻坚”视作两个不同风险等级的工作面。

进一步说，`Phase 2.2` 没有暴露出新的独立风险源，而是对 `Phase 1.2` 结论做了更严格协议下的再次验证：

- 主防线分不清 `Infilteration`
- 兜底防线同样无法把 `Bot` / `Infilteration` 从 benign 基线中稳定拉开
- 因此问题核心仍然是当前流级特征空间的整体可分性不足，而不是双引擎串联逻辑缺失

相关诊断文档见：

- `TASKS/开发任务-(UID: 1)/phase-1.2-fnr-diagnostic.md`
- `TASKS/开发任务-(UID: 1)/phase-2.2-loafo-diagnostic.md`

## 5.2 当前阶段执行口径（2026-04-12 调整）

结合 `UID:2` 的结项结论，`UID:1` 当前阶段的主目标不再是继续阻塞在“统一模型必须先达成最终效果指标”上，而是：

1. 先使用 `UID:2` 已冻结的当前最佳成果完成 `UID:1` 的整体工程交付，验证双引擎框架、推理协议、联动链路、前后端兼容和人工复核预留通道具备可实施性。
2. 当前可直接复用的模型成果口径为：
   - 统一主基线：`A6 Engine1`
   - routed 专项子模型基线：`S3`
3. 对 `Infilteration` / `Bot` 可分性不足所暴露出的模型能力边界，不再在 `UID:1` 内继续扩展为新的模型框架设计工作，而是冻结为“已识别风险”，待当前架构交付完成后，再单独开启新的模型框架设计与效果攻坚任务。

这意味着：

- `UID:1` 继续承担双引擎架构升级主线。
- `UID:2` 的成果作为当前阶段的模型输入基线回流到 `UID:1`。
- 当前优先级是“先完成整体开发、保证框架可行”，而不是继续在 `UID:1` 内反复试探新的模型形态。
- 后续若要继续推进 routed specialist、重新定义 `Engine1/Engine2` 职责边界或改造训练目标，应另开任务跟踪，不再混入本任务的交付范围。

---

## 6. 总体任务实施与开发阶段划分

为保证主分支的稳定性，整个双引擎架构升级任务将在独立的特性分支 `feature/dual-engine-architecture` 上进行。总体实施划分为以下五个阶段：

### 阶段 0：环境准备与分支创建
*   **分支创建**：基于主分支拉取并创建 `feature/dual-engine-architecture` 特性开发分支。
*   **数据准备**：拆分为有监督训练数据集、无监督纯净基线数据集以及供本地抓包与流解析联调的 PCAP 回放样本。

### 阶段 1：基础设施重构与主防线构建（Phase 1）
*   **Go 端改造**：重写 `collector.go`，引入流聚合机制和流级特征提取逻辑。
*   **引擎 1 构建**：利用历史数据完成有监督二分类模型（Benign vs Attack）的训练与参数固化。
*   **Python 服务改造**：重构 `predictor.py`，适配新的 JSON 推理协议输出及 Model Bundle 结构解析。
*   **阶段里程碑**：通过联调与单元测试，确保 Known Attack FNR ≤ 3% 且 FPR ≤ 5%。
*   **当前阶段性结论**：`1.1` 已完成，`1.2` 的训练管线已具备完整闭环，但指标未达标；当前主要瓶颈是 `Infilteration` 在现有流特征上的可分性不足，而不是模型或校准链路缺失。

### 阶段 2：兜底防线构建与未知攻击评估（Phase 2）
*   **基线数据构建**：从验证通过的历史流量中提取高置信纯净正常流。
*   **引擎 2 构建**：完成无监督模型的训练并串联到决策融合逻辑中。
*   **评估框架**：开发基于留出攻击族测试（Leave-One-Attack-Family-Out）的独立评估工具/脚本。
*   **阶段里程碑**：双引擎调参完毕，在 FPR ≤ 5% 的约束下，确保未知攻击 Detection Rate ≥ 80%。

### 阶段 3：多分类演进与复核闭环设计（Phase 3）
*   **多分类升级**：将引擎 1 平滑升级为支持识别具体攻击类型的多分类器。
*   **复核链路预留**：完善针对 `suspect_attack` 和 `unknown_suspect` 的人工复核相关字段与本地日志落地逻辑。
*   **阶段里程碑**：多引擎多分类输出稳定，分类逻辑无误。

### 阶段 4：全量验收与分支合并
*   **集成测试**：在准生产环境中执行压力测试与端到端指标回归测试。
*   **向下兼容性验证**：验证 Web 前端能否无缝消费新架构产生的兼容字段事件。
*   **人工测试指南编制**：输出底层网卡抓包、`sudo` 权限要求以及 PCAP 回放联调验证的标准操作手册。
*   **代码 Review 与合并**：通过完整验收后，将 `feature/dual-engine-architecture` 代码合并至主分支，并建立版本 Tag 记录。

---

## 7. 当前建议的执行策略

结合当前进展与风险，建议后续工作保持一条主线推进：

1. `UID:1` 继续承担双引擎架构升级主线，先保持现有架构、协议、评估工具和阈值固化链路稳定可复用。
2. 当前阶段直接采用 `UID:2` 已冻结的 `A6 Engine1 + S3 routed specialist` 作为整体开发与联调基线，优先完成工程侧剩余工作。
3. 当前不再额外拆分新的模型试验子任务；涉及模型框架重设、训练目标重构、routed specialist 深度迭代的工作，统一延后到 `UID:1` 主线交付完成后另开任务。
4. `Phase 1.2` / `Phase 2.2` 已沉淀出的评估与诊断链路继续保留；后续若新任务取得模型侧实质改进，再回流复用 `LOAFO` 框架重新验证。

这样处理的原因是：

- 架构改造已经进入可交付阶段，不应被模型效果试错完全阻断。
- `UID:2` 已经把“当前能保留什么、哪些方向不该再继续”收敛清楚，继续在 `UID:1` 内混做模型探索只会增加任务边界噪音。
- `Phase 2.2` 已证明自身问题并非新的独立缺陷，而是 `Phase 1.2` 特征瓶颈的延伸，不值得再拆一层任务管理复杂度。
- 当前最有价值的下一步，是先把双引擎工程框架按现有最佳基线交付出来；更强区分度的流特征建设与模型专项验证，应在后续新任务中单独推进。
