# 缺陷追踪任务记录

| UID | 简述 | 发现时间 | 分支名 | 修复状态 | 设计方案 | 计划 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | 扫描开启后无流量写入，底层网卡监听协程未启动 | 2026-04-10 | fix/bug-1-start-collector | 已修复 | [查看](./TASKS/缺陷修复-(UID: 1)/proposal.md) | [查看](./TASKS/缺陷修复-(UID: 1)/plan.md) |
| 2 | 启动脚本备份日志时权限被拒绝 | 2026-04-10 | fix/bug-2-permission-denied-in-start-sh | 已修复 | [查看](./TASKS/缺陷修复-(UID: 2)/proposal.md) | [查看](./TASKS/缺陷修复-(UID: 2)/plan.md) |
| 3 | Python 消费者 wakeup() 异常导致关闭报错 | 2026-04-10 | fix/bug-3-python-consumer-wakeup | 已修复 | [查看](./TASKS/缺陷修复-(UID: 3)/proposal.md) | [查看](./TASKS/缺陷修复-(UID: 3)/plan.md) |
| 4 | Shell 脚本双重触发退出逻辑导致重复关闭 | 2026-04-10 | fix/bug-4-shell-double-shutdown | 已修复 | [查看](./TASKS/缺陷修复-(UID: 4)/proposal.md) | [查看](./TASKS/缺陷修复-(UID: 4)/plan.md) |
| 5 | Shell 脚本退出时未等待后台服务结束导致终端日志串行 | 2026-04-10 | fix/bug-5-shell-shutdown-wait | 已修复 | [查看](./TASKS/缺陷修复-(UID: 5)/proposal.md) | [查看](./TASKS/缺陷修复-(UID: 5)/plan.md) |
| 6 | Go后端非IP数据包解析引发空指针解引用导致服务崩溃 | 2026-04-10 | fix/bug-6-collector-nil-pointer | 已修复 | [查看](./TASKS/缺陷修复-(UID: 6)/proposal.md) | [查看](./TASKS/缺陷修复-(UID: 6)/plan.md) |

# 开发任务记录

| UID | 简述 | 创建时间 | 分支名 | 开发状态 | 设计方案 | 计划 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | 检测模块升级双引擎架构 | 2026-04-11 | feature/dual-engine-architecture | 已完成（已合并 / 已打标签） | [查看](./TASKS/开发任务-(UID: 1)/proposal.md) | [查看](./TASKS/开发任务-(UID: 1)/plan.md) |
| 2 | Engine1 Infilteration FNR 模型效果攻坚 | 2026-04-12 | feature/infilteration-fnr-optimization | 已完成（结项） | [查看](./TASKS/开发任务-(UID: 2)/proposal.md) | [查看](./TASKS/开发任务-(UID: 2)/plan.md) |
| 3 | 强特征自动化攻击检测架构重塑 | 2026-04-14 | feature/strong-feature-attacks | 已完成（人工联调验收通过） | [查看](./TASKS/开发任务-(UID: 3)/proposal.md) | [查看](./TASKS/开发任务-(UID: 3)/plan.md) |
| 4 | Python 模块离线集成测试 | 2026-04-15 | feature/python-module-integration-test | 已完成（本地验证通过 / 已合并 main） | [查看](./TASKS/开发任务-(UID: 4)/proposal.md) | [查看](./TASKS/开发任务-(UID: 4)/plan.md) |
| 5 | 细粒度攻击类型分类 | 2026-04-15 | feature/fine-grained-attack-classification | 已完成（本地验证通过 / 已合并 main） | [查看](./TASKS/开发任务-(UID: 5)/proposal.md) | [查看](./TASKS/开发任务-(UID: 5)/plan.md) |
| 6 | 真实细粒度攻击分类器训练与接入 | 2026-04-16 | feature/real-attack-classifier-training | 已完成（本地验证通过 / 已合并 main） | [查看](./TASKS/开发任务-(UID: 6)/proposal.md) | [查看](./TASKS/开发任务-(UID: 6)/plan.md) |
