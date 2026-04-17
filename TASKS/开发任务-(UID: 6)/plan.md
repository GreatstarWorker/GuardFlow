# 真实细粒度攻击分类器训练与接入执行计划

> 最后更新日期: 2026-04-17
> 当前状态: 已完成（本地验证通过 / 已合并 main）

## 核心文件导航

```text
GuardFlow/
├── docs/
│   ├── attack_family_feasibility_report.md
│   └── real_attack_classifier_manual_test_guide.md
├── python/
│   ├── train_model.py
│   ├── tests/
│   └── model/
├── taxonomy.json
└── web/
    └── src/generated/taxonomy.json
```

## 任务拆解

### Phase 1: 训练前数据集分析

### [x] 1.1 明确数据来源与用途
**描述**: 梳理第三模型训练、`Engine1/Engine2` 阈值验证、baseline benign 校准各自的数据来源，避免复用错误验证集。  
**文件**: `docs/attack_family_feasibility_report.md`  
**预计耗时**: 20 分钟  
**依赖**: 无  
**验收标准**:
- [x] 在文档中明确区分原始 train/test、`a6/a7 validation`、baseline benign 三类用途。
- [x] 明确 `a6/a7 validation` 仅用于 `Engine1/Engine2` 阈值和 routed 语义复核，不作为第三模型主验证集。

**完成说明**: 已新增 `docs/attack_family_feasibility_report.md`，基于仓库内 `data/train/manifest.json`、`data/test/manifest.json`、`data/baseline/manifest.json`、`data/tmp_phase3/a6_validation/manifest.json`、`data/tmp_phase3/a7_validation/manifest.json` 固化三类数据用途边界，并明确 `a6/a7 validation` 只用于 `Engine1/Engine2` 阈值与 routed 语义复核。

### [x] 1.2 候选攻击类型可分性分析
**描述**: 基于现有特征和原始标签分布，筛选首版可支持的强特征攻击类型。  
**文件**: `docs/attack_family_feasibility_report.md`, 相关分析脚本  
**预计耗时**: 60 分钟  
**依赖**: 1.1  
**验收标准**:
- [x] 输出候选攻击类型的样本量、跨时间稳定性、可分性和混淆风险分析。
- [x] 明确首版 `SUPPORTED_ATTACK_TYPES`。
- [x] 明确原始标签到 canonical key 的映射规则。

**完成说明**: 已在 `docs/attack_family_feasibility_report.md` 中补充原始 `train/test` 逐文件标签分布、候选攻击类型时间覆盖、轻量平衡采样可分性实验、混淆风险分析，并将首版 `SUPPORTED_ATTACK_TYPES` 收敛为 `ftp_bruteforce`、`ssh_bruteforce`、`dos_hulk`、`ddos_hoic`、`ddos_loic_http`，同步给出原始标签到 canonical key 的映射规则。

### [x] 1.3 确认 taxonomy 扩展方案
**描述**: 为第一版新增的强特征攻击类型定义 canonical key，并同步前端展示语义。  
**文件**: `taxonomy.json`, `web/src/generated/taxonomy.json`  
**预计耗时**: 30 分钟  
**依赖**: 1.2  
**验收标准**:
- [x] 新增 canonical key 至少覆盖 `ftp_bruteforce`、`ssh_bruteforce`。
- [x] 如纳入更多强特征 DoS/DDoS 类型，同步定义 key、label、family、color、fallback。
- [x] 前端 generated taxonomy 与根 taxonomy 保持一致。

**完成说明**: 已更新 `taxonomy.json` 与 `web/src/generated/taxonomy.json`，新增 `ftp_bruteforce`、`ssh_bruteforce`、`ddos_hoic`、`ddos_loic_http`，并在 `docs/attack_family_feasibility_report.md` 中固定 label、family、color、fallback 语义，同时保留旧 key 以兼容历史展示与 seeded summary。

### Phase 2: Engine1 与 Engine2 重训

### [x] 2.1 重训 Engine1 并固化阈值
**描述**: 使用现有训练脚本重新产出 `Engine1`，得到新的高低阈值。  
**文件**: `python/train_model.py`  
**预计耗时**: 60 分钟  
**依赖**: 1.3  
**验收标准**:
- [x] 通过训练产物确认新的 `engine1_high_threshold` / `engine1_low_threshold`。
- [x] 高置信攻击分支纯度和覆盖率有明确记录。
- [x] 使用项目规范命令执行，例如 `./.venv/bin/python python/train_model.py ...`。

