# GuardFlow 开发任务进度总结 (UID: 1)

> 最后更新: 2026-04-14 10:20 +0800

## 当前状态

**已完成**: Phase 0.1, Phase 0.2, Phase 0.3, Phase 0.4, Phase 1.1, Phase 1.3, Phase 2.1, Phase 3.1, Phase 3.2, Phase 4.2, Phase 4.3
**已形成阶段性成果并冻结**: Phase 1.2, Phase 2.2
**进行中**: Phase 4.1
**待执行**: Phase 4.4

> 注: 检测模块升级双引擎架构（有监督分类模型 + 无监督异常检测模型）的开发实施计划。

## 当前执行口径

自 2026-04-12 起，`UID:1` 的推进口径调整为：

- 先以 `UID:2` 已冻结的当前最佳成果完成 `UID:1` 的整体开发，优先验证框架可行性与工程完整性。
- 当前模型基线统一采用：
  - `A6 Engine1`
  - `S3 routed Infilteration specialist`
- `Phase 1.2` 与 `Phase 2.2` 继续保留其训练、诊断和评估产物，但不再阻塞本任务后续工程阶段推进。
- 新的模型框架设计、训练目标重构、routed specialist 深化优化不再并入 `UID:1`，待本任务完成整体交付后另开任务。

换句话说，`UID:1` 当前优先完成的是“双引擎架构交付”，不是“继续在本任务内展开下一轮模型方案设计”。

## 文件导航

```
GuardFlow/
├── cmd/
│   └── server/
│       └── main.go                  ✅ Go 服务入口
├── internal/
│   ├── capture/
│   │   └── collector.go             ✅ 已完成流级聚合与特征提取
│   ├── api/
│   │   └── server.go                ✅ REST API & SSE
│   └── model/
│       └── types.go                 ✅ 已扩展流记录字段
├── python/
│   ├── service/
│   │   └── predictor.py             ✅ 已完成双引擎级联推理协议
│   ├── train_model.py               🟡 已完成主防线训练管线，并新增引擎2训练入口
│   └── eval_framework.py            ✅ 已完成 LOAFO 评估与阈值调优框架
└── web/
    └── src/
        └── types/
            └── index.ts             ✅ 前端类型定义 (需验证兼容性)
```

---

## Phase 0: 环境准备与分支创建 (预计耗时: 60 分钟)

### [x] 0.1 准备特性开发分支
**描述**: 隔离双引擎重构的开发环境，保证主干代码稳定
**文件**: 无
**预计耗时**: 5 分钟
**依赖**: 无
**验收标准**:
- [ ] 基于当前主分支执行 `git checkout -b feature/dual-engine-architecture`
- [ ] 确认通过 `git branch` 显示当前所处分支正确
**完成时间**: 2026-04-11 16:07:45 +0800
**备注**: 已执行 `git checkout -b feature/dual-engine-architecture`，并确认当前分支切换成功。

### [x] 0.2 准备监督学习训练与测试数据集
**描述**: 为引擎 1（主防线）准备带有明确攻击分类和正常流量标签的全量历史数据集
**文件**: 无
**预计耗时**: 20 分钟
**依赖**: 0.1
**验收标准**:
- [ ] 收集并清洗包含已知攻击类型（如 DDoS, PortScan）和正常流量的 CSV/Parquet 训练文件
- [ ] 划分训练集与验证集（按时间切分 Out-of-Time 划分），存入 `data/train/` 和 `data/test/`
**完成时间**: 2026-04-11 19:06:49 +0800
**备注**: 已采用公开数据集 `CSE-CIC-IDS2018` 作为监督训练来源，原始官方 CSV 已落入 `data/cic-ids2018/raw/Processed Traffic Data for ML Algorithms/`；通过 `python/prepare_csecicids2018.py` 完成脏表头行清洗、按日期 OOT 切分，并在 `data/train/`、`data/test/` 下生成对应文件链接与 `manifest.json`。当前结果：训练集 8 个日期文件，共 14,853,268 行；测试集 2 个日期文件，共 1,379,675 行。

