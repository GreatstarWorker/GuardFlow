# 设计方案 - 细粒度攻击类型分类

## 1. 架构目标与核心指标 (Architecture Goals and Metrics)

**核心目标**：构建并跑通 GuardFlow 系统的细粒度归因流水线链路，并验证前端对于具体已知攻击类型（如 Infilteration, DoS 等）的级联展示能力。（注意：阶段 1 主要侧重于**架构解耦、链路打通与 Mock 子模型注入验证**。本阶段暂不承诺真实子模型的线上召回与精确分类效果，真实的高精度分类器训练将在后续迭代中接入）。

*   **测试协议与适用范围 (Test Protocols & Scope)**：
    *   **适用范围**：本次细粒度归因仅针对被引擎 1（二分类核心）判定为高置信度 `known_attack` 的流量生效。
    *   **自动化测试**：Python/Go 单测、不依赖 sudo 的 Seed JSONL 数据回放测试、前端编译校验。
    *   **人工测试**：涉及底层网卡级抓包和 PCAP 流放的端到端验证，一律转为纯人工测试步骤。
*   **边缘状态/灰度区处理逻辑 (Edge Cases)**：
    *   `suspect_attack` (引擎 1 低置信度攻击)：阶段 1 暂不进行细粒度归因，默认路由并输出为泛攻击类型 `attack_uncertain`。不计入细分类的 False Negative。
    *   `unknown_suspect` (引擎 2 判定异常)：默认路由为 `unknown_anomaly`。
    *   **子模型缺失或异常**：若 ModelBundle 中未嵌入子模型或子模型推理置信度低于阈值，流量将安全回退（Fallback）为 `attack_uncertain`。该行为不影响整体引擎 1 的二分类防线（拦截决策不变），**不对二分类 FPR/FNR 指标产生影响（目标值：维持基线）**。

## 2. 核心设计与数据流转 (Core Design and Pipeline)

采用**级联子模型架构 (Cascade Submodel Architecture)**：
二分类检测决策 + 可选攻击家族归因。

1.  **二分类引擎 (Engine 1)** 判断流量为 `known_attack`。
2.  **子模型路由**：将该条数据路由至“攻击类型分类子模型”。
3.  **细粒度预测**：子模型输出具体的 Canonical Key（如 `dos_hulk`）及置信度。
4.  **回退机制 (Fallback)**：若置信度不达标、子模型缺失或引发异常，记录类型回退至基础的 `attack_uncertain`。

## 3. 固定数据契约定义 (Fixed Schema Definitions)

### 3.1 推理结果 Kafka 消息体契约 (`InferResult`)
推送到 `guardflow.infer.results` 的消息体必须遵循统一稳定的 Canonical Key。
```json
{
  "attack_type": "dos_hulk",  // 必须是 Canonical Key 白名单中的值，或者回退值 attack_uncertain / unknown_anomaly
  "final_decision": "known_attack",
  "action": "block",
  "reason_code": "E1_HIGH_CONFIDENCE"
}
```
*(注意：阶段 1 暂不加入 `attack_type_confidence` 独立字段)*

### 3.2 ModelBundle 契约定义
子模型及相关元数据作为 ModelBundle 的显式字段（阶段 1 采取“嵌入同包”策略）。
```json
// 示意结构，Python 代码中作为 bundle 对象的属性
{
  "attack_classifier_model": "Any | None", // 嵌入同包的分类器模型对象 (阶段1为最小可行或Mock对象)
  "attack_classifier_feature_keys": ["feature_1", "feature_2"], // 子集特征列表，为空则默认复用 active_feature_keys
  "attack_classifier_label_mapping": {
    "0": "dos_hulk",
    "1": "bot"
  },
  "attack_classifier_thresholds": {
    "default": 0.85
  }
}
```

