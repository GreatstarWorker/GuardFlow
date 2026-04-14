# 强特征自动化攻击检测架构重塑方案

## 1. 架构目标与核心指标 (Architecture Goals and Metrics)

本期核心目标为降维打击，放弃全量防御，专注于具备显著统计学偏离的**强特征自动化攻击**的检测与拦截。

*   **系统级误报率 (System FPR) [目标值]**: `< 5%`（力争 `< 1%`）。
    *   **测试协议**: 在真实纯净的 Benign 数据集上，最终判定为 `block` (阻断) 或 `alert` (告警) 的比例必须低于目标值。
    *   **适用范围**: 仅针对单流或短时窗流量，不含长时窗弱特征探索。
*   **强特征已知攻击漏报率 (Strong-Feature Known Attack FNR) [目标值]**: `< 3%`。
    *   **测试协议**: 针对 DDoS (SYN/UDP/HTTP Flood)、端口扫描 (Port Scan)、暴力破解 (Brute Force) 数据集，未被判定为 `block` 且未被判定为 `alert`（即被放行 `pass`）的流量比例。
    *   **适用范围**: 仅限于强特征攻击样本。
*   **边缘状态路由逻辑**:
    *   `suspect_attack`: 引擎判定疑似攻击，动作设为 `alert`，计入 FPR（如果是正常流量）和 TPR（如果是攻击流量）。
    *   `unknown_suspect`: 引擎2（隔离森林）兜底触发的异常告警，动作设为 `alert`，计入统计与 FPR/TPR 计算同上。

## 2. 核心设计与数据流 (Core Design and Pipeline)

沿用混合双引擎架构（XGBoost + Isolation Forest），但重塑职责：
*   **引擎 1 (XGBoost 主防线)**: 专注于基于强特征（包速率、字节速率、TCP标志位等）进行高确信度的拦截，剔除低信噪比的家族（如 Infilteration）训练样本。
*   **引擎 2 (Isolation Forest 兜底防线)**: 仅使用纯净的 Benign 流量进行基线建模，通过计算高频、包长偏离引发的 `anomaly_score` 捕获未知的强特征攻击。
*   **整体流水线**: 线上流量提取流级特征 -> 引擎 1 推理 -> 若非高确信攻击 -> 引擎 2 推理 -> 融合生成决策与动作 -> 输出 SSE 事件。

## 3. 固定 Schema 定义 (Fixed Schema Definitions)

**3.1 Kafka 内部消息结构 (`guardflow.infer.results`)**
Python 推理服务输出至 Kafka 的单条推理结果：

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "properties": {
    "id": { "type": "string", "description": "唯一流标识符" },
    "final_decision": {
      "type": "string",
      "enum": ["known_attack", "suspect_attack", "unknown_suspect", "benign"],
      "description": "系统判定结论"
    },
    "action": {
      "type": "string",
      "enum": ["block", "alert", "pass"],
      "description": "执行动作"
    },
    "is_attack": {
      "type": "boolean",
      "description": "向后兼容字段，仅当 action == 'block' 时为 true"
    },
    "reason_code": {
      "type": "string",
      "enum": ["E1_HIGH_CONFIDENCE", "E1_LOW_CONFIDENCE_SUSPECT", "E1_BELOW_LOW_THRESHOLD", "E2_ANOMALY_DETECTED", "E2_BELOW_ANOMALY_THRESHOLD"],
      "description": "触发决策的具体机制"
    },
    "attack_type": {
      "type": "string",
      "description": "宏观类别标记（不作强精确承诺，如 'DDoS', 'Scan', 'Unknown'）"
    }
  },
  "required": ["id", "final_decision", "action", "is_attack", "reason_code"]
}
```

**3.2 SSE / REST API 前端输出结构**
Go 后端聚合后的事件流输出（包含统计摘要和近期判定记录）：
*   **记录字段对齐**：通过 SSE 下发的最近告警记录和日志，必须确保其包含的 `final_decision`、`action`、`reason_code` 等字段与上述 Kafka 结果严格一致。
*   **前端消费**：前端 `RecentRecordList` 等组件将直接消费这些对齐后的判定依据，而不再依赖单一的 `is_attack` 判定。

## 4. 实施阶段 (Implementation Phases)

*   **Phase 0: 环境准备与分支创建**
    *   创建开发分支，初始化并同步最新的开发环境。
*   **Phase 1: 数据集构建与提纯**
    *   需要准备包含 DDoS (SYN/UDP/HTTP Flood)、Port Scan、Brute Force 的强特征数据集。
    *   需要准备纯净无攻击行为的 Benign 数据集以供引擎2的基线建模。
    *   从所有数据集剔除 Infilteration 等低信噪比家族特征。
*   **Phase 2: 双引擎模型重训与打包**
    *   调整 XGBoost 训练策略，解绑部分阈值。
    *   基于 Benign 训练 Isolation Forest 模型。
    *   **核心约束**: 必须将 XGBoost (引擎 1)、Isolation Forest (引擎 2) 及其 Scaler 打包为**单一的 ModelBundle 文件**（如 `.pkl`），维持与当前运行时的单文件加载方式兼容。
*   **Phase 3: Python/Go/前端的全链路测试与兼容验证**
    *   对齐前后端现有的 `id` 与 `reason_code` 等字段。
    *   重点补充 Python 推理、Go 后端数据聚合（Summary）和 Vue 前端的自动化联调测试，确保新产出的最终判定状态在仪表盘上不出现断层。
*   **Phase 4: 集成验证与上线联调**
    *   线上回放发包测试（包含正常的与恶意的大流量），验证整个数据流管道以及 SSE 的输出内容。
    *   包含人工测试指南的编写。