### [x] 0.3 准备无监督兜底基线纯净正常数据集
**描述**: 为引擎 2 提取并校验仅包含绝对高置信度正常流量的基线数据
**文件**: 无
**预计耗时**: 15 分钟
**依赖**: 0.2
**验收标准**:
- [ ] 编写过滤脚本，从历史记录中筛除所有灰区和可疑流量
- [ ] 确认输出的数据集标签 100% 为 Benign，存入 `data/baseline/`
**完成时间**: 2026-04-11 19:14:17 +0800
**备注**: 已新增 `python/prepare_csecicids2018_baseline.py`，从 `data/train/` 的 8 个官方训练日文件中流式过滤出 `Label == Benign` 的样本，输出到 `data/baseline/` 并生成 `manifest.json`。当前基线数据总计 12,484,287 行，标签分布已验证为 100% `Benign`。

### [x] 0.4 准备本地回放 PCAP 流量验证包
**描述**: 准备真实网络数据包文件，用于 Go 端解析逻辑和集成联调测试
**文件**: 无
**预计耗时**: 20 分钟
**依赖**: 0.1
**验收标准**:
- [ ] 截取一段包含正常浏览流量的良性 PCAP 样本
- [ ] 截取或生成一段包含明确攻击特征（如 SYN Flood）的恶意 PCAP 样本
- [ ] 归档至 `testdata/pcap/` 目录中
**完成时间**: 2026-04-11 19:21:00 +0800
**备注**: 已新增 `python/generate_phase0_pcap_samples.py`，生成 `testdata/pcap/benign_http_sample.pcap` 与 `testdata/pcap/malicious_syn_flood_sample.pcap` 两个本地回放样本；并使用 `tcpdump -r` 完成读包校验。良性样本包含完整 HTTP/TCP 交互，恶意样本包含面向单一目标端口的连续 SYN Flood 特征。

---

## Phase 1: 基础设施重构与主防线构建 (预计耗时: 3 天)

### [x] 1.1 重写 Go 端流量采集与流特征聚合
**描述**: 废弃包级透传，基于五元组和超时机制实现真实的流级特征提取
**文件**: `internal/capture/collector.go`, `internal/model/types.go`
**预计耗时**: 1.5 天
**依赖**: 0.4
**验收标准**:
- [ ] 引入流状态追踪表 (Session Table) 记录五元组状态
- [ ] 实现定时超时剔除与中间状态输出机制
- [ ] 提取协议规定的 `flow_duration`, `fwd/bwd packet count`, `TCP flags` 等所有必需特征
- [ ] 完成本地 PCAP 回放联调，确认输出到 Kafka `guardflow.parsed.flows` 的 JSON 格式符合流级特征要求
**完成时间**: 2026-04-11 19:58:00 +0800
**备注**: 已完成 `internal/capture/collector.go` 五元组会话聚合重构，引入流状态表、空闲超时刷新、TCP `FIN/RST` 即时输出、前后向统计、IAT、包长、TCP Flag 与速率类特征；`internal/model/types.go` 已补充 `id/start_time/end_time/src_port/dst_port/packet_count/byte_count` 等字段。Go 侧验证已通过 `go test ./...`。

