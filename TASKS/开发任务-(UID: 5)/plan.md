# 执行计划 - 细粒度攻击类型分类

**最后更新**: 2026-04-15
**当前状态**: ✅ 已完成（本地验证通过 / 已合并 main）

## 文件导航树

```text
GuardFlow/
├── taxonomy.json                ✅ 新增全局统一的分类枚举源文件
├── scripts/
│   ├── sync_taxonomy.sh         ✅ 新增三端同步代码生成脚本
│   └── check_taxonomy_sync.sh   ✅ 新增派生物一致性校验脚本
├── python/
│   ├── train_model.py           ✅ 更新 ModelBundle 生成，注入最小可行子模型
│   ├── service/
│   │   └── predictor.py         ✅ 更新推理出站白名单拦截、四大字段预检、Fail-Fast
│   └── tests/
│       └── test_service.py      ⬜ 补充子模型 Fallback、出站拦截、Preflight 单测
├── cmd/
│   └── server/
│       └── main.go              ⬜ 将归一化置于 Kafka/Seed ingestion 和 Alert 记录前
├── internal/
│   ├── summary/
│   │   └── tracker.go           ⬜ 剥离内部归一化，改为前置传入 Normalize 后的数据
│   └── model/
│       ├── types.go             ✅ 调整 AttackType 注释，指向 taxonomy 生成列表
│       └── taxonomy_generated.go✅ 脚本生成的 allowed key 和 fallback 映射
├── web/src/
│   ├── generated/
│   │   └── taxonomy.json        ✅ 脚本同步的前端本地 JSON 副本
│   ├── utils/
│   │   └── taxonomy.ts          ✅ 基于生成的 JSON 提供 Helper
│   ├── App.vue                  ✅ 新增 groupBucketsByFamily 聚合逻辑
│   └── components/
│       ├── AttackTypeCard.vue   ✅ 接入 Helper 与聚合数据
│       └── RecentRecordList.vue ✅ 接入 Helper 颜色与标签
└── docs/
    ├── fine_grained_manual_test_guide.md ✅ 新增手工及流水线集成测试指南
    └── fine_grained_security_and_consistency_guardrails.md ⬜ (已完成) 安全与一致性保障机制
```

## 任务拆解

### Phase 0: 环境准备与基础数据

### [x] 0.1 初始化开发分支与 Taxonomy 源文件
**描述**: 创建开发分支并在根目录建立唯一的 Taxonomy JSON 文件。
**文件**: `taxonomy.json`
**预计耗时**: 10 分钟
**依赖**: 无
**验收标准**:
- [x] 执行 `git checkout -b feature/fine-grained-attack-classification` 创建分支。
- [x] 在项目根目录创建包含 7 个分类项及颜色、Family 等定义的 `taxonomy.json`。

### [x] 0.2 编写 Taxonomy 三端同步脚本与一致性检查脚本
**描述**: 生成同步工具及校验派生物是否过期的安全防线工具。
**文件**: `scripts/sync_taxonomy.sh`, `scripts/check_taxonomy_sync.sh`
**预计耗时**: 45 分钟
**依赖**: 0.1
**验收标准**:
- [x] 脚本 `sync_taxonomy.sh` 可将 JSON 复制到前端目录并生成 Go 的 `taxonomy_generated.go`。
- [x] 新增 `check_taxonomy_sync.sh` 能够自动执行一遍同步脚本，并通过文件比对判断生成的 Go 和前端 JSON 文件是否与工作区存在脱节。如果不一致则退出码非 0 并报错。

### Phase 1: 契约定义、子模型注入与后端实现

### [x] 1.1 Python 端: 更新 ModelBundle 与注入 Mock 子模型
**描述**: 保证 Bundle 支持四大字段结构，并提供打通链路的 Mock 数据。
**文件**: `python/train_model.py`
**预计耗时**: 1 小时
**依赖**: 0.2
**验收标准**:
- [x] 在 `train_model.py` 模型打包处添加 `attack_classifier_model`, `attack_classifier_feature_keys`, `attack_classifier_label_mapping`, `attack_classifier_thresholds` 四大字段。
- [x] 注入一个极简或 Mock 子模型，确保存包成功。

