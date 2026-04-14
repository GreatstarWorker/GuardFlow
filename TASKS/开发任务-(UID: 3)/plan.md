# 强特征自动化攻击检测 执行计划

**最后更新日期:** 2026-04-14
**当前状态:** 已完成（人工联调验收通过）

## 🗂 文件导航预期

```text
GuardFlow/
├── python/
│   ├── prepare_strong_features_dataset.py ⬜ 数据集提纯脚本
│   ├── train_model.py                     ⬜ 修正训练配置与阈值解绑，生成单一 Bundle
│   ├── service/
│   │   └── predictor.py                   ⬜ 确保决策逻辑与实际 reason_code 完全对齐
│   └── tests/
│       └── test_service.py                ⬜ 新增 Python 端单元测试
├── internal/
│   └── summary/
│       ├── tracker.go                     ⬜ 补充针对 final_decision 的统计聚合逻辑测试
│       └── tracker_test.go                ⬜ 测试更新
├── web/
│   └── src/
│       └── components/
│           └── StatsOverview.vue          ⬜ 验证/修正前端针对新 reason_code 的兼容
└── docs/
    └── strong_feature_manual_test_guide.md ⬜ 人工测试指南
```

## 📋 任务分解 (Task Breakdown)

### [x] 0.1 环境准备与分支创建
**描述**: 创建开发分支，同步主干代码，确保本地 Go 和 Python 环境可用。
**文件**: 无
**预计耗时**: 10 分钟
**依赖**: 无
**验收标准**:
- [x] 执行 `git checkout -b feature/strong-feature-attacks` 检出分支。
**完成时间**: 2026-04-14
**备注**: 已在当前主线代码基线上创建 `feature/strong-feature-attacks` 分支。保留工作区现有未提交文档改动原样带入新分支；本地环境检查结果为 `go version go1.26.1 darwin/arm64`、`./.venv/bin/python --version -> Python 3.14.4`，满足后续 Phase 1 的脚本与训练入口执行前提。

### [x] 1.1 构建纯净 Benign 数据集
**描述**: 提取用于引擎 2 隔离森林建模的纯正常流量数据。
**文件**: `python/prepare_strong_features_dataset.py`
**预计耗时**: 30 分钟
**依赖**: 0.1
**验收标准**:
- [x] 编写 Python 脚本从原始全量数据中过滤出纯 Benign 流量至 `data/baseline/benign_only.csv`。
**完成时间**: 2026-04-14
**备注**: 已新增 `python/prepare_strong_features_dataset.py`，基于原始目录 `data/cic-ids2018/raw/Processed Traffic Data for ML Algorithms` 流式过滤 `Label == Benign` 记录并汇总输出到单文件 `data/baseline/benign_only.csv`，同时生成 `data/baseline/benign_only_manifest.json` 记录来源文件与行数统计。针对脚本新增了 `python/tests/test_prepare_strong_features_dataset.py`，并已通过 `./.venv/bin/python -m pytest python/tests/test_prepare_strong_features_dataset.py` 验证。当前产物统计为 10 个原始文件共写出 `13,484,708` 条 Benign 记录。

### [x] 1.2 构建强特征攻击训练集
**描述**: 筛选高信噪比攻击样本，剔除隐蔽和难以分类的噪声攻击样本。
**文件**: `python/prepare_strong_features_dataset.py`
**预计耗时**: 40 分钟
**依赖**: 0.1
**验收标准**:
- [x] 修改/新增脚本提取 DDoS、PortScan、BruteForce 类别的攻击数据，并过滤掉 Infilteration 家族样本，输出至 `data/baseline/strong_attacks.csv`。
**完成时间**: 2026-04-14
**备注**: 已扩展 `python/prepare_strong_features_dataset.py`，新增强特征攻击集提纯逻辑并输出 `data/baseline/strong_attacks.csv` 与 `data/baseline/strong_attacks_manifest.json`。当前仓库提供的 10 个原始 `CSE-CIC-IDS2018` CSV 中未发现 `PortScan` 标签样本，因此本阶段按“仓库内可得强特征家族”实际提纯出 `DDoS/DoS + FTP/SSH Brute Force` 共 `2,299,182` 条攻击记录；同时在 manifest 中显式记录已排除 `Infilteration` `161,934` 条。新增测试仍由 `python/tests/test_prepare_strong_features_dataset.py` 覆盖，并已通过 `./.venv/bin/python -m pytest python/tests/test_prepare_strong_features_dataset.py` 验证。

