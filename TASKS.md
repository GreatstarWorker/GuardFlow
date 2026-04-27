# 缺陷追踪任务记录

| UID | 简述 | 发现时间 | 分支名 | 修复状态 | 设计方案 | 计划 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | 扫描开启后无流量写入，底层网卡监听协程未启动 | 2026-04-10 | fix/bug-1-start-collector | 已修复 | [查看](./TASKS/缺陷修复-(UID: 1)/proposal.md) | [查看](./TASKS/缺陷修复-(UID: 1)/plan.md) |
| 2 | 启动脚本备份日志时权限被拒绝 | 2026-04-10 | fix/bug-2-permission-denied-in-start-sh | 已修复 | [查看](./TASKS/缺陷修复-(UID: 2)/proposal.md) | [查看](./TASKS/缺陷修复-(UID: 2)/plan.md) |
| 3 | Python 消费者 wakeup() 异常导致关闭报错 | 2026-04-10 | fix/bug-3-python-consumer-wakeup | 已修复 | [查看](./TASKS/缺陷修复-(UID: 3)/proposal.md) | [查看](./TASKS/缺陷修复-(UID: 3)/plan.md) |
| 4 | Shell 脚本双重触发退出逻辑导致重复关闭 | 2026-04-10 | fix/bug-4-shell-double-shutdown | 已修复 | [查看](./TASKS/缺陷修复-(UID: 4)/proposal.md) | [查看](./TASKS/缺陷修复-(UID: 4)/plan.md) |
| 5 | Shell 脚本退出时未等待后台服务结束导致终端日志串行 | 2026-04-10 | fix/bug-5-shell-shutdown-wait | 已修复 | [查看](./TASKS/缺陷修复-(UID: 5)/proposal.md) | [查看](./TASKS/缺陷修复-(UID: 5)/plan.md) |
| 6 | Go后端非IP数据包解析引发空指针解引用导致服务崩溃 | 2026-04-10 | fix/bug-6-collector-nil-pointer | 已修复 | [查看](./TASKS/缺陷修复-(UID: 6)/proposal.md) | [查看](./TASKS/缺陷修复-(UID: 6)/plan.md) |
| 7 | 第二次启动后前端流量不更新（Context 复用导致采集/消费协程立即退出） | 2026-04-27 | fix/bug-7-context-reuse-blocks-second-start | 已修复 | [查看](./TASKS/缺陷修复-(UID: 7)/proposal.md) | [查看](./TASKS/缺陷修复-(UID: 7)/plan.md) |

# 开发任务记录

| UID | 简述 | 创建时间 | 分支名 | 开发状态 | 设计方案 | 计划 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | 检测模块升级双引擎架构 | 2026-04-11 | feature/dual-engine-architecture | 已完成（已合并 / 已打标签） | [查看](./TASKS/开发任务-(UID: 1)/proposal.md) | [查看](./TASKS/开发任务-(UID: 1)/plan.md) |
| 2 | Engine1 Infilteration FNR 模型效果攻坚 | 2026-04-12 | feature/infilteration-fnr-optimization | 已完成（结项） | [查看](./TASKS/开发任务-(UID: 2)/proposal.md) | [查看](./TASKS/开发任务-(UID: 2)/plan.md) |
| 3 | 强特征自动化攻击检测架构重塑 | 2026-04-14 | feature/strong-feature-attacks | 已完成（人工联调验收通过） | [查看](./TASKS/开发任务-(UID: 3)/proposal.md) | [查看](./TASKS/开发任务-(UID: 3)/plan.md) |
| 4 | Python 模块离线集成测试 | 2026-04-15 | feature/python-module-integration-test | 已完成（本地验证通过 / 已合并 main） | [查看](./TASKS/开发任务-(UID: 4)/proposal.md) | [查看](./TASKS/开发任务-(UID: 4)/plan.md) |
| 5 | 细粒度攻击类型分类 | 2026-04-15 | feature/fine-grained-attack-classification | 已完成（本地验证通过 / 已合并 main） | [查看](./TASKS/开发任务-(UID: 5)/proposal.md) | [查看](./TASKS/开发任务-(UID: 5)/plan.md) |
| 6 | 真实细粒度攻击分类器训练与接入 | 2026-04-16 | feature/real-attack-classifier-training | 已完成（本地验证通过 / 已合并 main） | [查看](./TASKS/开发任务-(UID: 6)/proposal.md) | [查看](./TASKS/开发任务-(UID: 6)/plan.md) |

# 测试方案表

> 说明：
> - 本分区用于对应毕业论文第八章“系统测试与结果分析”的总体测试规划。
> - 每个测试项按独立 UID 建立目录，例如 `TASKS/测试任务-(UID: 1)`。
> - 每个测试项的 `proposal.md`、`plan.md` 以及数据记录方式、预期结果、截图/表格产出等文档都保存在各自的 UID 目录下。
> - 涉及 `sudo` 抓包、真实网卡回放、`tcpreplay` 等验证，统一按人工测试方案执行，不纳入自动化测试流水线。

## 测试项目表

