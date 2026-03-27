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
| `MODEL_PATH` | Python 模型文件路径 | `./python/model/guardflow_phase3.pkl`（`start.sh` 默认） | env > 默认 |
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

### 模型训练与数据获取

#### CSE-CIC-IDS2018 数据获取

当前训练流程基于以下两个代表性子集：

- `Wednesday-21-02-2018`
- `Thursday-22-02-2018`

训练脚本支持两种数据获取方式：

1. 自动下载：
   - 使用 `--download auto`
   - 若本地不存在目标 CSV，则自动下载到 `--ids2018-dir`
2. 使用本地文件：
   - 先完成一次自动下载，或手动放置 CSV 文件
   - 后续训练可使用 `--download none`

默认下载目录示例：

```bash
python/data/cic-ids2018/
```

下载后应包含：

```bash
python/data/cic-ids2018/Wednesday-21-02-2018_TrafficForML_CICFlowMeter.csv
python/data/cic-ids2018/Thursday-22-02-2018_TrafficForML_CICFlowMeter.csv
```

#### 训练命令

进入 Python 目录并激活虚拟环境：

```bash
cd python
source venv/bin/activate
```

使用单日数据采样训练：

```bash
python train_model.py \
  --dataset ids2018 \
  --ids2018-dir ./data/cic-ids2018 \
  --ids2018-days Wednesday-21-02-2018 \
  --download auto \
  --sample-rate 0.01 \
  --output ../python/model/guardflow_test.pkl \
  --metadata-output ../python/model/guardflow_test_metadata.json \
  --config ../config.json
```

使用两日数据合并训练正式模型：

```bash
python train_model.py \
  --dataset ids2018 \
  --ids2018-dir ./data/cic-ids2018 \
  --ids2018-days Wednesday-21-02-2018 Thursday-22-02-2018 \
  --download auto \
  --sample-rate 0.01 \
  --output ../python/model/guardflow.pkl \
  --metadata-output ../python/model/guardflow_metadata.json \
  --config ../config.json
```

如本地文件已存在，可改用：

```bash
--download none
```

#### 当前特征对齐说明

训练侧 schema 特征（含弱特征）为：

```bash
packet_size,src_port,dst_port,protocol,ttl,window_size,flags,payload_len
```

phase-3 实际启用特征（active_feature_keys）为：

```bash
packet_size,dst_port,protocol,window_size,flags,payload_len
```

说明：
- `dst_port`、`protocol`、`window_size` 等直接来自 IDS2018 字段
- `flags` 由多个 TCP flag 列组合编码
- `src_port` 在 IDS2018 中无稳定可用字段，训练映射为常量且在 phase-3 中不作为 active 特征
- `ttl` 在 phase-3 中作为弱特征被过滤，不参与最终模型训练

#### 模型评估结果（v0.3 / Phase-3）

两日数据（Wednesday + Thursday）在 `sample-rate=0.01`、`eval-mode=cross_day`、`benign-only=true` 条件下训练 phase-3 模型的结果：

- 模型路径：`python/model/guardflow_phase3.pkl`
- 模型 SHA256：`ad6a031e1cc8dca59e1f25be0c936aa3aa94e3d513117d268ca8aa108e7f5247`
- `roc_auc`: `0.32702496664760816`
- `average_precision`: `0.000504903592320213`

Cross-day 矩阵：

- `Thursday-22-02-2018 -> Wednesday-21-02-2018`
  - `roc_auc`: `0.003559597888338712`
  - `average_precision`: `0.4675402009743413`
- `Wednesday-21-02-2018 -> Thursday-22-02-2018`
  - `roc_auc`: `0.4877167905469792`
  - `average_precision`: `0.0006266750204734406`

监督学习 baseline（仅用于离线对比，不替换线上模型）：

- `roc_auc`: `0.99978971057757`
- `average_precision`: `0.9998880876362201`

训练完成后，脚本会：

- 输出模型文件到 `python/model/`
- 写入 `python/model/guardflow_phase3_metadata.json`（可通过 `--metadata-output` 自定义）
- 自动更新 `config.json` 中的 `model_sha256`


### Phase-4 在线验证与回滚手册

Phase-4 的在线推理验证、坏模型拦截、回滚演练请参考：

- `docs/PHASE4_ONLINE_VALIDATION.md`

推荐先执行：

```bash
python -m python.service.predictor --preflight
```

确认模型路径、SHA256、active features 与 Kafka topics 后再启动：

```bash
./start.sh
```

### 前端开发

The Vite dev server defaults to port 5173 but will automatically switch to another port (e.g. 5174) if 5173 is in use. Check the console output for the actual URL.