**完成说明**: 已在当前分支执行 `./.venv/bin/python python/train_model.py`，基于 `data/tmp_strong_feature/strong_attacks_train.csv` 与 `data/baseline/benign_only.csv` 产出新 bundle `python/model/guardflow_xgboost_real_attack_phase2_1.pkl` 及 metadata `python/model/guardflow_xgboost_real_attack_phase2_1_metadata.json`。本轮阈值固定为 `engine1_high_threshold = 0.05350119125210061`、`engine1_low_threshold = 0.05350119125210061`；在包含 `strong_attacks_test + Bot + Infilteration` 的测试集上，已知强特征攻击高置信覆盖率约 `99.9997%`，unknown 攻击进入高置信分支比例约 `0.2112%`，对应高置信分支纯度约 `99.77%`。训练时使用临时 config 副本，未提前改写项目默认 `config.json`。

### [x] 2.2 产出匹配新 routed 分布的 Engine2
**描述**: 在新的 `Engine1` 阈值语义下同步产出 `Engine2`。  
**文件**: `python/train_model.py`  
**预计耗时**: 30 分钟  
**依赖**: 2.1  
**验收标准**:
- [x] `Engine2` 与 `engine1_score < engine1_low_threshold` 的 routed 分支语义保持一致。
- [x] 验证 `unknown_suspect` / `unknown_anomaly` 语义未被破坏。

**完成说明**: 已确认 `python/model/guardflow_xgboost_real_attack_phase2_1.pkl` 内包含 `engine2_model` 与 `engine2_scaler`，对应阈值为 `engine2_anomaly_threshold = 0.47248777078742304`。metadata 显示 `engine2_routed_eval_rows = 1376518`、`engine2_routed_system_fpr = 0.009975312204427772`、`engine2_routed_unknown_attack_detection_rate = 0.0030941754986748685`，说明 `Engine2` 已与新 routed 分布对齐。另已执行 `./.venv/bin/python -m pytest python/tests/test_service.py`，确认 routed 分支仍输出 `unknown_suspect` / `unknown_anomaly` 与 `E2_ANOMALY_DETECTED` / `E2_BELOW_ANOMALY_THRESHOLD`，语义未被破坏。

### Phase 3: 第三模型数据提取与训练

### [x] 3.1 构造支持家族训练/验证集
**描述**: 使用新 `Engine1` 回放数据，只提取高置信支持家族样本。  
**文件**: `python/train_model.py` 或辅助脚本  
**预计耗时**: 45 分钟  
**依赖**: 2.2  
**验收标准**:
- [x] 持久化 `engine1_score >= engine1_high_threshold` 且原始标签属于 `SUPPORTED_ATTACK_TYPES` 的样本。
- [x] 支持家族训练集、验证集切分清晰可复现。

**完成说明**: 已新增 `python/prepare_attack_classifier_supported_manifest.py` 与单测 `python/tests/test_prepare_attack_classifier_supported_manifest.py`，并执行脚本生成 `data/tmp_real_attack_classifier/supported_manifest/manifest.json`。当前已持久化 `supported_train.csv`、`supported_validation.csv`、`supported_test.csv` 三个切分文件，分别包含 `1474144`、`315278`、`315635` 条高置信支持家族样本；标签分布严格收敛到 `ftp_bruteforce`、`ssh_bruteforce`、`dos_hulk`、`ddos_hoic`、`ddos_loic_http` 五类，切分来源固定为 `strong_attacks_{train,validation,test}.csv`，可复现。

### [x] 3.2 构造 OOD 攻击验证集
**描述**: 提取攻击样本中不属于 `SUPPORTED_ATTACK_TYPES` 的部分，用于误贴标和拒判评估。  
**文件**: `python/train_model.py` 或辅助脚本  
**预计耗时**: 30 分钟  
**依赖**: 3.1  
**验收标准**:
- [x] OOD 攻击验证集不与支持家族验证集混用。
- [x] OOD 定义、来源和切分方式在文档中可追溯。

**完成说明**: 已新增 `python/prepare_attack_classifier_ood_manifest.py` 与单测 `python/tests/test_prepare_attack_classifier_ood_manifest.py`，并执行脚本生成 `data/tmp_real_attack_classifier/ood_manifest/manifest.json`。当前 OOD validation 固定来源为 `data/test/Thursday-01-03-2018_TrafficForML_CICFlowMeter.csv` 中的 `Infilteration` `93063` 条，OOD test 固定来源为 `data/test/Friday-02-03-2018_TrafficForML_CICFlowMeter.csv` 中的 `Bot` `286191` 条；与 Phase 3.1 的 `supported_validation.csv` 标签集合无交集，未发生混用。

