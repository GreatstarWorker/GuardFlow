# GuardFlow 混合检测双引擎架构设计方案

## 1. 架构目标与指标重构
目前的单模型（纯 Isolation Forest 无监督检测）和现有的 8 个包级透传特征**绝对无法支撑**严苛的商业级指标，且跨天泛化能力极差。为打破这一瓶颈，本方案提出**“有监督分类模型 + 无监督异常检测模型”的双引擎混合架构 (Hybrid Dual-Engine Architecture)**，并要求底层数据采集必须升级为真实的**流级聚合特征**。

为指导工程落地与最终验收，我们将目标指标进行拆解与重构。**弃用容易失真的“系统总准确率 (Accuracy)”作为核心验收标准**，转而关注以下三项绝对指标：

1. **系统总误报率 (System FPR)**：≤ 5%（核心防线与兜底防线的综合误报）。
2. **已知攻击漏报率 (Known Attack FNR)**：≤ 3%（核心防线对已见过的攻击的漏报）。
3. **未知攻击检测率 (Unknown Attack Detection Rate)**：≥ 80%（在留出攻击族测试中，无监督兜底防线对从未见过的攻击的检出率，且须在 FPR ≤ 5% 的前提下测得）。

---

## 2. 核心设计：双引擎流水线与融合逻辑

我们将流量检测流水线设计为**级联（Cascade）决策结构**，并明确其决策边界：

### 2.1 引擎 1：有监督分类器（主防线，负责“精确打击已知”）
*   **定位**：主力防线，识别训练集中出现过的已知攻击及正常业务流量。先做二分类（Benign vs Attack），稳定后再扩展至多分类。
*   **算法选型**：XGBoost 或 LightGBM。
*   **训练策略**：使用带有明确标签的全部已知数据进行监督学习。

### 2.2 引擎 2：无监督异常检测器（兜底防线，负责“捕获未知”）
*   **定位**：兜底防线，负责发现骗过引擎 1 的未知流量或零日攻击。
*   **算法选型**：Isolation Forest 或 Autoencoder。
*   **训练数据构造**：**仅使用高置信度的纯净正常流量**。通过引擎 1 交叉验证中连续多天被高置信度判定为 Benign 的数据，结合人工抽样复核，构建“纯净正常基线池”，严防异常流量污染。

### 2.3 决策融合与判定逻辑
当一笔具备**流级特征**的新数据到来时：
1. **引擎 1 判定**：
   * 如果 `engine1_score >= high_threshold`（高置信度攻击）：直接生成 `known_attack` 告警并阻断，流程结束。
   * 如果 `low_threshold <= engine1_score < high_threshold`（灰区疑似攻击）：标记为 `suspect_attack`，不阻断仅告警，转入人工复核池，流程结束。
   * 如果 `engine1_score < low_threshold`（判定为正常）：放行至引擎 2。
2. **引擎 2 兜底**：
   * 计算异常分数 `engine2_anomaly_score`。
   * 如果分数 `> engine2_threshold`：生成 `unknown_suspect` 告警，不阻断，进入人工复核。
   * 如果分数 `<= engine2_threshold`：最终判定为 `benign`，完全放行。

---

## 3. 数据构造与模型产物定义

### 3.1 流级特征提取要求
Go 抓取层必须实现真实流的聚合，严禁包级透传，要求如下：
* **流聚合规则**：基于五元组（SrcIP, DstIP, SrcPort, DstPort, Protocol）进行会话聚合。
* **超时机制**：设定合理的流超时时间（例如活动流 120 秒输出一次中间状态，非活动流 30 秒超时输出）。
* **特征列表**：必须包含 `flow_duration`, `fwd/bwd packet count`, `fwd/bwd bytes`, `pkt_len_mean/std/max/min`, `iat_mean/std/max`, `TCP flags 计数或比例`, `bytes_per_sec`, `pkts_per_sec` 等。

### 3.2 模型产物 (Model Bundle) 结构
废弃写死阈值，打包的模型文件（如 `guardflow_dual.pkl`）必须包含完整运行上下文：
* `engine1_model`: 训练好的监督模型实例。
* `engine2_model`: 训练好的无监督模型实例。
* `feature_list`: 训练时使用的精确特征列名顺序，用于推理时严格对齐。
* `label_mapping`: 多分类的标签映射字典。
* `thresholds`:
  * `engine1_high_threshold`: 阻断阈值。
  * `engine1_low_threshold`: 灰区告警阈值。
  * `engine2_anomaly_threshold`: 兜底告警阈值。

