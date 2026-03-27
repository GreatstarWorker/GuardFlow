# Phase-4 在线推理验证（Runbook）

## 目标

验证端到端链路：

1. Go 抓包/发布 parsed topic
2. Python predictor 消费 parsed topic 并产出 result topic
3. 错误样本进入 DLQ
4. Go summary 与 SSE 更新
5. stop 后写出 result log

## 线上契约（当前基线）

以下为当前基线示例，实际以 preflight 输出与 `config.json` 为准：

- 模型：`python/model/guardflow_phase3.pkl`
- SHA256：请以 preflight 输出或 `config.json` 当前值为准
- Active features：
  - `packet_size,dst_port,protocol,window_size,flags,payload_len`
- Kafka:
  - parsed: `guardflow.parsed.flows`
  - result: `guardflow.infer.results`
  - dlq: `guardflow.infer.results.dlq`

## 启动前检查

```bash
python -m python.service.predictor --preflight
```

检查输出：
- `model_path`
- `model_sha256`
- `active_feature_keys`
- `parsed_topic/result_topic/dlq_topic`

## 启动

```bash
./start.sh
```

## 在线验证步骤

### A. 模型加载验证（关键节点）

观察 `start.sh` 输出中 preflight 成功，且 Python 服务正常启动。

### B. 端到端链路验证（关键节点）

1. 触发检测：

```bash
curl -X POST http://localhost:8080/api/detect/start
```

2. 查询 summary：

```bash
curl http://localhost:8080/api/detect/summary
```

3. 观察 SSE：

```bash
curl -N http://localhost:8080/api/detect/stream
```

4. 停止检测并检查 result log：

```bash
curl -X POST http://localhost:8080/api/detect/stop
```

确认 `RESULT_LOG_PATH` 文件已写出。

### C. 异常输入验证（DLQ）

向 parsed topic 注入缺失特征消息，确认 predictor 不崩溃且出现 DLQ 记录。

## 回滚演练（关键节点）

### 标准流程

1. 准备“坏模型”并触发自检拦截（建议两类）：
   - 权限错误：将模型文件设为 group/world writable（如 `chmod 666`）
   - 哈希错误：使用错误的 `MODEL_SHA256`
2. 执行 preflight，确认被拦截（不应进入运行态）
3. 回滚到稳定模型（phase-3）
4. 再次 preflight，确认通过
5. 启动检测并注入验证消息，确认 result topic 与 summary 恢复
6. 停止检测并清理临时坏模型

### 可复用命令模板

> 前置条件：请先进入仓库根目录执行，避免 `$PWD` 指向错误路径。
>
> ```bash
> cd <repo-root>
> source python/venv/bin/activate
> git rev-parse --show-toplevel
> ```
>
> 回滚步骤中的 `<phase3_sha256>` 建议直接从 `config.json` 获取：
>
> ```bash
> python - <<'PY'
> import json
> from pathlib import Path
> print(json.loads(Path('config.json').read_text())['model_sha256'])
> PY
> ```

```bash
# 1) 生成坏模型
cp python/model/guardflow_phase3.pkl python/model/guardflow_bad.pkl

# 2) 场景A：权限错误拦截
chmod 666 python/model/guardflow_bad.pkl
MODEL_PATH="$PWD/python/model/guardflow_bad.pkl" \
MODEL_DIR="$PWD/python/model" \
MODEL_SHA256="deadbeef" \
MODEL_ALLOWLIST_FILES="$PWD/python/model/guardflow_bad.pkl" \
MODEL_OWNER_UID="$(id -u)" \
MODEL_OWNER_GID="$(id -g)" \
FEATURE_KEYS="packet_size,dst_port,protocol,window_size,flags,payload_len" \
python -m python.service.predictor --preflight

# 3) 场景B：哈希错误拦截
chmod 640 python/model/guardflow_bad.pkl
MODEL_PATH="$PWD/python/model/guardflow_bad.pkl" \
MODEL_DIR="$PWD/python/model" \
MODEL_SHA256="deadbeef" \
MODEL_ALLOWLIST_FILES="$PWD/python/model/guardflow_bad.pkl" \
MODEL_OWNER_UID="$(id -u)" \
MODEL_OWNER_GID="$(id -g)" \
FEATURE_KEYS="packet_size,dst_port,protocol,window_size,flags,payload_len" \
python -m python.service.predictor --preflight

# 4) 回滚并验证 preflight
MODEL_PATH="$PWD/python/model/guardflow_phase3.pkl" \
MODEL_DIR="$PWD/python/model" \
MODEL_SHA256="<phase3_sha256>" \
MODEL_ALLOWLIST_FILES="$PWD/python/model/guardflow_phase3.pkl" \
MODEL_OWNER_UID="$(id -u)" \
MODEL_OWNER_GID="$(id -g)" \
FEATURE_KEYS="packet_size,dst_port,protocol,window_size,flags,payload_len" \
python -m python.service.predictor --preflight
```

### 验证消息注入示例（用于步骤 5）

```bash
python - <<'PY'
import json
from kafka import KafkaProducer

producer = KafkaProducer(
    bootstrap_servers='localhost:9092',
    value_serializer=lambda v: json.dumps(v).encode('utf-8'),
)

producer.send('guardflow.parsed.flows', {
    'src_ip': '10.0.0.41',
    'dst_ip': '10.0.0.42',
    'ts': '2026-03-27T17:10:00Z',
    'features': {
        'packet_size': 600.0,
        'dst_port': 8443.0,
        'protocol': 6.0,
        'window_size': 16384.0,
        'flags': 18.0,
        'payload_len': 540.0,
    }
}).get(timeout=10)

producer.flush()
producer.close()
print('rollback verification message injected')
PY
```

### 演练记录样例（2026-03-27）

- 权限错误拦截：
  - `RuntimeError: model file is group/world writable; run chmod 640`
- 哈希错误拦截：
  - `RuntimeError: failed to load model: model hash mismatch`
- 回滚后恢复验证：
  - `POST /api/detect/start` 返回 `running`
  - 注入合法消息后，`guardflow.infer.results` 收到对应推理结果
  - `/api/detect/summary` 从 `total=0` 增长到 `total=1`
  - `POST /api/detect/stop` 返回 `idle`
- 演练总耗时：约 3–5 分钟（含 topic 校验与 API 验证）

## 验收标准

- preflight 成功且输出契约一致
- start/stop API 正常
- summary 与 SSE 可观测到推理结果
- 异常消息进入 DLQ 且主循环不中断
- 回滚后系统可恢复运行