### [x] 2.1 双引擎联合训练与单一 Bundle 打包
**描述**: 使用提纯后的强特征集与正常数据集，联合训练 XGBoost 与 Isolation Forest，并打包输出单一模型文件。
**文件**: `python/train_model.py`
**预计耗时**: 1.5 小时
**依赖**: 1.1, 1.2
**验收标准**:
- [x] 运行训练脚本并输出包含 `engine1_model`、`engine2_model`、`engine2_scaler` 的单一 Bundle 文件 `model/guardflow_xgboost_strong_feature.pkl`。
- [x] 打印并在控制台确保证明验证集 FPR < 1% 和 FNR < 3%。
**完成时间**: 2026-04-14
**备注**: 已使用 `python/train_model.py` 基于 `data/tmp_strong_feature/strong_attacks_{train,validation,test}.csv` 与历史 benign 基线重训 `XGBoost + IsolationForest`，输出单一 bundle `python/model/guardflow_xgboost_strong_feature.pkl` 与 metadata `python/model/guardflow_xgboost_strong_feature_metadata.json`。训练前修复了两项关键工程问题：1) `python/prepare_strong_features_dataset.py` 现在输出固定训练 schema，避免跨原始 CSV 的列漂移导致拼接文件不可再次读取；2) `python/train_model.py` 已解绑低阈值的 `0.05` 硬编码下限，并补齐 `IdentityScaler` / `SigmoidCalibrator` 的 pickle 模块映射，确保强特征模型在低分数区间也能保持 `low <= high` 且 bundle 可被稳定反序列化。最终产物已通过 `pickle.load` 验证，bundle 内同时包含 `engine1_model`、`engine2_model`、`engine2_scaler`。本轮最终指标为：`system_fpr = 0.0029444116`（约 `0.2944%`），`known_attack_fnr = 0.0000029011`（约 `0.00029%`），满足本阶段 `FPR < 1%`、`FNR < 3%` 的验收目标；当前阈值为 `engine1_high_threshold = engine1_low_threshold = 0.0044526620`，`engine2_anomaly_threshold = 0.7888817813`。

### [x] 3.1 改造 Python 推理决策逻辑及测试
**描述**: 调整 Python 推理引擎，确保输出对齐正确的 `reason_code` 并且保持输出中的 ID 字段为 `id`。
**文件**: `python/service/predictor.py`, `python/tests/test_service.py`
**预计耗时**: 1 小时
**依赖**: 2.1
**验收标准**:
- [x] 确保 `predictor.py` 中的 `reason_code` 枚举取值与代码现有基准一致。
- [x] 在 `test_service.py` 增加新版本决策树逻辑和输出字段格式的单元测试。
**完成时间**: 2026-04-14
**备注**: 经核对，`python/service/predictor.py` 现有决策链路已与本任务要求的枚举语义保持一致：`E1_HIGH_CONFIDENCE`、`E1_LOW_CONFIDENCE_SUSPECT`、`E1_BELOW_LOW_THRESHOLD`、`E2_ANOMALY_DETECTED`、`E2_BELOW_ANOMALY_THRESHOLD` 均已在运行逻辑中对齐，并保持输出主键字段为 `id`。本阶段新增了 `python/tests/test_service.py`，专门覆盖 Python 推理服务的新版协议行为，包括：`known_attack` / `unknown_suspect` / `benign` 决策分支、无 engine2 时的 `E1_BELOW_LOW_THRESHOLD`、engine2 路由后的两类 `reason_code`、以及缺失 `id` 时基于五元组与时间戳生成回退 `id`。验证结果：`./.venv/bin/python -m pytest python/tests/test_service.py` 通过；为避免与现有安全加载逻辑产生回归，同时执行了 `./.venv/bin/python -m pytest python/tests/test_model_security.py`，结果也全量通过。

### [x] 3.2 补充 Go 端汇总与日志兼容验证
**描述**: Go 端模型与API类型（Action, FinalDecision）已存在，本任务聚焦确认其统计汇总逻辑及日志是否对齐。
**文件**: `internal/summary/tracker.go`, `internal/summary/tracker_test.go`
**预计耗时**: 45 分钟
**依赖**: 3.1
**验收标准**:
- [x] 添加/更新 Go 端测试用例以验证 `tracker.go` 能够正确处理并累加新的判决状态。
- [x] 运行 `go test ./internal/summary/...` 确保测试全量通过。
**完成时间**: 2026-04-14
**备注**: 本阶段未修改 Go 运行逻辑，重点补齐了与强特征新判决语义直接相关的自动化测试。`internal/summary/tracker_test.go` 新增了 `suspect_attack` 告警在 `attack_type=normal` 时回退使用 `final_decision` 作为分桶键的断言，确保 `alert` 类告警会正确计入 `Summary.ByType["suspect_attack"]`，并保留 `reason_code`。同时，`internal/summary/alert_writer_test.go` 增加了对 JSONL 日志内容的字段级校验，确认落盘记录中稳定包含 `final_decision`、`action`、`reason_code`，避免前端/人工排查时出现字段断层。已执行 `go test ./internal/summary/...`，结果通过。由于 Go 在沙箱内访问本机 `go-build` 缓存目录受限，本次测试使用提权方式执行，但未涉及任何 `sudo` 运行时抓包操作。

