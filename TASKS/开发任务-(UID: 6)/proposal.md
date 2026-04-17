# 真实细粒度攻击分类器训练与接入设计方案

> 当前状态：已完成（本地验证通过 / 已合并 main）

## 0. 最终落地结果

本方案已按设计完成落地，最终结果如下：

- 已完成 `Engine1 -> Engine2 -> attack_classifier_model` 三段产物的重新训练与组装
- 默认运行时 bundle 已切换为 `python/model/guardflow.pkl`
- 默认 `MODEL_SHA256` 已同步到 `config.json`
- 第三模型已从占位 `MockAttackClassifier` 替换为真实 `XGBClassifier`
- 首版支持集固定为 `ddos_hoic`、`ddos_loic_http`、`dos_hulk`、`ftp_bruteforce`、`ssh_bruteforce`
- 自动化校验与人工验证均已完成，相关记录已归档

补充说明：

- 在 Phase 5.2 中额外发现并修复了运行时对 numpy `predict_proba` 返回值的真值判断问题
- 修复后已通过定向回归测试与人工验证

## 1. 架构目标与指标

**核心目标**：
在保持现有 `Engine1 -> Engine2 -> attack_classifier_model` 三段式语义不变的前提下，重新训练 `Engine1`，接入真实的第三模型 `attack_classifier_model`，让系统能够对高置信攻击流量输出可信的细粒度 `attack_type`，并对未支持或低置信攻击安全回退到 `attack_uncertain`。

**核心指标与目标值**：

- `supported_family_top1_accuracy >= 90%`
- `ood_attack_false_family_rate <= 5%`
- `high_confidence_coverage` 尽可能高
- `ood_attack_uncertain_rate` 保持在合理高位

**测试协议**：

- 离线测试：使用 `engine1_score >= engine1_high_threshold` 的支持家族样本评估分类准确率；使用独立 OOD 攻击集评估误贴标率和拒判回退能力。
- 自动化测试：执行 `./.venv/bin/python -m pytest python/tests`、`go test ./...`、`cd web && npm run type-check`。
- 手动测试：涉及抓包、`sudo`、端到端启动和前后端联动的验证全部转为人工测试。

**适用范围与边界**：

- 第三模型只作用于 `engine1_score >= engine1_high_threshold` 且进入 `known_attack` 分支的样本。
- `engine1_low_threshold <= engine1_score < engine1_high_threshold` 的样本保持为 `suspect_attack`，不进入 `Engine2`，也不进入第三模型。
- `engine1_score < engine1_low_threshold` 的样本才 routed 到 `Engine2`，其 `final_decision` 为 `unknown_suspect`，`attack_type` 为 `unknown_anomaly`。
- 第三模型的封闭集输出仅覆盖首版明确支持的攻击类型；未支持或低置信样本必须回退为 `attack_uncertain`。

## 2. 核心设计与 Pipeline

**Pipeline 流程**：

1. **Engine1 主判定**：
   - `engine1_score >= engine1_high_threshold` -> `known_attack`
   - `engine1_low_threshold <= engine1_score < engine1_high_threshold` -> `suspect_attack`
   - `engine1_score < engine1_low_threshold` -> routed 到 `Engine2`

2. **高置信攻击细分类**：
   - 仅 `known_attack` 分支调用 `attack_classifier_model.predict_proba()`
   - 若最高类别概率低于 `attack_classifier_thresholds.default`，输出 `attack_uncertain`
   - 若映射失败、特征异常或模型调用异常，输出 `attack_uncertain`
   - 若满足阈值，则从 `attack_classifier_label_mapping` 映射为合法 taxonomy canonical key

3. **低置信与异常处理**：
   - `suspect_attack` 统一输出 `attack_uncertain`
   - `Engine2` 命中时，`final_decision=unknown_suspect`，`attack_type=unknown_anomaly`

**核心决策边界**：

第三模型是**封闭集分类器**。它只负责对“强特征、样本充分、并已纳入支持列表”的攻击类型输出明确标签；对所有未支持、低置信、或分布外攻击，统一回退为 `attack_uncertain`。

## 3. 标签策略与 Taxonomy 扩展边界

### 3.1 允许扩展 taxonomy

本任务接受同步扩展 `taxonomy.json` 与前端生成产物，以支持第一版真实细粒度分类需要的 canonical key。第三模型不再被强制限制在当前 5 个攻击 key 内。

### 3.2 第一版标签映射原则

第一版优先覆盖“强特征且样本充足”的攻击类型，并采用原始标签到 canonical key 的稳定映射。至少包括：

- `DoS attacks-Hulk` -> `dos_hulk`
- `DoS attacks-SlowHTTPTest` -> `dos_slowhttptest`
- `FTP-BruteForce` -> `ftp_bruteforce`
- `SSH-Bruteforce` -> `ssh_bruteforce`

