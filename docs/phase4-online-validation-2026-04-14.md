# GuardFlow Phase 4.1 在线手工回归手册

> 日期：2026-04-14
> 适用范围：`UID:1 / Phase 4.1`

## 1. 目标

本手册用于在具备 Kafka 与 `sudo` 网卡权限的人工环境中完成 `Phase 4.1` 收尾，覆盖：

- 真实 Kafka 在线消息链路
- 真实网卡抓包或 PCAP 回放
- `known_attack` / `suspect_attack` / `unknown_suspect` / `benign` 四类决策端到端语义
- `alert` 落盘、`stop` 归档、前端面板联动
- 人工压力注入期间的稳定性观察

## 2. 环境前置检查

先确认同一个 Python 解释器同时具备 `kafka-python` 与 `xgboost`：

```bash
./.venv/bin/python -c 'import kafka, xgboost; print("venv ok")'
```

如果使用系统 `python3` 运行：

```bash
python3 -c 'import kafka, xgboost; print("python3 ok")'
```

说明：

- `start.sh` 现在会自动优先选择同时具备上述两个依赖的解释器
- 如果 `./.venv` 和系统 `python3` 分别只装了一半依赖，启动会在预检查阶段直接失败

再确认：

1. Kafka 已启动，默认地址 `localhost:9092`
2. `CAPTURE_DEVICE` 为真实可监听网卡
3. `MODEL_PATH` 与 `MODEL_SHA256` 指向当前冻结基线 `A6 Engine1`
4. `result/` 目录可写

推荐先跑预检查：

```bash
MODEL_PATH=./python/model/guardflow_xgboost_phase3_a6.pkl \
MODEL_SHA256=7c2201a3e614119e689a8a655db06498ac319d204484c78b7b03b7c94ec1ff55 \
MODEL_ALLOWLIST_FILES=$PWD/python/model/guardflow_xgboost_phase3_a6.pkl \
MODEL_OWNER_UID=$(id -u) \
MODEL_OWNER_GID=$(id -g) \
FEATURE_KEYS=$(ROOT_DIR=$PWD ./.venv/bin/python -c 'import os, sys; from pathlib import Path; root = Path(os.environ["ROOT_DIR"]); sys.path.insert(0, str(root / "python")); import train_model; print(",".join(train_model.FEATURE_KEYS))') \
./.venv/bin/python -m python.service.predictor --preflight
```

若 `./.venv` 缺少 `kafka-python`，请改用已经安装完整依赖的解释器执行同一命令。

## 3. 启动方式

推荐直接使用一体化启动：

```bash
CAPTURE_DEVICE=en0 ./start.sh
```

如果需要分开观察日志，可分别启动：

```bash
sudo -E go run cmd/server/main.go
```

```bash
./.venv/bin/python -m python.service.predictor
```

```bash
cd web
npm run dev
```

## 4. 在线观察窗口

建议至少准备 4 个终端：

1. Go 服务日志
2. Python predictor 日志
3. Kafka `guardflow.parsed.flows` 观察窗口
4. Kafka `guardflow.infer.results` 观察窗口

若本机安装了 `kcat`，可直接使用：

```bash
kcat -b localhost:9092 -t guardflow.parsed.flows -C -J
```

```bash
kcat -b localhost:9092 -t guardflow.infer.results -C -J
```

若没有 `kcat`，改用 Kafka 自带 consumer。

## 5. 流量回放与压力注入

### 5.1 单次功能回放

先回放 benign 样本：

```bash
sudo tcpreplay --intf1=en0 testdata/pcap/benign_http_sample.pcap
```

再回放恶意样本：

```bash
sudo tcpreplay --intf1=en0 testdata/pcap/malicious_syn_flood_sample.pcap
```

### 5.2 人工压力注入

按人工方式分批回放，不要写入自动化测试：

```bash
for round in {1..20}; do
  sudo tcpreplay --intf1=en0 testdata/pcap/malicious_syn_flood_sample.pcap
done
```

观察期间重点确认：

- Go 进程无 panic
- Python predictor 无持续 traceback
- 进程内存未持续异常增长
- 前端面板仍能刷新 summary 与最近记录

## 6. 验收步骤

### 6.1 流级特征输出

检查 `guardflow.parsed.flows` 中至少包含：

- `id`
- `src_ip` / `dst_ip`
- `src_port` / `dst_port`
- `protocol`
- `features`

并确认 `features` 中存在流级统计值，如：

- `flow_duration`
- `flow_bytes`
- `flow_pkts`
- `fwd_iat_*` / `bwd_iat_*`
- `active_*` / `idle_*`

### 6.2 推理结果协议

检查 `guardflow.infer.results` 中每条消息至少包含：

- `engine1_label`
- `engine1_score`
- `engine2_score`
- `final_decision`
- `action`
- `reason_code`
- `is_attack`
- `score`

四类语义应满足：

- `known_attack -> action=block`
- `suspect_attack -> action=alert`
- `unknown_suspect -> action=alert`
- `benign -> action=pass`

### 6.3 REST / SSE / 前端联动

检查：

```bash
curl -s http://127.0.0.1:8080/api/detect/summary
```

```bash
curl -sN --max-time 3 http://127.0.0.1:8080/api/detect/stream | sed -n '1,4p'
```

确认：

- `summary.total` 持续增长
- `summary.anomaly` 同时统计 `block` 和 `alert`
- SSE 首帧直接带当前 `summary`
- 前端图表与最近记录列表无报错

### 6.4 告警落盘与归档

检查：

```bash
tail -n 20 result/alerts.jsonl
```

```bash
tail -n 20 result/result.log
```

确认：

- `alert` 事件进入 `result/alerts.jsonl`
- `pass` 事件不进入 `result/alerts.jsonl`
- 停止检测后完整结果归档到 `result/result.log`

## 7. 指标记录方式

`Phase 4.1` 的在线环境主要验证链路稳定性与运行一致性；模型指标以 `UID:2` 冻结评估产物为准，不在本阶段重新发散新框架。

人工回归时建议至少记录：

- benign 回放期间的误报条数
- 恶意回放期间的 `block` / `alert` 条数
- 是否出现进程崩溃、panic、OOM、长时间无响应
- 回归使用的 PCAP 文件、回放轮数、网卡名称、Kafka 地址

## 8. 记录模板

执行完成后，按下面模板写入回归记录：

```text
日期：
执行人：
环境：
- Kafka 地址：
- 抓包网卡：
- Python 解释器：
- MODEL_PATH：
- MODEL_SHA256：

功能回归：
- [通过/不通过] parsed.flows 输出
- [通过/不通过] infer.results 协议
- [通过/不通过] REST / SSE
- [通过/不通过] 前端展示
- [通过/不通过] alerts.jsonl 落盘
- [通过/不通过] stop 后结果归档

压力观察：
- 回放文件：
- 回放轮数：
- 进程是否崩溃：
- 是否出现 OOM：
- 是否出现持续 traceback：

备注：
```