### [x] 1.2 Python 端: 级联推理逻辑、安全回退与出站白名单拦截
**描述**: 更新推理流程，尝试调用子模型，并在发送结果前确保标签合法。
**文件**: `python/service/predictor.py`
**预计耗时**: 1 小时
**依赖**: 1.1
**验收标准**:
- [x] 判定 `known_attack` 时尝试调用子模型。置信度不足或无模型时安全降级 `attack_uncertain`。引擎二直接降级。
- [x] **出站白名单拦截**: 推理结果输出前，校验 `attack_type` 必须落在 `taxonomy.json` 定义的允许集合中。若发现非法标签，触发 Error 级告警并强转为 `attack_uncertain`。

### [x] 1.3 Python 端: 四大字段 Preflight 预检与 Mapping Fail-Fast 拦截
**描述**: 启动时校验模型包四大字段格式，并阻断非法 Mapping 映射。
**文件**: `python/service/predictor.py`
**预计耗时**: 1 小时
**依赖**: 1.2
**验收标准**:
- [x] 读取 `taxonomy.json`（支持 `TAXONOMY_PATH` 环境变量或基于 `__file__` 的相对路径）。
- [x] 预检必须断言：`attack_classifier_model` 存在，特征集合是 `active_feature_keys` 子集，映射为字典，阈值存在默认值。
- [x] **Mapping Fail-Fast**: 遍历 `attack_classifier_label_mapping` 中的所有目标值，一旦发现任何目标不在 Taxonomy 允许集合内，系统抛出致命错误，启动失败。

### [x] 1.4 Go 端: 前置入口处的数据归一化
**描述**: 确保 Alert 日志、分桶及广播数据基于一致的 Taxonomy Canonical Key。
**文件**: `cmd/server/main.go`, `internal/model/types.go`, `internal/kafka/consumer.go`
**预计耗时**: 1.5 小时
**依赖**: 0.2
**验收标准**:
- [x] 在 `internal/model/` 或工具包实现 `NormalizeAttackType` 函数，基于生成的 `taxonomy_generated.go` 对传入的字符串进行清洗。
- [x] 在 `cmd/server/main.go` 中，**必须确保归一化在写入 Alert Log 之前发生**（覆盖 Kafka handler 及 Seed loader，改写原纪录对象）。

### Phase 2: 前端统一展示 Helper

### [x] 2.1 引入前端 Taxonomy Helper
**描述**: 利用生成的 JSON 创建强类型绑定。
**文件**: `web/src/utils/taxonomy.ts`
**预计耗时**: 30 分钟
**依赖**: 0.2
**验收标准**:
- [x] 导入 `../generated/taxonomy.json` 提供标签获取、颜色类推断 Helper。

### [x] 2.2 实现前端 Family 聚合与展示逻辑
**描述**: 利用 Taxonomy 合并不同子分类在前端面板上的展示。
**文件**: `web/src/App.vue`, `web/src/components/AttackTypeCard.vue`, `web/src/components/RecentRecordList.vue`
**预计耗时**: 2 小时
**依赖**: 2.1
**验收标准**:
- [x] 提供 `groupBucketsByFamily` 合并不同 canonical keys 并截断。并在卡片列表与最近记录内利用 Helper 辅助样式渲染。

### Phase 3: 全面测试验证

### [x] 3.1 编写 Seed/PCAP 手动回放与联调测试指南
**描述**: 编制人工验证特性流转手册（隔离自动化）。
**文件**: `docs/fine_grained_manual_test_guide.md`
**预计耗时**: 30 分钟
**依赖**: 1.4, 2.2
**验收标准**:
- [x] 提供清洗的测试步骤以校验端到端联合回退与聚合，分离 PCAP 抓包环节作为纯手动指引。

### [x] 3.2 自动化测试断言补全（一致性检查 / Python / Go）
**描述**: 补全三端以及保障机制的断言命令。
**文件**: `python/tests/test_service.py`, `internal/summary/tracker_test.go`
**预计耗时**: 2 小时
**依赖**: 1.3, 1.4, 2.2
**验收标准**:
- [x] **一致性检查**: 在工作区执行 `./scripts/check_taxonomy_sync.sh` 返回成功。
- [x] 在 `web` 目录成功执行 `npm run type-check` 不报错误。
- [x] 在 `python` 目录执行 `pytest`，涵盖出站拦截兜底测试、Preflight Four-Fields 失败测试、Fail-Fast 异常映射阻断测试并全部通过。
- [x] 在根目录执行 `go test ./...` ，确保未注册 key 与老泛指 key 输入在 `NormalizeAttackType` 改写后断言正确并全数通过。

