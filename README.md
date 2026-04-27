# GuardFlow

![已通过真实抓包验证](https://img.shields.io/badge/%E5%B7%B2%E9%80%9A%E8%BF%87-%E7%9C%9F%E5%AE%9E%E6%8A%93%E5%8C%85%E9%AA%8C%E8%AF%81-brightgreen)

## 系统架构

GuardFlow 是一个基于半监督学习的工控网络入侵检测系统，采用三层级联推理架构：

```
网络流量 → Go 抓包 & 流聚合 → Kafka → Python 推理服务
                                            │
                                    ┌───────┴───────┐
                                    │  Engine1       │
                                    │  XGBoost       │
                                    │  二分类         │
                                    │  (Benign/Attack)│
                                    └───┬───────┬───┘
                              Benign ←     │     → Attack
                                    ┌──────┴──────┐
                                    │ Engine2      │
                                    │ IsolationForest│
                                    │ 异常检测       │
                                    └──┬───────┬───┘
                              Normal ←   │   → Anomaly + 已知攻击
                                         │
                                    ┌────┴──────────┐
                                    │ AttackClassifier│
                                    │ ExtraTrees      │
                                    │ 攻击类型分类     │
                                    └────────────────┘
```

| 层级 | 模型 | 算法 | 职责 |
| --- | --- | --- | --- |
| Engine1 | 二分类器 | XGBoost | 快速区分 Benign / Attack，高阈值直接告警，低阈值路由到 Engine2 |
| Engine2 | 异常检测 | IsolationForest | 检测 Unknown Attack（Bot、Infilteration 等未见过的攻击类型） |
| AttackClassifier | 多分类 | ExtraTrees | 对已知攻击进行细粒度分类（5 类：DDoS-HOIC、DDoS-LOIC-HTTP、DoS-Hulk、FTP-BruteForce、SSH-Bruteforce） |

当前生产模型: `python/model/guardflow.pkl`（三层 bundle 合并为单一文件，含 Engine1 + Engine2 + AttackClassifier）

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
5. Stop detection: `POST /api/detect/stop`, then press `Ctrl+C` in the `./start.sh` terminal to let the script shut down Python, Go, and frontend together.

## 项目结构

```
.
├── cmd/server/           # Go 服务入口
├── internal/             # Go 内部模块
│   ├── api/              # HTTP API & SSE
│   ├── capture/          # 网络抓包
│   ├── kafka/            # Kafka 消费者/生产者
│   ├── model/            # 推理结果模型
│   ├── state/            # 检测状态管理
│   ├── stream/           # 流聚合
│   └── summary/          # 统计摘要
├── python/               # Python 推理 & 训练
│   ├── service/          # 在线推理服务 (predictor)
│   ├── model/            # 模型文件
│   ├── tests/            # 测试
│   ├── train_model.py    # Engine1 + Engine2 训练
│   ├── train_attack_classifier_model.py  # AttackClassifier 训练
│   ├── eval_framework.py # 评估框架
│   ├── assemble_real_attack_bundle.py    # 三层模型打包
│   └── prepare_*.py      # 数据准备脚本
├── web/                  # Vue 3 前端
├── config.json           # 项目配置
├── start.sh              # 一键启动脚本
└── taxonomy.json         # 攻击分类体系
```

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
| `ALERT_LOG_PATH` | 告警结果日志路径 | `result/alerts.jsonl` | env > config.json > 默认 |
| `CONFIG_PATH` | Go 配置文件路径（用于 kafka/心跳/日志默认值） | `config.json` | env > 默认 |
| `MODEL_PATH` | Python 模型文件路径 | `./python/model/guardflow.pkl`（`start.sh` 默认） | env > 默认 |
| `MODEL_SHA256` | Python 模型 SHA256 | 空（MOCK=1 时可空） | env > 默认 |
| `MODEL_ALLOWLIST_DIRS` | Python 模型允许目录（绝对路径逗号分隔） | 空 | env > 默认 |
| `MODEL_ALLOWLIST_FILES` | Python 模型允许文件（绝对路径逗号分隔） | 空 | env > 默认 |
| `MODEL_OWNER_UID` | Python 模型文件 owner UID（默认当前用户） | 当前用户 | env > 默认 |
| `MODEL_OWNER_GID` | Python 模型文件 owner GID（可选） | 空 | env > 默认 |
| `FEATURE_KEYS` | Python 特征列表（逗号分隔） | `train_model.FEATURE_KEYS`（`start.sh` 默认） | env > 默认 |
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
export MODEL_SHA256=64ca453ffcf2668890940b51d423a0aa84efd26b1700150665c122efe1baa025
export FEATURE_KEYS=flow_duration,fwd_pkts,bwd_pkts,flow_pkts,...,protocol,dst_port,init_fwd_win_bytes,init_bwd_win_bytes
```

### 启动脚本说明

`start.sh` 会预先刷新 sudo 缓存，并保持 sudo 会话存活；启动前会自动选择同时具备 `kafka-python` 与 `xgboost` 的 Python 解释器，执行 predictor `--preflight` 检查，然后将环境变量透传给 Python/Go（Go 使用 `sudo -E`）。

`start.sh` 同时启动三个服务：
- **Python predictor**: 从 Kafka 消费流数据，运行三层推理，写回结果
- **Go server**: HTTP API / SSE 服务 + 网络抓包 + 流聚合
- **Frontend dev server**: Vue 3 + Vite 开发服务器（默认端口 5173，API 代理到 8080）

默认 `start.sh` 会自动从 `config.json` 读取 `model_sha256`，从 `train_model.FEATURE_KEYS` 注入完整特征列表。

## 模型训练与数据获取

### 环境准备

```bash
cd python
source venv/bin/activate
```

### 数据准备

训练数据基于 CSE-CIC-IDS2018 数据集。原始 CSV 文件需手动放置到 `python/data/cic-ids2018/raw/` 目录（该目录被 `.gitignore` 排除，不纳入版本控制）。

使用 `prepare_csecicids2018.py` 按时间顺序划分训练/测试集并创建符号链接：

```bash
python prepare_csecicids2018.py \
  --raw-root ./data/cic-ids2018/raw \
  --output-root ./data \
  --test-days 2
```

执行后在 `python/data/` 下生成：

```bash
python/data/
├── train/                         # 训练集 CSV 符号链接
│   └── manifest.json
├── test/                          # 测试集 CSV 符号链接
│   └── manifest.json
└── cic-ids2018_manifest.json      # 整体划分清单
```

默认将最后 2 天的数据作为 OOT（Out-of-Time）测试集，剩余为训练集。

### 训练命令

#### Engine1 + Engine2 训练

```bash
python train_model.py \
  --train-data ./data/train/*.csv \
  --validation-data ./data/test/*.csv \
  --test-data ./data/test/*.csv \
  --baseline-data ./data/train/*.csv \
  --algorithm xgboost \
  --target-fpr 0.05 \
  --output ../python/model/guardflow.pkl \
  --config ../config.json
```

训练完成后脚本会自动更新 `config.json` 中的 `model_sha256`。

#### AttackClassifier 训练

```bash
python train_attack_classifier_model.py \
  --train-data ./data/train/*.csv \
  --validation-data ./data/test/*.csv \
  --test-data ./data/test/*.csv \
  --ood-validation-data ./data/test/*.csv \
  --ood-test-data ./data/test/*.csv \
  --algorithm extra_trees \
  --max-train-rows-per-class 120000 \
  --output ../python/model/attack_classifier.pkl
```

#### 三层模型打包

将 Engine1+Engine2 bundle 与 AttackClassifier 合并为单一生产模型：

```bash
python assemble_real_attack_bundle.py \
  --engine1-bundle ../python/model/guardflow.pkl \
  --attack-classifier-model ../python/model/attack_classifier.pkl \
  --output ../python/model/guardflow.pkl

# 更新 config.json 中的 model_sha256
python -c "
import json, hashlib
from pathlib import Path
sha = hashlib.sha256(Path('../python/model/guardflow.pkl').read_bytes()).hexdigest()
config = json.loads(Path('../config.json').read_text())
config['model_sha256'] = sha
Path('../config.json').write_text(json.dumps(config, indent=2, ensure_ascii=False))
print(f'model_sha256: {sha}')
"
```

## 当前基线模型

| 项目 | 值 |
| --- | --- |
| 模型文件 | `python/model/guardflow.pkl` |
| SHA256 | `64ca453ffcf2668890940b51d423a0aa84efd26b1700150665c122efe1baa025` |
| Engine1 算法 | XGBoost (XGBClassifier) |
| Engine1 阈值 (high/low) | 0.0535 |
| Engine2 算法 | IsolationForest |
| Engine2 异常阈值 | 0.4725 |
| AttackClassifier 算法 | ExtraTreesClassifier |
| AttackClassifier 置信度阈值 | 0.9997 |
| 支持攻击类型 | DDoS-HOIC, DDoS-LOIC-HTTP, DoS-Hulk, FTP-BruteForce, SSH-Bruteforce |
| 已知未知攻击 | Bot, Infilteration（由 Engine2 检测） |
| 训练样本数 | 1,235,942 |
| 系统误报率 (FPR) | 1.23% |
| 已知攻击漏报率 (FNR) | <0.001% |
| ROC-AUC | 0.839 |
| Average Precision | 0.842 |

### 特征列表

当前模型使用的 62 维流级特征：

```
flow_duration, fwd_pkts, bwd_pkts, flow_pkts, fwd_bytes, bwd_bytes, flow_bytes,
packet_len_min, packet_len_max, packet_len_mean, packet_len_std, pkt_size_avg,
fwd_pkt_len_mean, fwd_pkt_len_max, fwd_pkt_len_min, fwd_pkt_len_std,
bwd_pkt_len_mean, bwd_pkt_len_max, bwd_pkt_len_min, bwd_pkt_len_std,
flow_iat_min, flow_iat_max, flow_iat_mean, flow_iat_std,
fwd_iat_mean, fwd_iat_max, fwd_iat_min, fwd_iat_std,
bwd_iat_mean, bwd_iat_max, bwd_iat_min, bwd_iat_std,
active_mean, active_max, active_min, active_std,
idle_mean, idle_max, idle_min, idle_std,
syn_flag_count, fin_flag_count, rst_flag_count, psh_flag_count,
ack_flag_count, urg_flag_count, ece_flag_count, cwr_flag_count,
down_up_ratio, bytes_per_sec, pkts_per_sec,
fwd_pkts_per_sec, bwd_pkts_per_sec,
subflow_fwd_pkts, subflow_fwd_bytes, subflow_bwd_pkts, subflow_bwd_bytes,
protocol, dst_port, init_fwd_win_bytes, init_bwd_win_bytes
```

这组特征与 Go 端流聚合输出保持一致。`predictor` 启动时会校验模型所需的特征集与 `FEATURE_KEYS` 环境变量匹配。

## 前端

前端为 Vue 3 + Vite + TypeScript 单页应用，已开发完成。主要模块：

| 模块 | 说明 |
| --- | --- |
| `ControlPanel.vue` | 检测控制面板（Start / Pause / Stop），按钮状态根据后端状态联动 |
| `StatsOverview.vue` | 统计概览，展示检测摘要数据 |
| `RecentRecordList.vue` | 最近检测记录列表，实时展示推理结果 |
| `AttackTypeCard.vue` | 攻击类型卡片，按攻击分类展示统计 |
| `useDetectStream.ts` | SSE 组合式函数，封装 EventSource 连接、心跳检测、断线重连 |
| `api/client.ts` | API 客户端，封装控制类/查询类 HTTP 请求 |

### 开发与构建

```bash
cd web
npm install        # 安装依赖
npm run dev        # 启动开发服务器（默认端口 5173，API 代理到 8080）
npm run build      # 生产构建，输出到 dist/
npm run type-check # TypeScript 类型检查
```

`npm run dev` 启动后，Vite 会将 `/api` 请求代理到 `http://localhost:8080`，因此需要先启动 Go 后端。