### 3.3 全局 Taxonomy 映射表 (TS/Python/Go 共享契约)
为防止 taxonomy 漂移，系统将在项目根目录新增一个统一的 `taxonomy.json` 作为 **单一事实来源 (Single Source of Truth)**。为解决跨语言运行和前端构建限制，将通过同步脚本将其派生分发：
*   **Python 侧**：在 Preflight 校验时，根据配置的 `TAXONOMY_PATH` 环境变量或工程绝对路径读取该文件来校验子模型输出契约。
*   **Go 侧**：在构建时或初始化前通过脚本将 JSON 生成为 `internal/model/taxonomy_generated.go` 中的允许 Key 集合，作为 `NormalizeAttackType` 的校验白名单依据。未知 Key 一律回退至 `attack_uncertain`。
*   **Frontend 侧**：脚本将其复制/生成为 `web/src/generated/taxonomy.json`，规避 Vite 跨根目录编译限制，前端直接导入并作为 Helper 的数据源。
```json
[
  { "key": "dos_hulk", "label": "DoS Hulk", "family": "DoS", "color": "color-dos", "fallback": "attack_uncertain" },
  { "key": "dos_slowhttptest", "label": "DoS SlowHTTPTest", "family": "DoS", "color": "color-dos", "fallback": "attack_uncertain" },
  { "key": "bot", "label": "僵尸网络 (Botnet)", "family": "Botnet", "color": "color-bot", "fallback": "attack_uncertain" },
  { "key": "infilteration", "label": "内网渗透 (Infilteration)", "family": "Infilteration", "color": "color-infilteration", "fallback": "attack_uncertain" },
  { "key": "brute_force", "label": "暴力破解 (Brute Force)", "family": "Brute Force", "color": "color-brute", "fallback": "attack_uncertain" },
  { "key": "attack_uncertain", "label": "已知攻击待确认", "family": "Generic Attack", "color": "color-warning", "fallback": "attack_uncertain" },
  { "key": "unknown_anomaly", "label": "未知异常 (Unknown)", "family": "Unknown Threat", "color": "color-unknown", "fallback": "unknown_anomaly" }
]
```

## 4. 安全与一致性保障机制 (Security & Consistency Guardrails)

基于 [`docs/fine_grained_security_and_consistency_guardrails.md`](../../docs/fine_grained_security_and_consistency_guardrails.md) 中定义的标准，实施以下四大防线：
1. **Python 出站白名单拦截**：`predictor.py` 输出 Kafka 消息前必须校验 `attack_type` 是否在 Canonical Key 白名单内，非法值降级为 `attack_uncertain` 并告警。
2. **ModelBundle 四大核心字段预检**：Preflight 阶段必须严格校验 `attack_classifier_model`, `attack_classifier_feature_keys`, `attack_classifier_label_mapping`, `attack_classifier_thresholds` 的存在性与数据类型合法性。
3. **非法 Mapping Fail-Fast**：Preflight 期间必须遍历子模型的标签映射，一旦发现映射目标不在全局 Taxonomy 允许列表中，立即阻止启动抛出致命错误。
4. **生成物强一致性检查**：在自动化测试流水线中，通过脚本比对或重新生成比对，阻断因为 taxonomy 派生物与源文件 (`taxonomy.json`) 脱节引发的错误。

## 5. 实施阶段 (Implementation Phases)

*   **Phase 0**: 环境准备与基础数据。建立新分支，定义 `taxonomy.json`，并编写跨端同步分发脚本与一致性检查。
*   **Phase 1**: 契约定义、子模型注入与后端实现。更新训练脚本注入最小可行/Mock子模型；Python 推理端应用白名单拦截、四大核心字段预检与 mapping Fail-Fast；Go 在 Ingest 数据入口 (Kafka 和 Seed Loader 处，在记录 Alert Log 之前) 通过生成的白名单进行 `NormalizeAttackType` 数据归一化改写。
*   **Phase 2**: 前端统一展示 Helper。引入分发到工程内部的 Taxonomy 数据，在 Vue 项目中实现统一映射与按 Family 聚合逻辑。
*   **Phase 3**: 全面测试验证。包含三端单测（前端编译、Go 单元测试、Python pytest）、一致性检查断言、提供手工 PCAP 与 Seed 流水线联调指南。
*   **Phase 4**: 架构评估与扩充。本地代码自审，准备提交描述和发起合并流程。