| 测试名称 | 目的 | 步骤 | 测试方案 | 测试计划 | 测试状态 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| UID: 1 测试环境与实验平台确认 | 固化论文测试前提，记录硬件、软件、运行时版本、模型版本、数据来源和关键配置，确保第八章结果可复现。 | 1. 记录测试主机 CPU、内存、网卡、操作系统。 2. 记录 Go、Python、Node、npm、Kafka 版本。 3. 记录 `config.json`、模型路径、`MODEL_SHA256`、taxonomy 版本。 4. 记录测试数据集、PCAP、seed 文件来源。 | [查看](./TASKS/测试任务-(UID: 1)/proposal.md) | [查看](./TASKS/测试任务-(UID: 1)/plan.md) | 已完成 |
| UID: 2 流量采集与流级聚合功能测试 | 验证 Go 抓包、协议解析、五元组聚合、flush/timeout、控制状态切换是否符合设计。 | 1. 手动启动 Go 服务或 `start.sh`。 2. 对真实网卡发送或回放测试流量。 3. 观察状态切换、抓包日志、流记录生成情况。 4. 校验暂停、恢复、停止时聚合行为。 | [查看](./TASKS/测试任务-(UID: 2)/proposal.md) | [查看](./TASKS/测试任务-(UID: 2)/plan.md) | 进行中（已补充测试记录） |
| UID: 3 Python 推理结果输出测试 | 验证 predictor 预检、模型加载、Kafka 消费、双引擎决策、攻击类型输出和异常回退逻辑。 | 1. 执行 predictor `--preflight`。 2. 构造或回放 parsed flow 样本。 3. 观察 `attack_type`、`engine1_score`、`engine2_score`、`final_decision`、`reason_code`、`action`。 4. 验证支持家族、OOD、unknown anomaly 三类分支。 | [查看](./TASKS/测试任务-(UID: 3)/proposal.md) | [查看](./TASKS/测试任务-(UID: 3)/plan.md) | 已完成 |
| UID: 4 REST 与 SSE 接口测试 | 验证 `/api/detect/start`、`/pause`、`/stop`、`/summary` 以及 `/api/detect/stream` 的协议正确性和状态同步能力。 | 1. 调用 REST 控制接口。 2. 建立 SSE 连接并观察初始消息、状态变化和心跳。 3. 对照后端状态、summary 数据和前端展示。 4. 验证异常请求和空闲状态返回。 | [查看](./TASKS/测试任务-(UID: 4)/proposal.md) | [查看](./TASKS/测试任务-(UID: 4)/plan.md) | 已完成 |
| UID: 5 前端联动与可视化展示测试 | 验证仪表盘状态展示、统计汇总、攻击类型分桶、最近异常记录和控制面板行为。 | 1. 启动前端开发服务。 2. 建立与 Go 后端的联调环境。 3. 触发正常、告警、停止等场景。 4. 检查页面显示、连接状态和交互反馈。 | [查看](./TASKS/测试任务-(UID: 5)/proposal.md) | [查看](./TASKS/测试任务-(UID: 5)/plan.md) | 已完成 |
| UID: 6 日志归档与告警落盘测试 | 验证 `result.log`、`alerts.jsonl`、summary seed、停止归档和告警筛选逻辑是否正确。 | 1. 运行检测流程并产生正常与异常样本。 2. 停止服务触发归档。 3. 检查结果日志、告警日志、字段完整性和条目数量。 4. 需要时回放 seed 验证摘要恢复。 | [查看](./TASKS/测试任务-(UID: 6)/proposal.md) | [查看](./TASKS/测试任务-(UID: 6)/plan.md) | 已完成 |
| UID: 7 检测效果测试 | 定量评估模型对已知攻击和未知可疑流量的识别能力，产出论文核心指标表。 | 1. 固定测试数据集与样本划分。 2. 运行离线推理或回放流程。 3. 统计准确率、精确率、召回率、误报率、漏报率。 4. 按总体与攻击类型分别汇总结果。 | [查看](./TASKS/测试任务-(UID: 7)/proposal.md) | [查看](./TASKS/测试任务-(UID: 7)/plan.md) | 已完成 |
| UID: 8 误报率与漏报率专项分析 | 分析 benign 误报来源、攻击漏报来源，以及双引擎/特征/样本覆盖造成的影响。 | 1. 从检测效果测试中抽取 FP/FN 样本。 2. 按攻击类型、决策分支、阈值区间进行归类。 3. 分析误报漏报原因。 4. 汇总可解释结论和改进方向。 | [查看](./TASKS/测试任务-(UID: 8)/proposal.md) | [查看](./TASKS/测试任务-(UID: 8)/plan.md) | 已完成 |
| UID: 9 CPU 与内存资源占用测试 | 量化系统轻量级特征，验证 Go、Python、前端及整体联调场景下的资源消耗。 | 1. 选择空闲、正常流量、异常流量、持续运行等场景。 2. 采集 Go、Python、整体进程 CPU 和内存。 3. 记录峰值、均值或典型值。 4. 对照论文目标分析。 | [查看](./TASKS/测试任务-(UID: 9)/proposal.md) | [查看](./TASKS/测试任务-(UID: 9)/plan.md) | 已完成 |
| UID: 10 端到端实时性测试 | 测量从流量进入系统到前端显示告警的链路延迟，支撑秒级告警结论。 | 1. 设计时间戳采集点。 2. 注入或回放可标记的测试流量。 3. 记录抓包、推理、汇总、SSE、前端展示时间。 4. 统计平均值、最大值和典型场景延迟。 | [查看](./TASKS/测试任务-(UID: 10)/proposal.md) | [查看](./TASKS/测试任务-(UID: 10)/plan.md) | 已完成 |
| UID: 11 模型安全加载与可靠性测试 | 验证模型哈希、allowlist、owner、taxonomy 契约、异常输入和依赖异常下的安全性与稳定性。 | 1. 执行正常 preflight。 2. 分别构造错误哈希、非法路径、非法 taxonomy、异常样本等场景。 3. 观察报错与保护行为。 4. 记录恢复路径和系统稳定性。 | [查看](./TASKS/测试任务-(UID: 11)/proposal.md) | [查看](./TASKS/测试任务-(UID: 11)/plan.md) | 已完成 |
