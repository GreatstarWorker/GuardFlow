# 缺陷修复执行计划 — UID: 7

**分支名**: `fix/bug-7-context-reuse-blocks-second-start`

---

## Phase 1: 分支准备

### [x] 1.1 创建修复分支

- **描述**: 从 main 分支创建 `fix/bug-7-context-reuse-blocks-second-start`
- **文件**: 无
- **预计耗时**: 1 min
- **依赖**: 无
- **验收标准**:
  - [x] `git branch` 显示当前在 `fix/bug-7-context-reuse-blocks-second-start`
  - [x] 分支基于最新的 main
- **完成时间**: 2026-04-27
- **备注**: 基于 main 最新提交 9d1c941

---

## Phase 2: 测试先行（TDD）

### [x] 2.1 编写回归测试 — Second Start

- **描述**: 在 `main_test.go` 中新增 `TestStopThenStartRestartsCollector`，模拟完整 stop → start 循环。第一次 start 验证 collector 启动，stop 后等待退出，第二次 start 验证 collector 再次启动。
- **文件**: `cmd/server/main_test.go`
- **预计耗时**: 20 min
- **依赖**: Phase 1
- **验收标准**:
  - [x] 测试编译通过
  - [x] `go test -v -run TestStopThenStartRestartsCollector ./cmd/server/` **失败**（证明 Bug 存在）
  - [x] 测试失败原因与预期一致：第二次 start 后 collector goroutine 立即退出（cancelled ctx was reused）
- **完成时间**: 2026-04-27
- **备注**: 测试失败信息: "2nd start: collector goroutine exited immediately — cancelled ctx was reused"

### [x] 2.2 编写回归测试 — Flush Before Exit

- **描述**: 新增 `TestStopTriggersCollectorFlush`，使用带记录功能的 stub publisher 验证 stop 时 collector 的 flushAll 在 goroutine 退出前被调用。
- **文件**: `cmd/server/main_test.go`
- **预计耗时**: 15 min
- **依赖**: Phase 1
- **验收标准**:
  - [x] 测试编译通过
  - [x] 当前代码下测试通过（-race 无竞态）
- **完成时间**: 2026-04-27
- **备注**: 通过 TCP SYN 包（无 FIN/RST）验证 flushAll 在 ctx.Done 时正确发布剩余 session

---

## Phase 3: 核心代码修复

### [x] 3.1 检查 Kafka Consumer 重复启动安全性

- **描述**: 检查 `internal/kafka/consumer.go` 中 `Start()` 方法是否支持在 `Close()` 后再次调用。如果不支持，需要增加重建 consumer 的逻辑或确保 `Start()` 可重入。
- **文件**: `internal/kafka/consumer.go`
- **预计耗时**: 10 min
- **依赖**: Phase 1
- **验收标准**:
  - [x] 确认 `Start()` 的行为是否可重入
  - [x] 如不可重入，记录所需的额外修改
- **完成时间**: 2026-04-27
- **备注**: 分析结论如下：
  - `Start()` 循环调用 `c.group.Consume(ctx, ...)`，当 ctx 取消时 Consume 返回 `context.Canceled`，循环检测到 `ctx.Err() != nil` 后退出
  - ctx 取消**不会**销毁底层 sarama ConsumerGroup，仅中断当前 Consume 循环
  - **只要 `Close()` 未被调用**，ConsumerGroup 保持有效，`Start()` 传入新 ctx 可再次进入消费循环
  - **`Close()` 不可逆**：一旦调用 `c.group.Close()`，sarama ConsumerGroup 资源被释放，后续 `Start()` 会失败（Consume 返回非 ctx 错误，循环会将其 wrap 后直接 return）
  - 当前 main.go 中 `defer consumer.Close()` 仅在 main 退出时执行，stop/start 循环中不会触发
  - **结论**：`Start()` 在 stop/start 周期内可重入，无需修改 consumer.go。Phase 3.2 仅需在 startFn 中重新启动 consumer goroutine（传入新 runCtx），不调用 Close()

### [x] 3.2 重构 main.go — 引入 Per-Run Context

- **描述**: 在 `cmd/server/main.go` 中：
  1. 移除全局 `ctx, cancel`（保留用于信号处理的独立 context）
  2. 新增 `runCtx`、`runCancel`、`runWg` 变量
  3. 重写 `startFn`：每次创建新的 `runCtx`，启动 collector goroutine 并通过 `runWg.Add(1)` 追踪
  4. 重写 `stopFn`：调用 `runCancel()` 后 `runWg.Wait()` 等待 collector 完成
  5. Consumer 启动移至 `startFn`，或确保在 collector 启动前 consumer 已就绪
  6. 添加 collector goroutine 存活检查，防止重复启动
- **文件**: `cmd/server/main.go`
- **预计耗时**: 30 min
- **依赖**: Phase 3.1
- **验收标准**:
  - [x] 代码编译通过 (`go build ./cmd/server/`)
  - [x] `go vet ./cmd/server/` 无新增警告
  - [x] Phase 2.1 的回归测试通过
  - [x] Phase 2.2 的回归测试通过
  - [x] `go test -race ./cmd/server/` 通过（无数据竞态）
- **完成时间**: 2026-04-27
- **备注**: 全部 4 个测试通过，-race 无竞态。核心修改：per-run context + WaitGroup 替代全局 context。

---

## Phase 4: 验证

### [x] 4.1 运行完整测试套件

- **描述**: 运行 `cmd/server/` 下全部测试，确保无回归。
- **文件**: 无
- **预计耗时**: 5 min
- **依赖**: Phase 3
- **验收标准**:
  - [x] `go test -v -race -cover ./cmd/server/` 全部通过
  - [x] 覆盖率不低于修复前
- **完成时间**: 2026-04-27
- **备注**: cmd/server 4/4 PASS, internal/* 全部通过（api/capture/model/state/stream/summary）, -race 无竞态

### [x] 4.2 手动端到端验证

- **描述**: 在有真实网卡流量的环境中手动测试 stop → start 循环。
  1. 启动服务
  2. POST `/api/detect/start` → 观察前端流量变化
  3. POST `/api/detect/stop` → 确认状态变更
  4. POST `/api/detect/start` → **验证前端流量再次更新**
  5. 重复 2-3 次确认稳定性
- **文件**: 无
- **预计耗时**: 10 min
- **依赖**: Phase 3
- **验收标准**:
  - [x] 第二次及后续 start 后前端流量正常更新
  - [x] 多次 stop/start 循环无异常
  - [x] result.log 正常归档
- **完成时间**: 2026-04-27
- **备注**: 用户手动验证，一切正常

---

## Phase 5: 合并与清理

### [x] 5.1 更新 TASKS.md

- **描述**: 将本缺陷的修复状态更新为「已修复」。
- **文件**: `TASKS.md`
- **预计耗时**: 2 min
- **依赖**: Phase 4
- **验收标准**:
  - [x] TASKS.md 中 UID 7 的「修复状态」为「已修复」
- **完成时间**: 2026-04-27
- **备注**:

### [ ] 5.2 提交并合并到 main

- **描述**: Commit 修复代码，创建 PR（如适用），合并到 main。
- **文件**: 无
- **预计耗时**: 5 min
- **依赖**: Phase 5.1
- **验收标准**:
  - [ ] Commit 信息格式符合 `fix: <description>` 规范
  - [ ] PR 包含测试计划说明
  - [ ] 合并到 main
- **完成时间**:
- **备注**:
