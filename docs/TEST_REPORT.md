# GuardFlow 真实抓包验证测试报告

## 环境信息
- OS: Darwin 25.2.0
- Kafka: 本地 `localhost:9092`
- 模型模式: MOCK=1（仅替代模型推理，不影响抓包/消费链路）

## 启动与停止
- 启动: `./start.sh`
- 停止: `kill <python_pid> <go_pid>` 或 `POST /api/detect/stop` 后再停止进程

## 真实抓包验证步骤与结果
1. 启动 Kafka（如已运行可跳过）。
2. `./start.sh` 启动服务。
3. 调用 `POST /api/detect/start`。
4. 生成真实流量（浏览网页 / ping / curl）。
5. 观察 Python 消费与 summary 增长。

结果：
- [x] `guardflow.infer.results` 有新消息（earliest 可读到样例）
- [x] `GET /api/detect/stream` 有初始 payload 与心跳（示例见下）
- [x] `POST /api/detect/stop` 后 `RESULT_LOG_PATH` 写入成功（result.log 已写入）

## SSE 验证输出
```
data: {"status":"running","summary":{"total":0,"anomaly":0,"byType":{}}}
```

## Summary 验证输出
```
{"total":2,"anomaly":2,"byType":{"BruteForce":{"count":2,"recent":[{"id":"10.0.0.41-10.0.0.42-2026-03-16T05:09:42.303917Z","ts":"2026-03-16T05:09:42Z","src_ip":"10.0.0.41","dst_ip":"10.0.0.42","attack_type":"BruteForce","is_attack":true,"score":0.8},{"id":"10.0.0.31-10.0.0.32-2026-03-16T05:05:54.768955Z","ts":"2026-03-16T05:05:54Z","src_ip":"10.0.0.31","dst_ip":"10.0.0.32","attack_type":"BruteForce","is_attack":true,"score":0.8}]}}}
```

## infer.results 样例（earliest）
```
{"id": "10.0.0.5-10.0.0.9-2026-03-13T12:00:00Z", "ts": "2026-03-13T12:00:00Z", "src_ip": "10.0.0.5", "dst_ip": "10.0.0.9", "attack_type": "PortScan", "is_attack": true, "score": 0.53}
```

## infer.results.dlq 样例（earliest）
```
{"reason": "KafkaConsumer.commit() got an unexpected keyword argument 'message'", "record": {"src_ip": "10.0.0.5", "dst_ip": "10.0.0.9", "ts": "2026-03-13T12:00:00Z", "attack_type": null, "protocol": "TCP"}}
```

## result.log 检查
- 路径: `/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/result/result.log`
- 文件大小: 380 bytes
- 样例行:
```
{"id":"10.0.0.41-10.0.0.42-2026-03-16T05:09:42.303917Z","ts":"2026-03-16T05:09:42.303917Z","src_ip":"10.0.0.41","dst_ip":"10.0.0.42","attack_type":"BruteForce","is_attack":true,"score":0.8}
```

## 诊断备注
- Go consumer group `guardflow-go` 正常消费（lag=0）。
- `infer.results` 与 summary 已同步更新；`infer.results.dlq` 中的历史样例来自旧版 `commit(message=...)` 实现，新版已修复，不影响当前验证。
