# Phase 4 手工回归记录

> 日期：2026-04-14
> 范围：`UID:1` 的 `Phase 4.1` / `Phase 4.2`

## 1. 背景

本次回归目标是验证：

- 前端是否能正常消费当前 Go 后端的 REST 与 SSE 协议
- 当前双引擎结果字段是否已被后端摘要与前端展示链路正确消费
- `alert` 事件是否落盘
- `stop` 后总结果是否归档

由于当前会话环境中：

- `localhost:9092` 无可用 Kafka
- 仓库规则要求涉及 `sudo` 网卡抓包的自动化验证全部改为人工测试

因此本次采用离线验证模式完成 `Phase 4` 的本地回归。

## 2. 验证方式

后端启动命令：

```bash
env \
  GOCACHE=/abs/path/.gocache \
  DISABLE_RUNTIME_SERVICES=1 \
  SUMMARY_SEED_PATH=/abs/path/testdata/manual/phase4_seed_results.jsonl \
  ALERT_LOG_PATH=/tmp/guardflow-phase4-alerts.jsonl \
  RESULT_LOG_PATH=/tmp/guardflow-phase4-results.jsonl \
  go run cmd/server/main.go
```

前端启动命令：

```bash
cd web
npm run dev -- --host 127.0.0.1 --port 4173
```

离线种子结果文件：

```text
testdata/manual/phase4_seed_results.jsonl
```

该文件覆盖四种决策：

- `known_attack`
- `suspect_attack`
- `unknown_suspect`
- `benign`

## 3. 实际验证项

### 3.1 后端 summary

验证命令：

```bash
curl -s http://127.0.0.1:8080/api/detect/summary
```

结果：

- `total = 4`
- `anomaly = 3`
- `Attack` 桶包含 `known_attack` 与 `suspect_attack`
- `Unknown` 桶包含 `unknown_suspect`

结论：

- 后端已按当前双引擎语义统计 `block + alert`

### 3.2 SSE 初始帧

验证命令：

```bash
curl -sN --max-time 2 http://127.0.0.1:8080/api/detect/stream | sed -n '1,4p'
```

结果：

- 首帧已携带完整 `summary`
- 不再是空摘要

结论：

- 前端首次连接即可获得当前状态与汇总

### 3.3 前端代理链路

验证命令：

```bash
curl -s http://127.0.0.1:4173/api/detect/summary
curl -s http://127.0.0.1:4173/api/detect/status
curl -s -X POST http://127.0.0.1:4173/api/detect/pause
```

结果：

- `Vite -> /api proxy -> Go backend` 通路正常
- 代理下的 REST 请求返回与后端直连一致

结论：

- `Phase 4.2` 所需的前后端联调链路已打通

### 3.4 状态切换

验证命令：

```bash
curl -s http://127.0.0.1:8080/api/detect/status
curl -s -X POST http://127.0.0.1:8080/api/detect/start
curl -s -X POST http://127.0.0.1:8080/api/detect/pause
curl -s -X POST http://127.0.0.1:8080/api/detect/stop
```

结果：

- `idle -> running -> paused -> idle` 状态切换正常

### 3.5 告警落盘与结果归档

验证文件：

- `/tmp/guardflow-phase4-alerts.jsonl`
- `/tmp/guardflow-phase4-results.jsonl`

结果：

- `alerts.jsonl` 仅包含 `suspect_attack` 与 `unknown_suspect`
- `results.jsonl` 包含全部 4 条种子结果

结论：

- `alert` 事件实时落盘正常
- `stop` 后总结果归档正常

## 4. 当前结论

### 4.2 前端向下兼容性验证

结论：通过

### 4.1 端到端集成与压力测试

结论：部分完成

已完成：

- 离线端到端主链路回归
- REST / SSE / 代理 / 落盘 / 归档验证

未完成：

- 基于真实 Kafka 的在线消息链路回归
- 基于真实网卡抓包或 `tcpreplay` 的人工压力验证
- 准生产指标回归

## 5. 后续动作

1. 保持当前离线验证模式，用于不依赖 Kafka 的快速联调。
2. 在具备 Kafka 与 `sudo` 网卡权限的人工环境中，按 `docs/dual_engine_testing_guide.md` 补完真实流量压力回归。
3. `UID:1` 后续优先进入 `Phase 3.1` 收尾与 `Phase 4.4` 合并准备。
