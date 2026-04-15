# 细粒度分类：安全与一致性保障机制

为确保细粒度攻击分类特性的稳定性和安全性，在现有设计基础上，明确以下四大前置防线与一致性校验要求。这些机制必须在实施阶段严格落地。

## 1. Python 推理服务出站结果白名单拦截 (Outbound Whitelist)
在推理结果推送至 `guardflow.infer.results` (Kafka) 之前，必须在 Python 侧实施**硬性拦截校验**。
- **机制**：在 `predictor.py` 的最终输出构建阶段，校验即将返回的 `attack_type` 字段是否严格属于 `taxonomy.json` 中定义的所有允许值 (Canonical Keys) 集合，或者是否为预期的回退值 (`attack_uncertain`, `unknown_anomaly`)。
- **行为**：如果由于子模型逻辑错误或未处理的边缘情况导致产生了未知的标签，当前记录必须强制退化（Fallback）为 `attack_uncertain`，并同时触发一个 Error 级别的日志告警，以防止脏数据污染 Go 后端或破坏前端展示。

## 2. ModelBundle 四大核心字段预检 (Preflight)
为了防止不完整的模型包被意外部署上线，ModelBundle 加载时的预检 (Preflight) 必须强制验证细分类特性引入的四个新增显式字段：
- `attack_classifier_model`: 必须校验其是否存在（可以是 None，表示阶段一无分类器，但对象结构中不能缺少该字段的声明）。如果存在且不为 None，应进一步校验其是否具备可调用的推理方法（如 `predict_proba`）。
- `attack_classifier_feature_keys`: 必须是列表类型。如果提供（不为空），必须验证其所有的特征名都是主模型特征集合 `active_feature_keys` 的子集。
- `attack_classifier_label_mapping`: 必须是字典格式 (Map)。
- `attack_classifier_thresholds`: 必须存在，并包含合理配置（例如包含 `default` 置信度阈值）。

## 3. 非法 Mapping 配置 Fail-Fast 机制
针对 ModelBundle 中的类别映射配置，实施严格的 Fail-Fast 策略，避免加载错误的映射表上线运行：
- **机制**：在服务启动 (Initialization/Preflight) 阶段，读取模型包内的 `attack_classifier_label_mapping` 配置。
- **行为**：遍历该映射表的所有 value (即子模型预测的目标标签)，并与系统全局的 `taxonomy.json` (Single Source of Truth) 中的允许 Canonical Key 集合进行比对。
- **触发**：若发现任何一个目标标签不在 taxonomy 允许列表中，系统**必须立即拒绝启动 (Fail-Fast)** 并抛出致命错误。这可以防止因为模型打包错误或 taxonomy 漂移导致的线上静默失败。

## 4. Taxonomy 生成物强一致性校验 (Consistency Check)
由于我们采用脚本派生策略（从 `taxonomy.json` 生成 Go 和 TS 代码）以规避跨域构建问题，必须确保开发和测试流程中生成物与源文件保持绝对一致。
- **机制**：在测试验证阶段（例如 Python 单测或构建脚本中），包含对 taxonomy 派生物的一致性断言。
- **行为**：校验生成脚本输出的 Go/TS/JSON 副本是否与项目根目录的 `taxonomy.json` 数据一致。如果不一致（即开发者修改了根 JSON 但忘记运行同步脚本），系统必须直接阻断测试或构建流程，提示需要重新运行 `sync_taxonomy.sh`。