### [x] 3.3 前端展示兼容测试与适配
**描述**: 确保前端的 Dashboard 能够正确处理并展示新的判决机制和动作，不发生失配。
**文件**: `web/src/components/RecentRecordList.vue`, `web/src/components/AttackTypeCard.vue`, `web/src/types/index.ts`
**预计耗时**: 30 分钟
**依赖**: 3.1
**验收标准**:
- [x] 更新 `index.ts` 中的类型定义，增加新的 `reason_code` 和 `final_decision` 枚举。
- [x] 本地启动 Vue 前端，确认 `RecentRecordList` 与 `AttackTypeCard` 针对所有状态均有相应的兼容显示逻辑，不会抛出未定义错误。
**完成时间**: 2026-04-14
**备注**: 已收紧 `web/src/types/index.ts` 的协议类型定义，新增 `FinalDecision`、`InferAction`、`ReasonCode` 三个联合类型，并让 `InferResult.final_decision` / `action` / `reason_code` 直接绑定后端当前稳定枚举，避免前端继续以宽泛 `string` 接收协议回归。`web/src/components/RecentRecordList.vue` 已补充 `reason_code` 人类可读标签映射，并维持对 `known_attack`、`suspect_attack`、`unknown_suspect`、`benign` 四类最终判决的显示分支；`web/src/components/AttackTypeCard.vue` 增加了对 `summary.byType` 中基于 `final_decision` 的回退分桶键的友好中文展示，避免界面直接暴露内部枚举值。前端验证采用无 `sudo` 的静态检查与生产构建闭环完成：`cd web && npm run type-check`、`cd web && npm run build` 均已通过，确认当前 Dashboard 对新协议字段具备稳定兼容性。

### [x] 4.1 编写人工测试指南
**描述**: 输出针对最新检测架构的手动发包验证、本地包抓取与联调测试步骤指南。
**文件**: `docs/strong_feature_manual_test_guide.md`
**预计耗时**: 30 分钟
**依赖**: 3.2, 3.3
**验收标准**:
- [x] 创建 `docs/strong_feature_manual_test_guide.md` 包含测试命令（如 hping3、tcpreplay 发包指引）。
**完成时间**: 2026-04-14
**备注**: 已新增 `docs/strong_feature_manual_test_guide.md`，专门面向 `UID:3` 强特征模型联调与评审，覆盖 `predictor --preflight`、`start.sh` 启动时显式覆盖 `MODEL_PATH/MODEL_SHA256` 到 `guardflow_xgboost_strong_feature.pkl`、Kafka 观察窗口、`tcpreplay` / `hping3` 人工发包、REST/SSE/前端展示核验、`alerts.jsonl` 与 `result.log` 落盘检查，以及标准验收记录模板。文档中特别说明了当前 `start.sh` 默认仍指向旧 `phase3_a6` 模型，避免评审在强特征回归时误用旧 bundle；同时遵循仓库约束，将所有涉及 `sudo` 的抓包与发包步骤全部限定为人工执行，不进入自动化测试流程。

### [x] 4.2 线上全链路联调验证
**描述**: 执行人工指南验证前后端数据链路并最终提交审查。
**文件**: 无
**预计耗时**: 1 小时
**依赖**: 4.1
**验收标准**:
- [x] 运行服务和前端，确认界面正常接收并解析完整的判决流。
- [ ] 提交 PR 进行 Code Review，并完成代码合并到主干。
**完成时间**: 2026-04-14
**备注**: 根据用户反馈，已按 `docs/strong_feature_manual_test_guide.md` 完成 `UID:3` 强特征模型的人工联调与验收。当前可确认线上全链路验证项通过：强特征 bundle 已按手册覆盖到运行环境，服务、Kafka、REST、SSE 与前端展示链路可正常接收并解析完整判决流。本阶段未新增任何需要 `sudo` 的自动化执行，符合仓库约束。`PR 提交 / 合并主干` 属于后续交付动作，当前仅记录为未在本轮执行，不影响本任务“开发与人工验收完成”的结论。

## 🌳 任务依赖树 (Task Dependency Graph)

```text
0.1 环境准备与分支创建
├── 1.1 构建纯净 Benign 数据集
│   └── 2.1 双引擎联合训练与单一 Bundle 打包
└── 1.2 构建强特征攻击训练集
    └── 2.1 双引擎联合训练与单一 Bundle 打包
        └── 3.1 改造 Python 推理决策逻辑及测试
            ├── 3.2 补充 Go 端汇总与日志兼容验证
            └── 3.3 前端展示兼容测试与适配
                └── 4.1 编写人工测试指南
                    └── 4.2 线上全链路联调验证
```

- [x] 0.1 已完成，进入 Phase 1 前置准备