### [x] 3.3 训练第三模型并搜索拒判阈值
**描述**: 训练真实多分类模型，并基于 OOD 验证集确定 `attack_classifier_thresholds.default`。  
**文件**: `python/train_model.py`  
**预计耗时**: 60 分钟  
**依赖**: 3.2  
**验收标准**:
- [x] 记录 `supported_family_top1_accuracy`。
- [x] 记录 `ood_attack_false_family_rate`。
- [x] 记录最终 `attack_classifier_thresholds.default` 的选择依据。
- [x] 第一版模型对象满足现有 pickle / `train_model.py` 反序列化兼容约束。

**完成说明**: 已新增 `python/train_attack_classifier_model.py` 与单测 `python/tests/test_train_attack_classifier_model.py`，并基于 `supported_manifest` / `ood_manifest` 训练出真实第三模型 `python/model/guardflow_attack_classifier_phase3_3.pkl`。当前 metadata 记录的核心结果为：`attack_classifier_thresholds.default = 0.9996706247329712`、validation `supported_family_top1_accuracy = 0.9999840839349606`、validation `ood_attack_false_family_rate = 0.04119850187265917`。模型对象已通过 `pickle.load` 验证，类型为原生 `XGBClassifier`，并具备 `predict_proba`。

### Phase 4: Taxonomy、Bundle 与自动化验证

### [x] 4.1 更新训练产物与 Bundle 契约
**描述**: 将三段模型和完整攻击分类契约字段打包到新 bundle 中。  
**文件**: `python/train_model.py`, `python/model/*`, `config.json`  
**预计耗时**: 30 分钟  
**依赖**: 3.3  
**验收标准**:
- [x] bundle 包含 `attack_classifier_model`
- [x] bundle 包含 `attack_classifier_feature_keys`
- [x] bundle 包含 `attack_classifier_label_mapping`
- [x] bundle 包含 `attack_classifier_thresholds`
- [x] metadata 补充支持类型和验证指标
- [x] `config.json` 中 `model_sha256` 已同步更新

**完成说明**: 已新增 `python/assemble_real_attack_bundle.py` 与单测 `python/tests/test_assemble_real_attack_bundle.py`，同时扩展 `python/train_model.py` 以支持从真实第三模型 artifact 加载 `attack_classifier_model` 契约。随后已执行组装命令，将 `python/model/guardflow_xgboost_real_attack_phase2_1.pkl` 与 `python/model/guardflow_attack_classifier_phase3_3.pkl` 合并为新的默认 bundle `python/model/guardflow.pkl`，并生成对应 metadata `python/model/guardflow_metadata.json`。最终默认 `model_sha256` 已更新为 `64ca453ffcf2668890940b51d423a0aa84efd26b1700150665c122efe1baa025`，`config.json` 已同步；metadata 现已包含 `attack_classifier_supported_types`、validation/test 指标、OOD 指标与阈值选择依据。

### [x] 4.2 同步 taxonomy 与前端生成产物
**描述**: 将新增 canonical key 同步到 taxonomy 和前端 generated 文件。  
**文件**: `taxonomy.json`, `web/src/generated/taxonomy.json`  
**预计耗时**: 20 分钟  
**依赖**: 4.1  
**验收标准**:
- [x] 新增 `ftp_bruteforce`、`ssh_bruteforce`
- [x] 若第一版支持更多类型，同步新增对应 key
- [x] 前端 `attack_type` fallback 行为保持兼容

**完成说明**: 已确认 `taxonomy.json` 与 `web/src/generated/taxonomy.json` 完全一致，当前均包含 `ftp_bruteforce`、`ssh_bruteforce`、`ddos_hoic`、`ddos_loic_http` 等第一版支持集 key，并保留 `attack_uncertain` / `unknown_anomaly` 等兼容 fallback key。为避免 4.3 的 Go 校验出现 generated allowlist 漂移，本阶段还执行了 `./scripts/sync_taxonomy.sh`，同步更新 `internal/model/taxonomy_generated.go`。现有 `web/src/utils/taxonomy.ts` 与 `internal/model/taxonomy.go` 的 fallback 语义未发生变化，历史泛化标签和未知 key 仍会回退到 `attack_uncertain` 或 `unknown_anomaly`。

