# 缺陷修复设计方案 — UID: 7

**简述**: 第二次启动后前端流量不更新（Context 复用导致采集/消费协程立即退出）

---

## 1. 根因分析

本缺陷由 `cmd/server/main.go` 中 **单一 `context.Context` 的生命周期管理错误** 引发，具体包含以下 4 个子问题：

### Bug 1.1: Context 永久取消后无法复用（核心根因）

```go
// main.go:61 — 应用启动时创建唯一的 context
ctx, cancel := context.WithCancel(context.Background())

// main.go:108 — startFn 中复用同一个 ctx
go func() {
    if err := collector.Run(ctx); err != nil { ... }
}()

// main.go:124 — stopFn 中取消该 ctx
cancel()
```

Go 的 `context.Context` 是一次性的：一旦 `cancel()` 被调用，`ctx.Done()` 通道立即关闭且**永不恢复**。第一次 stop 后，`ctx` 已被取消。第二次 start 时，`collector.Run(ctx)` 中的 `select` 循环（`collector.go:193-199`）在首次迭代时立即命中 `ctx.Done()`，直接返回，**网卡抓包从未开始**。

### Bug 1.2: Kafka Consumer 仅在启动时创建一次

```go
// main.go:88-92 — consumer 仅在 main() 中启动一次
go func() {
    if err := consumer.Start(ctx); err != nil { ... }
}()
```

Consumer 在首次 `cancel()` 后退出且**不会被重启**。第二次 start 后，即使 collector 能工作（修复 Bug 1.1 后），推理结果也无法从 Kafka 消费，前端的 SSE 推送链（consumer → summaryTracker → hub.Broadcast → SSE clients）断裂。

### Bug 1.3: 缺少 Goroutine 生命周期同步

当前 collector goroutine 通过 `go func()` 启动后，没有任何机制等待其完成或检测其退出状态。stop 时调用 `cancel()` 后直接写结果日志，**未等待 collector 完成最后的 flush**，存在竞态条件。

### Bug 1.4: start 前未检查 collector/consumer 存活状态

`startFn` 无条件启动新的 collector goroutine，不检查前一个实例是否仍在运行，可能导致多个 goroutine 并发操作同一网卡。

### 因果链

```
第一次 start → collector.Run(ctx) 正常抓包 ✓
     ↓
第一次 stop → cancel() → ctx.Done() 关闭 → collector 退出、consumer 退出
     ↓
第二次 start → collector.Run(ctx) → ctx.Done() 已关闭 → 立即返回 ✗
     ↓
前端不更新（无流量经过 collector → Kafka → consumer → SSE pipeline）
```

---

## 2. 现有测试分析

### 唯一相关测试: `TestStartEndpointStartsCollectorAfterStateTransitionsToRunning`（main_test.go:58-100）

**未发现此 Bug 的原因**:
1. 测试只验证**第一次 start**，未覆盖「stop → start」的完整生命周期
2. 测试创建了新的 `context.WithCancel`，与生产代码的 context 共享模式不同
3. 测试使用 `context.WithCancel` + `defer cancel()`，从未真正取消 context
4. `collector.Run(ctx)` 的错误返回值被丢弃（`_ = collector.Run(ctx)`），未验证

**结论**: 现有测试的覆盖范围不足以捕获此 Bug，需要新增回归测试。

---

## 3. 修复方案

### 方案概述

将**单一长期 context** 替换为**每次 start 独立的 per-run context + WaitGroup 同步**。

### 具体变更

#### 3.1 引入 Per-Run Context 与 WaitGroup

```go
// main.go 中新增字段
var (
    runCtx    context.Context
    runCancel context.CancelFunc
    runWg     sync.WaitGroup
)
```

- `startFn` 中：创建新的 `runCtx, runCancel = context.WithCancel(context.Background())`，通过 `runWg.Add(1)` 追踪 collector goroutine
- `stopFn` 中：调用 `runCancel()`，然后 `runWg.Wait()` 等待 collector 完成 flush
- 移除全局 `ctx, cancel`

#### 3.2 每次 Start 重启 Kafka Consumer

```go
// startFn 中追加
go func() {
    if err := consumer.Start(runCtx); err != nil {
        log.Println("consumer stopped:", err)
    }
}()
```

（需要确认 `consumer.Start()` 支持重复调用；若不支持，需在 `stopFn` 中 `consumer.Close()` 后重建 consumer。）

#### 3.3 添加存活检查

`startFn` 中启动 collector 前，检查是否已有 goroutine 在运行（通过 `runCancel != nil` 判断），防止重复启动。

#### 3.4 应用级 Context 保留用于信号处理

保留原始的 `ctx` 仅用于监听 `SIGINT/SIGTERM`，不再传递给 collector 或 consumer。

### 影响范围

| 文件 | 变更 |
| :--- | :--- |
| `cmd/server/main.go` | 移除共享 ctx，引入 per-run ctx + WaitGroup；startFn/stopFn 重写 |
| `cmd/server/main_test.go` | 新增回归测试 `TestStopThenStartRestartsCollector` |
| `internal/kafka/consumer.go` | 检查 `Start()` 重复调用安全性（可能需要修复） |

### 不涉及的变更

- `internal/capture/collector.go` — `Run(ctx)` 方法本身的实现是正确的
- `internal/api/server.go` — start/stop handler 逻辑不变
- 前端代码

---

## 4. 回归测试设计

### 4.1 `TestStopThenStartRestartsCollectorAndConsumer`

**测试场景**: 模拟完整的 stop → start 循环

1. 创建 stub collector/consumer，通过 channel 验证调用次数
2. 第一次 POST `/api/detect/start` → 验证 collector.OpenLive 被调用（第 1 次）
3. POST `/api/detect/stop` → 等待 collector goroutine 退出
4. 第二次 POST `/api/detect/start` → 验证 collector.OpenLive 被再次调用（第 2 次）
5. 验证状态转换正确：Idle → Running → Idle → Running

**关键断言**: 第二次 start 后，`stubCapture.called` channel 被关闭（表示 OpenLive 被调用），而非超时。

### 4.2 `TestContextCancellationPreservesFlushBeforeExit`

**测试场景**: 验证 stop 时 collector 的 flushAll 在返回前被调用

1. 使用带缓冲的 stub publisher，记录 PublishParsed 调用
2. start → 注入数据包 → stop
3. 验证 `PublishParsed` 被调用（证明 flush 发生）
