# GuardFlow 缺陷修复进度总结 (UID: 3)

> 最后更新: 2026-04-10

## 当前状态

**已完成**: Phase 1 ~ Phase 4
**待执行**: 无

> 注: Python 消费者 wakeup() 异常导致关闭报错 的问题修复计划。

---

## Phase 1: 准备修复环境 (预计 5 分钟)

### [x] 1.1 准备修复分支
**描述**: 隔离缺陷修复环境，保证不影响主分支代码
**文件**: 无
**预计耗时**: 5 分钟
**依赖**: 无
**验收标准**:
- [x] 基于当前主分支执行 `git checkout -b fix/bug-3-python-consumer-wakeup`
- [x] 确认通过 `git branch` 显示当前所处分支为 `fix/bug-3-python-consumer-wakeup`
**完成时间**: 2026-04-10 18:33:50 CST
**备注**: 已创建并切换到修复分支 `fix/bug-3-python-consumer-wakeup`

---

## Phase 2: 修复信号处理函数逻辑 (预计 5 分钟)

### [x] 2.1 移除 consumer.wakeup() 调用
**描述**: 移除不存在的方法调用，依靠 stop_signal 自然终止轮询
**文件**: `python/service/predictor.py`
**预计耗时**: 5 分钟
**依赖**: 1.1
**验收标准**:
- [x] 打开 `python/service/predictor.py` 文件，定位到 `handle_shutdown` 函数
- [x] 删除 `consumer.wakeup()` 这一行代码
- [x] 确认修改后仅包含 `stop_signal.set()`
- [x] 执行 `git add python/service/predictor.py`，并 `git commit -m "fix: remove invalid consumer.wakeup() call on shutdown"`
**完成时间**: 2026-04-10 18:34:38 CST
**备注**: 已移除 `kafka-python` 不支持的 `consumer.wakeup()` 调用，关闭流程改为依赖 `poll(timeout_ms=1000)` 超时后自然退出

---

## Phase 3: 效果验证 (预计 10 分钟)

### [x] 3.1 验证服务优雅关闭行为
**描述**: 验证代码修改是否解决了退出服务时的 AttributeError 与后续异常
**文件**: 无
**预计耗时**: 10 分钟
**依赖**: 2.1
**验收标准**:
- [x] 执行 `./start.sh` 启动 GuardFlow 所有服务
- [x] 待服务正常启动后，按下 `Ctrl+C` 触发关闭信号
- [x] 观察终端输出日志，确认不再抛出 `AttributeError: 'KafkaConsumer' object has no attribute 'wakeup'`
- [x] 确认不再抛出 `PythonFinalizationError: cannot join thread at interpreter shutdown`
**完成时间**: 2026-04-10 18:38:53 CST
**备注**: 用户手动验证通过；关闭阶段仅出现 Kafka 协调请求取消相关噪声日志，不影响本缺陷验收

---

## Phase 4: 合并收尾 (预计 5 分钟)

### [x] 4.1 合并分支与结束跟踪记录
**描述**: 验证通过后，将修复分支合入主分支，并对任务进行收尾登记
**文件**: `TASKS.md`, `TASKS/缺陷修复-(UID: 3)/plan.md`
**预计耗时**: 5 分钟
**依赖**: 3.1
**验收标准**:
- [x] 切换回主分支：`git checkout main`
- [x] 合并修复分支：`git merge fix/bug-3-python-consumer-wakeup`
- [x] 更新 `TASKS.md` 中的“修复状态”列为“已修复”
- [x] 更新 `TASKS/缺陷修复-(UID: 3)/plan.md`，将本计划所有的 `[ ]` 变更为 `[x]`，补充完成时间和备注
- [x] 执行 `git add TASKS.md TASKS/缺陷修复-(UID: 3)/plan.md TASKS/缺陷修复-(UID: 3)/proposal.md`，并执行 `git commit -m "docs: update bug-3 status to resolved and close plan"`
**完成时间**: 2026-04-10 18:38:53 CST
**备注**: 文档已更新，随后执行分支切换与合并收尾

---

## 任务依赖关系图

```
Phase 1 (准备修复环境)
└─ 1.1 准备修复分支

Phase 2 (修复信号处理函数逻辑)
└─ 2.1 移除 consumer.wakeup() 调用 (依赖 1.1)

Phase 3 (效果验证)
└─ 3.1 验证服务优雅关闭行为 (依赖 2.1)

Phase 4 (合并收尾)
└─ 4.1 合并分支与结束跟踪记录 (依赖 3.1)
```

---

**任务执行记录**:
- [x] 已完成 Phase 1.1：创建并确认修复分支 `fix/bug-3-python-consumer-wakeup`
- [x] 已完成 Phase 2.1：移除 `consumer.wakeup()` 并准备进入关闭流程验证
- [x] 已完成 Phase 3.1：用户手动验证 Ctrl+C 关闭流程，不再出现 `consumer.wakeup` 与 `PythonFinalizationError`
- [x] 已完成 Phase 4.1：更新任务状态并执行分支合并收尾