### [x] 4.3 自动化校验
**描述**: 运行 Python、Go 和前端静态校验，确保契约兼容。  
**文件**: `python/tests`, Go 包测试, `web/`  
**预计耗时**: 20 分钟  
**依赖**: 4.2  
**验收标准**:
- [x] 执行 `./.venv/bin/python -m pytest python/tests`
- [x] 执行 `go test ./...`
- [x] 执行 `cd web && npm run type-check`
- [x] `./.venv/bin/python -m python.service.predictor --preflight` 可通过

**完成说明**: 已执行 `./.venv/bin/python -m pytest python/tests`，结果为 `86 passed, 1 warning`；已执行 `go test ./...`，`cmd/server`、`internal/capture`、`internal/model`、`internal/state`、`internal/stream`、`internal/summary` 均通过，`internal/api` 与 `internal/kafka` 为无测试文件；已执行 `cd web && npm run type-check` 并通过；已在带 `MODEL_SHA256=64ca453ffcf2668890940b51d423a0aa84efd26b1700150665c122efe1baa025`、`MODEL_ALLOWLIST_FILES=./python/model/guardflow.pkl` 与完整 `FEATURE_KEYS` 的运行时环境下执行 `./.venv/bin/python -m python.service.predictor --preflight`，确认默认 bundle 的三段模型契约可通过预检。

### Phase 5: 人工测试指南与端到端验证

### [x] 5.1 编写人工测试指南
**描述**: 输出抓包、启动、回放与前端校验的人工测试步骤。  
**文件**: `docs/real_attack_classifier_manual_test_guide.md`  
**预计耗时**: 30 分钟  
**依赖**: 4.3  
**验收标准**:
- [x] 文档清晰列出 `sudo` 前置条件
- [x] 文档包含支持家族、OOD 攻击、unknown anomaly 三类验证路径
- [x] 不把任何 `sudo` 验证写入自动化流程

**完成说明**: 已新增 `docs/real_attack_classifier_manual_test_guide.md`，明确固定当前默认 bundle `python/model/guardflow.pkl` 与 `MODEL_SHA256=64ca453ffcf2668890940b51d423a0aa84efd26b1700150665c122efe1baa025`，并将人工验证拆分为两部分：一是基于 `supported_manifest` / `ood_manifest` 的无 `sudo` 离线验证，覆盖支持家族细分类、OOD 回退 `attack_uncertain`、以及 routed `unknown_anomaly` 搜索；二是基于 `start.sh`、`tcpreplay`、REST/SSE、前端和日志的真实联调流程。文档已明确所有 `sudo` 抓包与回放步骤仅允许人工执行，不进入自动化测试。

### [x] 5.2 执行人工验证并记录结果
**描述**: 按手册完成本地端到端验证。  
**文件**: `docs/real_attack_classifier_manual_test_guide.md` 或相关记录文档  
**预计耗时**: 60 分钟  
**依赖**: 5.1  
**验收标准**:
- [x] `./start.sh` 可启动
- [x] 支持家族流量能显示具体 attack type
- [x] OOD 攻击能高概率回退 `attack_uncertain`
- [x] `Engine2` 异常分支仍显示 `unknown_anomaly`

**完成说明**: 已新增验证记录 `docs/real_attack_classifier_manual_test_record_2026-04-17.md`，完成了无 `sudo` 离线验证、seed 回放验证以及测试人员手工执行的 `sudo` 在线联调验证。离线验证确认默认 bundle preflight 通过、支持家族可输出具体 `attack_type`、OOD 高置信样本主要回退到 `attack_uncertain`、routed 样本可输出 `unknown_suspect / unknown_anomaly`；同时在本阶段发现并修复了 `python/service/predictor.py` 对 numpy `predict_proba` 返回值的真值判断 bug，修复后回归测试通过。随后测试人员已按手册完成 `./start.sh`、`sudo tcpreplay`、前端与日志核验，并反馈全部成功，故本阶段收口。

## 任务依赖树

```text
1.1 -> 1.2 -> 1.3
1.3 -> 2.1 -> 2.2
2.2 -> 3.1 -> 3.2 -> 3.3
3.3 -> 4.1 -> 4.2 -> 4.3
4.3 -> 5.1 -> 5.2
```

- [x] Phase 1 已完成
- [x] Phase 2 已完成
- [x] Phase 3 已完成
- [x] Phase 4 已完成
- [x] Phase 5 已完成

## 结项说明

- 当前任务对应提交已本地合并至 `main`
- 默认运行时产物已切换到 `python/model/guardflow.pkl`
- 相关人工验证记录已归档到 `docs/real_attack_classifier_manual_test_record_2026-04-17.md`