### Phase 4: 架构评估与扩充

### [x] 4.1 代码自查与合并准备
**描述**: 统揽链路变更并做好 PR 构建说明。
**文件**: 无
**预计耗时**: 20 分钟
**依赖**: 3.2
**验收标准**:
- [x] 整理出待提交信息及总结文本，随后依授权进行提交或合并申请。

## 任务依赖树

```text
0.1 初始化开发分支与 Taxonomy 源文件
└── 0.2 编写 Taxonomy 三端同步脚本与一致性检查脚本
    ├── 1.1 Python 端: 更新 ModelBundle 与注入 Mock 子模型
    │   └── 1.2 Python 端: 级联推理逻辑、安全回退与出站白名单拦截
    │       └── 1.3 Python 端: 四大字段 Preflight 预检与 Mapping Fail-Fast 拦截
    ├── 1.4 Go 端: 前置入口处的数据归一化
    └── 2.1 引入前端 Taxonomy Helper
        └── 2.2 实现前端 Family 聚合与展示逻辑

(1.3, 1.4, 2.2) ──> 3.1 编写 Seed/PCAP 手动回放与联调测试指南
(0.2, 1.3, 1.4, 2.2) ──> 3.2 自动化测试断言补全（一致性检查 / Python / Go）

(3.1, 3.2) ───────> 4.1 代码自查与合并准备
```

---
- [x] Phase 0 已完成：已创建 `feature/fine-grained-attack-classification` 分支，新增 `taxonomy.json`、同步脚本、检查脚本，并生成 Go 与前端派生物。验证命令：`./scripts/check_taxonomy_sync.sh`。
- [x] Phase 1.1 已完成：`ModelBundle` 已新增四个细分类字段，训练导出会注入 `MockAttackClassifier`、默认 label mapping 与阈值；补充训练导出断言，并验证 `test_train_model.py` 与 `test_model_security.py` 通过。
- [x] Phase 1.2 已完成：`known_attack` 接入子模型归因，`suspect_attack` 回退为 `attack_uncertain`，`unknown_suspect` 回退为 `unknown_anomaly`，输出前执行 taxonomy 白名单拦截并对非法标签记录 Error。验证命令：`./.venv/bin/python -m pytest python/tests/test_model_security.py -q`、`./.venv/bin/python -m pytest python/tests/test_service.py -q`。
- [x] Phase 1.3 已完成：`Predictor` 初始化与 `preflight` 复用四字段契约校验，校验子模型可调用性、子特征集合、默认阈值和 taxonomy mapping fail-fast。验证命令：`./.venv/bin/python -m pytest python/tests -q`。
- [x] Phase 1.4 已完成：Go 端新增 `NormalizeAttackType` / `NormalizeInferResult`，Kafka handler 与 Seed loader 均在 Alert Log、summary、SSE 前归一化 `attack_type`；补充 model 与 seed loader 单测。验证命令：`go test ./...`。
- [x] Phase 2.1 已完成：前端新增 `web/src/utils/taxonomy.ts`，基于生成 JSON 提供 taxonomy entry、label、family、color class、canonical 判断和归一化 helper。验证命令：`cd web && npm run type-check`。
- [x] Phase 2.2 已完成：`App.vue` 按 taxonomy family 合并 bucket 并截断 recent，`AttackTypeCard.vue` 和 `RecentRecordList.vue` 均接入统一 label/family/color helper。验证命令：`cd web && npm run type-check`。
- [x] Phase 3.1 已完成：新增 `docs/fine_grained_manual_test_guide.md`，覆盖自动化验证清单、无 sudo seed 回放、Python preflight、真实 Kafka/PCAP 人工联调、验收记录模板，并明确所有需要 `sudo` 的抓包/回放步骤不得进入自动化流程。
- [x] Phase 3.2 已完成：taxonomy 一致性检查、Python 全量测试、Go 全量测试、前端 type-check 与 build 均通过。验证命令：`./scripts/check_taxonomy_sync.sh`、`./.venv/bin/python -m pytest python/tests -q`、`go test ./...`、`cd web && npm run type-check`、`cd web && npm run build`。
- [x] Phase 4.1 已完成：已完成本地代码自查、验证命令整理和本地合并准备；按用户授权执行本地提交并合并回 `main`，不推送远程仓库。
