# GuardFlow 双引擎架构人工测试指南

> 更新日期：2026-04-12
> 适用范围：`UID:1` 当前阶段工程交付验证

## 1. 目的

本指南用于人工验证当前双引擎架构主链路是否可用，重点覆盖：

- Go 抓包与流级特征聚合是否正常输出
- Python 推理结果是否符合双引擎协议
- `known_attack` / `suspect_attack` / `unknown_suspect` / `benign` 四类结果是否能被后端与前端正确消费
- `alert` 事件是否会落盘到本地 JSON Lines 日志

注意：

- 涉及真实网卡抓包的步骤需要 `sudo`
- 按仓库约定，不要把需要 `sudo` 的验证写入自动化测试流程

## 2. 环境准备

1. 确认 Kafka 已启动，默认地址为 `localhost:9092`
2. 确认仓库根目录存在可用模型文件与正确的 `MODEL_SHA256`
3. 确认 `config.json` 中以下路径可写：
   - `result_log_path`
   - `alert_log_path`

当前默认运行基线为：

- `MODEL_PATH=python/model/guardflow_xgboost_phase3_a6.pkl`
- `MODEL_SHA256=7c2201a3e614119e689a8a655db06498ac319d204484c78b7b03b7c94ec1ff55`

当前默认路径：

```json
{
  "result_log_path": "result/result.log",
  "alert_log_path": "result/alerts.jsonl"
}
```

启动前请先确认同一个 Python 解释器同时具备 `kafka-python` 与 `xgboost`：

```bash
./.venv/bin/python -c 'import kafka, xgboost; print("venv ok")'
```

如果你实际运行的是系统 `python3`，则改用：

```bash
python3 -c 'import kafka, xgboost; print("python3 ok")'
```

推荐先执行预检查：

```bash
./.venv/bin/python -m python.service.predictor --preflight
```

若 `./.venv` 缺少运行时依赖，请换用已安装完整依赖的解释器；`start.sh` 当前会自动选择同时具备这两个依赖的 Python。

## 3. 启动服务

分别启动后端和前端。

后端：

```bash
go run cmd/server/main.go
```

前端：

```bash
cd web
npm run dev
```

如果需要真实网卡抓包，请使用：

```bash
sudo CAPTURE_DEVICE=en0 go run cmd/server/main.go
```

将 `en0` 替换为实际网卡名。

## 4. 验证流级特征输出

使用本地 PCAP 样本配合抓包链路联调，人工观察 Kafka 中的 `guardflow.parsed.flows` 输出，确认字段至少包含：

- `id`
- `src_ip` / `dst_ip`
- `src_port` / `dst_port`
- `protocol`
- `features`

重点核对 `features` 中是否包含当前双引擎依赖的流级统计值，例如：

- `flow_duration`
- `flow_bytes`
- `flow_pkts`
- `fwd_iat_*` / `bwd_iat_*`
- `active_*` / `idle_*`

## 5. 验证推理协议

人工观察 Kafka `guardflow.infer.results` 的消息，确认每条推理结果都包含：

- `engine1_label`
- `engine1_score`
- `engine2_score`
- `final_decision`
- `action`
- `reason_code`
- 向下兼容字段 `is_attack` 和 `score`

四类判定的预期语义如下：

- `known_attack`: `action=block`
- `suspect_attack`: `action=alert`
- `unknown_suspect`: `action=alert`
- `benign`: `action=pass`

## 6. 验证后端摘要与前端兼容

启动系统后，访问：

- `GET /api/detect/summary`
- `GET /api/detect/stream`

检查要点：

1. `summary.total` 会持续增长
2. `summary.anomaly` 会统计 `block` 和 `alert` 两类事件
3. `byType` 中能看到 `Attack`、`Unknown` 或其他攻击类型桶
4. 前端最近记录列表能显示：
   - 时间
   - 源/目标地址与端口
   - 协议
   - 决策状态
   - 分数
   - `reason_code`

## 7. 验证本地告警落盘

产生至少一条 `suspect_attack` 或 `unknown_suspect` 后，检查：

```bash
tail -n 20 result/alerts.jsonl
```

每条 JSONL 记录应至少包含：

- `id`
- `attack_type`
- `final_decision`
- `action`
- `reason_code`
- `engine1_score`
- `engine2_score`

验证要求：

- `action=alert` 的事件必须出现在 `result/alerts.jsonl`
- `action=pass` 的事件不应写入该文件

## 8. 停止检测后的结果归档

在页面或 API 调用停止检测后，检查：

```bash
tail -n 20 result/result.log
```

确认完整推理结果已写入总结果日志，且字段与 Kafka 推理协议一致。

## 9. 人工验收结论模板

评审时可按以下格式记录：

```text
[通过/不通过] 流级特征输出
[通过/不通过] 双引擎推理协议
[通过/不通过] SSE / Summary 前端兼容
[通过/不通过] alert JSONL 落盘
[通过/不通过] 停止检测后的结果归档
备注：
```

在线 Kafka/PCAP/压力回放的完整执行版步骤见 [phase4-online-validation-2026-04-14.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/docs/phase4-online-validation-2026-04-14.md:1)。