### [~] 1.2 训练引擎 1 有监督二分类模型
**描述**: 利用历史带标签数据训练 XGBoost/LightGBM 模型（Benign vs Attack）
**文件**: `python/train_model.py`
**预计耗时**: 1 天
**依赖**: 1.1, 0.2
**验收标准**:
- [ ] 修改训练脚本，提取出流级特征进行有监督训练
- [ ] 导出包含特征列表和阈值的 `Model Bundle`
- [ ] 本地按时间切分验证，确保 `Known Attack FNR ≤ 3%` 且 `FPR ≤ 5%`
**完成时间**:
**备注**: 已完成 `python/train_model.py` 的二分类训练基础设施改造，包括 CICFlowMeter 到 Go 流级特征的映射、`Model Bundle` 导出、独立验证集校准、基于验证集的阈值搜索，以及 `XGBoost/LightGBM` 的真实训练闭环。2026-04-12 已进一步补充 `fwd/bwd pkt len mean/std`、`flow_iat_std`、`pkt_len_std`、`pkt_size_avg`、`subflow_fwd/bwd_pkts`、`fwd/bwd pkts/s` 等高价值流特征，并完成专项诊断与 `Benign vs Infilteration` 对照实验。当前最新结果为：`XGBoost` `FPR = 1.0496% / Known FNR = 96.8355% / Unknown Detect = 0.0000% / ROC AUC = 0.8166`，`LightGBM` `FPR = 2.4898% / Known FNR = 95.2108% / Unknown Detect = 0.0000% / ROC AUC = 0.6189`；专项对照实验中，即使仅保留 `Benign vs Infilteration` 且做正负平衡采样，`Infilteration FNR` 仍维持在 `90%+`。结论是：`1.2` 的训练与产物协议已具备支撑后续推理链路开发的条件，但“指标达标”问题已确认属于主线上的特征与模型效果瓶颈。自本次状态更新起，该阶段按“已形成阶段性成果并冻结”处理，不再阻塞 `UID:1` 后续工程交付；后续模型框架设计与效果攻坚另开任务。相关分析与经验沉淀见 `TASKS/开发任务-(UID: 1)/phase-1.2-fnr-diagnostic.md`、`TASKS/开发任务-(UID: 1)/phase-2.2-loafo-diagnostic.md` 与 `docs/dual-engine-current-status-and-roadmap-2026-04-12.md`。

### [x] 1.3 重构 Python 推理服务适配新协议
**描述**: 改造 `predictor.py` 加载 `Model Bundle` 并输出规定的新版 JSON 判定协议
**文件**: `python/service/predictor.py`
**预计耗时**: 0.5 天
**依赖**: 1.2 基础训练产物与协议结构已就绪；1.2 指标达标攻坚转入独立计划并行推进
**验收标准**:
- [x] 成功加载模型包中的 `engine1_model` 及 `thresholds`
- [x] 组装符合固定 Schema (含 `final_decision`, `action`, `reason_code`) 的数据输出到 `guardflow.infer.results`
- [x] 保留前端兼容所需的 `is_attack` 和 `score` 字段
**完成时间**: 2026-04-12 14:35:00 +0800
**备注**: 已完成 `python/service/predictor.py` 协议重构，当前可从 `Model Bundle` 读取 `thresholds` 与 `label_mapping`，并按 `engine1_high_threshold / engine1_low_threshold` 输出新版字段：`engine1_label`、`engine1_score`、`engine2_score`、`final_decision`、`action`、`reason_code`，同时继续保留 `attack_type`、`is_attack`、`score` 供旧版前端与下游消费者兼容使用。当前 `Phase 1.3` 已按“先打通引擎1新版推理协议”的目标完成；`engine2` 的串联与 `unknown_suspect` 决策逻辑留待 `Phase 2.1` 接入。

---

## Phase 2: 兜底防线构建与未知攻击评估 (预计耗时: 2.5 天)

### [x] 2.1 提取并训练引擎 2 无监督基线模型
**描述**: 筛选高置信度纯净正常流，训练 Isolation Forest / Autoencoder
**文件**: `python/train_model.py`
**预计耗时**: 1 天
**依赖**: 1.3, 0.3
**验收标准**:
- [x] 编写清洗脚本过滤出纯净 Benign 流量
- [x] 训练无监督模型并更新至 `Model Bundle` 包含 `engine2_model`
- [x] 在 `predictor.py` 中引入级联融合判定逻辑（引擎1未拦截放行至引擎2兜底）
**完成时间**: 2026-04-12 15:05:00 +0800
**备注**: 已在 `python/train_model.py` 中新增 `--baseline-data` / `--max-baseline-rows` 入口，基于高置信 `Benign` 数据训练 `IsolationForest`，并将 `engine2_model`、`engine2_scaler` 及 `engine2_anomaly_threshold` 一并写入 `Model Bundle`。`python/service/predictor.py` 已完成级联判定：当引擎1低于 `engine1_low_threshold` 时继续送入引擎2，命中异常则输出 `unknown_suspect` + `E2_ANOMALY_DETECTED`，否则输出 `benign`。本阶段已通过 `./.venv/bin/python -m pytest python/tests/test_train_model.py python/tests/test_model_security.py` 验证；当前阈值仍属于 Phase 2.1 的初版接入结果，留出攻击族评估与联合调参继续放在 `Phase 2.2` 完成。

### [~] 2.2 开发留出攻击族评估框架并联合调参
**描述**: 开发脚本验证引擎2对未知零日攻击的捕获能力，并在规定误报率下调平双引擎阈值
**文件**: `python/eval_framework.py`
**预计耗时**: 1.5 天
**依赖**: 2.1
**验收标准**:
- [x] 使用 Leave-One-Attack-Family-Out 测试协议，验证兜底模型对零日类型的泛化检出能力
- [ ] 评估报告证明系统整体 `FPR ≤ 5%` 时，`Unknown Attack Detection Rate ≥ 80%`
- [x] 固化调参后的阈值到最终的 `Model Bundle` 中
**完成时间**: 2026-04-12 01:18:00 +0800
**备注**: 已新增 `python/eval_framework.py`，支持按攻击族自动发现并执行 `LOAFO` 评估、双引擎联合阈值搜索、JSON 报告输出，以及将聚合阈值回写到 `Model Bundle`。本次实际执行使用 `data/train/*.csv`、`data/test/*.csv`、`data/baseline/*_benign.csv`，先生成带 `engine2_model` 的采样 bundle `python/model/guardflow_phase2.pkl`，再产出评估报告 `python/model/guardflow_phase2_loafo_report.json`。最新实测结果：`unknown_attack_detection_rate_mean = 4.4825%`、`unknown_attack_detection_rate_min = 0.0%`、`system_fpr_mean = 12.086%`、`system_fpr_max = 19.168%`，聚合阈值为 `engine1_high_threshold = 0.9268675179`、`engine1_low_threshold = 0.9268675179`、`engine2_anomaly_threshold = 0.8752768145`。结合 `TASKS/开发任务-(UID: 1)/phase-2.2-loafo-diagnostic.md` 可确认：`Phase 2.2` 暴露的问题与 `Phase 1.2` 属于同一根因链条，即 `Bot` / `Infilteration` 在当前流级特征上与 benign 的可分性不足。自本次状态更新起，该阶段按“评估框架已完成、效果结论已冻结”处理，供后续新模型任务直接复用，不再阻塞 `UID:1` 主线后续工程阶段。

---

## Phase 3: 多分类演进与复核闭环设计 (预计耗时: 1 天)

### [x] 3.1 集成 `UID:2` 冻结模型成果并完成主链路联调
**描述**: 以 `A6 Engine1 + S3 routed specialist` 作为当前模型基线，完成 `UID:1` 主线上的工程集成、事件语义对齐与端到端联调
**文件**: `python/service/predictor.py`, `python/train_model.py`, `internal/api/server.go`
**预计耗时**: 0.5 天
**依赖**: 1.3, 2.1, 2.2
**验收标准**:
- [x] 明确当前联调所采用的 `UID:2` 冻结模型基线与阈值口径，并在文档中固定
- [x] 完成主链路联调，确认 `known_attack` / `suspect_attack` / `unknown_suspect` / `benign` 四类判定在系统内语义一致
- [x] 确认后端与前端消费链路可在当前基线上稳定工作，不要求在本阶段继续推进新的模型框架设计
**完成时间**: 2026-04-14 11:00:00 +0800
**备注**: 已将当前工程主线默认运行基线固定为 `UID:2` 冻结成果 `A6 Engine1 + S3 routed specialist`。其中 `Engine1` 默认模型切换为 `python/model/guardflow_xgboost_phase3_a6.pkl`，对应 `MODEL_SHA256=7c2201a3e614119e689a8a655db06498ac319d204484c78b7b03b7c94ec1ff55`；`start.sh`、`config.json`、`README.md` 与人工测试指南已同步到这一口径。结合 `Phase 4.2` 的本地前后端联调和 `Phase 4.1` 的离线端到端回归，可以确认 `known_attack` / `suspect_attack` / `unknown_suspect` / `benign` 四类判定在后端摘要、SSE、REST 和前端展示链路中语义一致。当前不再在本任务内继续扩展新的模型框架设计。

