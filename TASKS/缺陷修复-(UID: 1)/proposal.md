# 缺陷设计方案 (UID: 1)

## 1. 缺陷定位
- **出现现象**：前端或接口发送 `POST /api/detect/start` 请求后，接口返回状态为 `running`，但系统实际没有任何流量写入和输出，底层网络抓包并没有生效。
- **影响代码**：
  - `cmd/server/main.go` : `server.RegisterStart` 注册的闭包函数
  - `internal/api/server.go` : `handleStart` 方法

## 2. 源码逻辑分析
问题核心在于状态更新的时序与检查逻辑冲突：
1. `internal/api/server.go` 中的 `handleStart` 会首先调用 `state.SetStatus(model.StatusRunning)` 将系统状态改为 `Running`。
2. 随后调用注册的回调 `startFn()`。
3. 在 `cmd/server/main.go` 注册的 `startFn` 闭包开头，存在一个保护性检查：`if stateMgr.Status() == model.StatusRunning { return nil }`。
4. 由于第一步中状态已经被修改为 `Running`，该检查恒成立，导致函数直接返回 `nil`。
5. 后续唤醒控制器并启动底层网卡抓包监听逻辑的协程 `collector.Run(ctx)` 永远无法被执行，导致无流量写入。

## 3. 解决方案
去除 `cmd/server/main.go` 内 `server.RegisterStart` 闭包中多余的状态检查代码。由于 `internal/api/server.go` 的 `handleStart` 方法内部已经完成了严格的状态机流转校验（防止重复启动等非法流转），所以在实际的 `startFn` 回调中，无需再次校验状态是否为 `Running`。移除这段阻塞代码以解开逻辑死结。

## 4. 验收标准
1. 发送 `POST /api/detect/start` 成功返回 `{ "status": "running" }` 响应内容。
2. 断点可正常进入 `cmd/server/main.go` 内注册闭包里的 `control.Resume()` 与 `collector.Run(ctx)` 逻辑分支。
3. 后端服务成功激活 `gopacket` 底层抓包网卡，可观察到解析流量持续流入或被写入 Kafka。