### 3.3 版本发布与回滚兼容策略
为保证线上稳定性，必须制定严格的模型发布与回滚标准：
* **模型包版本化**：模型产物文件名需包含版本号与 SHA256 Hash（如 `guardflow_dual_v2.1_a1b2c3.pkl`），并在配置中锁定。
* **Kafka 字段向下兼容**：在新 JSON 协议中，必须保留原有的 `is_attack` (由 `action == "block"` 决定) 和 `score` (映射为 `engine1_score` 或最终威胁得分) 字段，防止旧版前端或下游消费者反序列化报错。
* **一键回滚机制**：在线上发现系统总 FPR 突破 5% 警戒线或发生预期外误阻断时，直接通过修改环境变量 `MODEL_PATH` 重新指向上一版本模型，并重启预测服务，实现分钟级平滑回滚。

---

## 4. 接口与推理协议定义 (Inference Protocol)

废弃原有的 `score >= 0.5` 和基于 Hash 的伪随机 `attack_type` 映射。推理服务（`predictor.py`）向 Kafka (`guardflow.infer.results`) 输出的 JSON 协议必须包含：
```json
{
  "id": "flow_id_string",
  "ts": "2023-10-01T12:00:00Z",
  "src_ip": "192.168.1.10",
  "dst_ip": "10.0.0.5",
  "engine1_label": "DDoS",             
  "engine1_score": 0.95,               
  "engine2_score": null,               
  "final_decision": "known_attack",    
  "action": "block",                   
  "reason_code": "E1_HIGH_CONFIDENCE"  
}
```
*字段说明：*
* `engine1_label`: 引擎1分类结果 (Benign 或 具体攻击类)
* `engine1_score`: 引擎1预测概率
* `engine2_score`: 引擎2异常分数 (若被引擎1拦截则为 null)
* `final_decision`: 最终判定结果，枚举值: `known_attack`, `suspect_attack`, `unknown_suspect`, `benign`
* `action`: 采取动作，枚举值: `block` (阻断), `alert` (仅告警), `pass` (放行)
* `reason_code`: 触发判定的具体原因枚举（如 E1_HIGH_CONFIDENCE, E2_ANOMALY_DETECTED 等）

*注：旧版前端展示字段需在下游消费者或前端适配层进行兼容映射。*

---

## 5. 验收指标表 (Acceptance Metrics)

上线前必须提供由独立评估脚本生成的报表，满足以下条件方可上线：

| 指标维度 | 评估协议/数据集 | 达标线 | 失败判定 |
| :--- | :--- | :--- | :--- |
| **System FPR (系统误报率)** | **按时间切分 (Out-of-Time)**：用前 N 天训练，第 N+1 天的**纯正常流量**测试。 | **≤ 5%** | FPR > 5% |
| **Known Attack FNR (已知攻击漏报率)** | **按时间切分 (Out-of-Time)**：用前 N 天训练，第 N+1 天的**已知攻击类型**测试。 | **≤ 3%** | FNR > 3% |
| **Unknown Attack Detection Rate (未知检出率)**| **留出攻击族测试 (Holdout Attack Family)**：训练剔除某类攻击，测试时输入该类攻击，在设定 FPR≤5% 下的检出率。 | **≥ 80%** | 检出率 < 80% |

---

## 6. 实施阶段划分 (Implementation Phases)

为确保工程落地不走样，建议分为三个阶段稳步推进：

* **Phase 1：基础设施与监督二分类**
  * Go 侧重写 `collector.go`，实现真实的流级特征提取与超时聚合机制。
  * Python 侧实现引擎 1 的二分类（Benign vs Attack），通过跨天验证，确保 Known Attack FNR ≤ 3% 和 FPR ≤ 5%。
  * 改造 `predictor.py` 适配新的推理解析协议和 Model Bundle 结构。
* **Phase 2：无监督兜底与未知攻击评估**
  * 严格提取高置信纯净正常流，训练引擎 2。
  * 引入留出攻击族测试（Leave-One-Attack-Family-Out）专项评估框架。
  * 联合调参，实现未知攻击 Detection Rate 达标，发布第一版双引擎。
* **Phase 3：多分类与人工复核闭环**
  * 将引擎 1 从二分类稳步升级为具体攻击类型多分类。
  * 建立针对 `suspect_attack` 和 `unknown_suspect` 的人工复核数据看板/工具。
  * 实现复核标签回流与模型周期性增量重训机制。