可分性分析若证明成立，可继续纳入：

- `DDOS attack-HOIC` -> `ddos_hoic`
- `DDoS attacks-LOIC-HTTP` -> `ddos_loic_http`
- `DDOS attack-LOIC-UDP` -> `ddos_loic_udp`
- `DoS attacks-GoldenEye` -> `dos_goldeneye`
- `DoS attacks-Slowloris` -> `dos_slowloris`
- `Bot` -> `bot`

### 3.3 `brute_force` 语义调整

当前任务不再把第一版 `brute_force` 语义绑定到样本稀薄的 `Brute Force -Web` / `Brute Force -XSS`。第一版暴力破解细分类优先以：

- `FTP-BruteForce`
- `SSH-Bruteforce`

作为可落地的强特征攻击类型，并通过新增 canonical key 接入前后端。

## 4. 核心契约与 Schema 定义

**ModelBundle / metadata 契约要点**：

- `thresholds` 必须使用当前 Predictor 已支持的字段名：
  - `engine1_high_threshold`
  - `engine1_low_threshold`
  - `engine2_anomaly_threshold`
- `label_mapping` 仍是模型标签语义映射，保持当前二分类约定：
  - `"0": "Benign"`
  - `"1": "Attack"`
- `attack_classifier_feature_keys` 必须是 `active_feature_keys` 的子集
- `attack_classifier_label_mapping` 的值必须全部出现在扩展后的 `taxonomy.json` 中
- `attack_classifier_thresholds` 第一版仅使用 `{"default": float}`

**metadata 示例结构**：

```json
{
  "label_mapping": {
    "0": "Benign",
    "1": "Attack"
  },
  "thresholds": {
    "engine1_high_threshold": 0.85,
    "engine1_low_threshold": 0.30,
    "engine2_anomaly_threshold": 0.72
  },
  "attack_classifier_feature_keys": ["packet_len_max", "flow_iat_std"],
  "attack_classifier_label_mapping": {
    "0": "dos_hulk",
    "1": "ftp_bruteforce",
    "2": "ssh_bruteforce"
  },
  "attack_classifier_thresholds": {
    "default": 0.65
  },
  "attack_classifier_supported_types": [
    "dos_hulk",
    "ftp_bruteforce",
    "ssh_bruteforce"
  ],
  "attack_classifier_validation_metrics": {
    "supported_family_top1_accuracy": 0.92
  },
  "attack_classifier_ood_metrics": {
    "ood_attack_false_family_rate": 0.04
  }
}
```

## 5. 实施阶段

### Phase 1: 训练前数据集分析

- 明确区分三类数据用途：
  - 原始 train/test 数据：用于支持家族候选分析、第三模型样本构造
  - `a6/a7 validation`：仅用于 `Engine1` / `Engine2` 阈值与 routed 语义复核
  - baseline benign 数据：用于主链路训练与异常检测校准
- 产出 `docs/attack_family_feasibility_report.md`
- 确定首版 `SUPPORTED_ATTACK_TYPES`
- 明确新增 taxonomy canonical key 及前端显示语义

### Phase 2: Engine1 与 Engine2 重训

- 使用现有主训练脚本重新训练 `Engine1`
- 重新确定 `engine1_high_threshold` / `engine1_low_threshold`
- 连带产出与新 routed 分布一致的 `Engine2`

### Phase 3: 第三模型数据提取与训练

- 使用新 `Engine1` 回放训练/验证数据
- 提取：
  - `engine1_score >= engine1_high_threshold` 且原始标签属于 `SUPPORTED_ATTACK_TYPES` 的支持家族数据
  - 攻击样本但不属于 `SUPPORTED_ATTACK_TYPES` 的 OOD 攻击数据
- 训练真实多分类模型
- 基于 OOD 攻击集搜索默认拒判阈值

### Phase 4: Taxonomy 与前端接入

- 更新 `taxonomy.json`
- 同步更新 `web/src/generated/taxonomy.json`
- 校验前端 `attack_type` 显示、family、颜色和 fallback 逻辑

### Phase 5: 统一模型打包与验证

- 将三段模型与完整契约字段写入新 bundle
- 更新 metadata 与 `config.json` 中的 `model_sha256`
- 执行自动化验证
- 补充人工测试指南并完成端到端手动验证

## 6. 验收标准

1. 新 bundle 能通过 Predictor preflight，并可正常启动
2. 第三模型至少支持 `N >= 2` 个强特征攻击类型
3. 支持家族识别率达到 `supported_family_top1_accuracy >= 90%`
4. OOD 攻击误贴标率满足 `ood_attack_false_family_rate <= 5%`
5. 扩展后的 taxonomy 与前端展示逻辑保持一致，无运行时协议破坏
6. 抓包与 `sudo` 相关验证全部以人工测试指南形式交付