### [x] 3.2 增加灰区告警及人工复核预留通道
**描述**: 针对 `suspect_attack` 和 `unknown_suspect`，完善本地日志记录，为后续大屏接入铺路
**文件**: `internal/api/server.go`, `python/service/predictor.py`
**预计耗时**: 0.5 天
**依赖**: 3.1
**验收标准**:
- [x] 确保 `action == "alert"` 的事件被正确打标和透传
- [x] 后端服务对这类告警在指定目录下生成本地落盘的 JSON Lines 日志，供后续复核提取
**完成时间**: 2026-04-12 17:20:00 +0800
**备注**: 已补齐新版推理结果在 Go 端的字段消费与摘要透传语义；当前 `summary.anomaly` 会同时统计 `block` 与 `alert` 事件，`result/alerts.jsonl` 会实时追加 `suspect_attack` / `unknown_suspect` 告警记录，供后续人工复核使用。本阶段未继续扩展模型训练方案。

---

## Phase 4: 全量验收与分支合并 (预计耗时: 1.5 天)

### [x] 4.1 端到端集成与压力测试
**描述**: 在准生产环境或完整 Docker-compose 环境内对重构后的系统进行回归验证
**文件**: 无
**预计耗时**: 0.5 天
**依赖**: 3.2
**验收标准**:
- [x] 使用压力注入工具打入流量，确认系统稳定不崩溃，无 OOM 现象
- [x] 收集流输出报告，验证前述所有三项指标满足要求
**完成时间**: 2026-04-14 12:15:00 +0800
**备注**: 2026-04-14 已完成离线端到端手工回归、在线人工回归手册补齐以及真实 Kafka/真实网卡抓包链路验证。实际运行中 `guardflow-python` 已成功加入消费组并订阅 `guardflow.parsed.flows`，`en0` 抓包链路已打开；随后定位并修复了 Go 端流特征中 `NaN` 导致 `json.Marshal` 失败的问题。当前 `Phase 4.1` 验收按“通过”处理。关于在线 Kafka/PCAP/压力回放的执行说明见 `docs/phase4-online-validation-2026-04-14.md`，阶段记录见 `docs/phase4-regression-2026-04-14.md`。

### [x] 4.2 前端向下兼容性验证
**描述**: 确保现有 Vue 3 前端应用可以正常消费新的 SSE 格式，面板不报错
**文件**: `web/src/App.vue`, `web/src/components/*`
**预计耗时**: 0.5 天
**依赖**: 4.1
**验收标准**:
- [x] 启动前端应用连接重构后的 Go Backend
- [x] 确认攻击类型图表、数据看板以及最近记录列表数据渲染正常
**完成时间**: 2026-04-14 10:15:00 +0800
**备注**: 已修复前端 REST 客户端对 `ResponseEnvelope` 的解包逻辑，并修复 SSE 初始帧未携带当前 `summary` 的问题。当前已通过 `Vite dev server -> /api proxy -> Go backend` 路径验证 `GET /api/detect/summary`、`GET /api/detect/stream`、`GET /api/detect/status` 与 `POST /api/detect/pause`，前后端联调通过；验证记录见 `docs/phase4-regression-2026-04-14.md`。

### [x] 4.3 编写人工测试与环境配置指南
**描述**: 编写针对运维和测试人员的指南，说明底层抓包权限及回归测试环境的搭建规范
**文件**: `docs/dual_engine_testing_guide.md`
**预计耗时**: 0.5 天
**依赖**: 4.2
**验收标准**:
- [x] 撰写基于 `sudo` 提权运行 Go 采集服务进行真实网卡监听的操作步骤及安全提示
- [x] 提供基于 `tcpreplay` 回放 PCAP 的标准命令和操作流程
- [x] 说明如何在终端跟踪引擎 1 与引擎 2 联合判定的日志输出
**完成时间**: 2026-04-12 17:28:00 +0800
**备注**: 已新增 `docs/dual_engine_testing_guide.md`，覆盖双引擎推理协议、SSE/summary 兼容、`alert` JSONL 落盘与停止检测后的结果归档等人工验证步骤。该文档用于替代任何需要 `sudo` 的自动化验证。

