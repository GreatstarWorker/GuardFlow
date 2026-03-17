# GuardFlow

![已通过真实抓包验证](https://img.shields.io/badge/%E5%B7%B2%E9%80%9A%E8%BF%87-%E7%9C%9F%E5%AE%9E%E6%8A%93%E5%8C%85%E9%AA%8C%E8%AF%81-brightgreen)

## API

- SSE stream: `GET /api/detect/stream`
  - Sends an initial payload on connect and a `: ping` heartbeat every 10 seconds (configurable via `SSE_HEARTBEAT_INTERVAL` / `config.json`).
- Summary: `GET /api/detect/summary`
- Start: `POST /api/detect/start`
- Pause: `POST /api/detect/pause`
- Stop: `POST /api/detect/stop`

## Quick Start

1. Ensure Kafka is running at `KAFKA_ADDR` (env > config.json > default).
2. (Optional) Set `CONFIG_PATH` to point to a custom config file (default: `config.json`).
3. Start services: `./start.sh`.
4. Start detection: `POST /api/detect/start`.
5. Stop detection: `POST /api/detect/stop`, then `kill <python_pid> <go_pid>`.

## Configuration

| 变量 | 说明 | 默认值 | 优先级 |
| --- | --- | --- | --- |
| `SSE_HEARTBEAT_INTERVAL` | SSE 心跳间隔（Go） | `10s` | env > config.json > 默认 |
| `KAFKA_ADDR` | Kafka broker 地址 | `localhost:9092` | env > config.json > 默认 |
| `KAFKA_RAW_TOPIC` | Kafka raw 主题（Go） | `guardflow.raw.packets` | env > config.json > 默认 |
| `KAFKA_PARSED_TOPIC` | Kafka parsed 主题（Go/Python） | `guardflow.parsed.flows` | env > config.json > 默认 |
| `KAFKA_RESULT_TOPIC` | Kafka result 主题（Go/Python） | `guardflow.infer.results` | env > config.json > 默认 |
| `KAFKA_GROUP_ID` | Go 消费者组 | `guardflow-go` | env > 默认 |
| `CAPTURE_DEVICE` | 抓包网卡 | `en0` | env > 默认 |
| `RESULT_LOG_PATH` | 结果日志路径 | `result/result.log` | env > config.json > 默认 |
| `CONFIG_PATH` | Go 配置文件路径（用于 kafka/心跳/日志默认值） | `config.json` | env > 默认 |
| `MODEL_PATH` | Python 模型文件路径 | `./python/model/guardflow.pkl` | env > 默认 |
| `MODEL_SHA256` | Python 模型 SHA256 | 空（MOCK=1 时可空） | env > 默认 |
| `MODEL_ALLOWLIST_DIRS` | Python 模型允许目录（绝对路径逗号分隔） | 空 | env > 默认 |
| `MODEL_ALLOWLIST_FILES` | Python 模型允许文件（绝对路径逗号分隔） | 空 | env > 默认 |
| `MODEL_OWNER_UID` | Python 模型文件 owner UID（默认当前用户） | 当前用户 | env > 默认 |
| `MODEL_OWNER_GID` | Python 模型文件 owner GID（可选） | 空 | env > 默认 |
| `FEATURE_KEYS` | Python 特征列表（逗号分隔） | 空 | env > 默认 |
| `MOCK` | Python mock 模式 | `0` | env > 默认 |

示例：

```bash
export KAFKA_ADDR=localhost:9092
export CAPTURE_DEVICE=en0
export SSE_HEARTBEAT_INTERVAL=10s
export RESULT_LOG_PATH=/absolute/path/to/result/result.log
export CONFIG_PATH=/absolute/path/to/config.json
export MODEL_ALLOWLIST_DIRS=/absolute/path/to/python/model
export MODEL_ALLOWLIST_FILES=/absolute/path/to/python/model/guardflow.pkl
export MODEL_OWNER_UID=$(id -u)
export MODEL_OWNER_GID=$(id -g)
export MODEL_PATH=/absolute/path/to/python/model/guardflow.pkl
export MODEL_SHA256=<sha256>
export FEATURE_KEYS=feature1,feature2,feature3
```

### 启动脚本说明

`start.sh` 会预先刷新 sudo 缓存，并保持 sudo 会话存活；启动前会将环境变量透传给 Python/Go（Go 使用 `sudo -E`）。如发现 `result.log` 已存在，会先备份到 `result/backup/` 后再启动。

### Python 模型信任边界

启动时会对模型文件做信任边界校验：路径必须位于 allowlist（目录或文件），且为普通文件、不可被组/其他用户写入，owner 必须匹配（默认当前用户，可配置 UID/GID）。通过校验后再进行 SHA256 校验并加载。设置 `MOCK=1` 时跳过模型校验，仅保留 `FEATURE_KEYS` 检查。

## Frontend

The Vite dev server defaults to port 5173 but will automatically switch to another port (e.g. 5174) if 5173 is in use. Check the console output for the actual URL.