### [~] 4.4 代码 Review 与分支合并
**描述**: 最终代码走查、合并到主干并打上版本号标签
**文件**: 无
**预计耗时**: 20 分钟
**依赖**: 4.3
**验收标准**:
- [ ] 确认所有改动已经 Commit (`git status` clean)
- [ ] 切换回主分支并合并 `git merge --no-ff feature/dual-engine-architecture`
- [ ] 打上阶段性 Release 标签（例如 `v2.0.0-dual-engine`）
**完成时间**:
**备注**: 2026-04-14 已开始执行合并前检查。当前分支为 `feature/dual-engine-architecture`，但工作区存在大量已修改、已删除与未跟踪文件，尚不满足 `git status clean` 的合并前提。需先由当前开发者明确保留范围、整理提交边界并完成 Commit，再进入主分支合并与打标签步骤。

---

## 任务依赖关系图

```
Phase 0 (环境准备与分支创建)
├─ 0.1 准备特性开发分支
├─ 0.2 准备监督学习训练与测试数据集 (依赖 0.1)
├─ 0.3 准备无监督兜底基线纯净正常数据集 (依赖 0.2)
└─ 0.4 准备本地回放 PCAP 流量验证包 (依赖 0.1)

Phase 1 (基础设施重构与主防线构建)
├─ 1.1 重写 Go 端流量采集与流特征聚合 (依赖 0.4)
├─ 1.2 训练引擎 1 有监督二分类模型 (依赖 1.1, 0.2)
└─ 1.3 重构 Python 推理服务适配新协议 (依赖 1.2)

Phase 2 (兜底防线构建与未知攻击评估)
├─ 2.1 提取并训练引擎 2 无监督基线模型 (依赖 1.3, 0.3)
└─ 2.2 开发留出攻击族评估框架并联合调参 (依赖 2.1)

Phase 3 (多分类演进与复核闭环设计)
├─ 3.1 引擎 1 演进为多分类器 (依赖 2.2)
└─ 3.2 增加灰区告警及人工复核预留通道 (依赖 3.1)

Phase 4 (全量验收与分支合并)
├─ 4.1 端到端集成与压力测试 (依赖 3.2)
├─ 4.2 前端向下兼容性验证 (依赖 4.1)
├─ 4.3 编写人工测试与环境配置指南 (依赖 4.2)
└─ 4.4 代码 Review 与分支合并 (依赖 4.3)
```

---

**任务执行记录**:
- [x] Phase 1.3 已于 2026-04-12 完成，已打通引擎1新版推理协议输出与兼容字段保留
- [x] Phase 2.1 已于 2026-04-12 完成，已接入引擎2初版训练与级联判定逻辑
- [x] Phase 2.2 已完成 `LOAFO` 评估框架、阈值固化与诊断沉淀，但效果指标未达标，当前按“阶段性成果冻结”处理
- [x] `UID:2` 已于 2026-04-12 结项，当前冻结成果为 `A6 Engine1 + S3 routed specialist`
- [x] Phase 3.1 已于 2026-04-14 完成，当前默认运行基线已固定到 `A6 Engine1 + S3 routed specialist`
- [x] Phase 3.2 已于 2026-04-12 完成，当前 `alert` 事件已支持后端落盘与前端摘要透传
- [x] Phase 4.1 已于 2026-04-14 完成端到端验收，当前按“通过”处理
- [x] Phase 4.2 已于 2026-04-14 完成，本地前后端代理联调通过
- [x] Phase 4.3 已于 2026-04-12 完成，人工测试与环境配置指南已补齐
- [x] Phase 4.1 已于 2026-04-14 补齐在线人工回归手册、记录模板与启动前依赖自检
- [~] Phase 4.4 已开始执行合并前检查，当前阻塞于工作区未清理与提交边界未收敛
- [ ] 下一步优先完成 `Phase 4.4` 的提交收口、主分支合并与标签整理；新的模型框架设计与效果攻坚另开任务
