# 项目规则

## 1. 语言要求
- **必须全程使用中文进行对话**，包括解释、分析、建议等所有回复内容
- 代码注释、变量命名可以使用英文，但对话交流必须使用中文

## 2. 文档保存规范
- 所有生成的**通用文档**（如架构设计、技术方案、需求文档等）必须保存到项目目录下的 `docs/` 文件夹内
- 针对具体缺陷或功能开发的**提案与计划**（如 `proposal.md`、`plan.md`）必须保存到 `TASKS/` 目录下对应的任务文件夹中，并在根目录的 `TASKS.md` 中进行登记追踪
- 文件命名建议使用英文小写字母加下划线或连字符，例如：
    - `api_design.md`
    - `implementation_plan.md`
    - `weekly_report_2026-04-08.md`
- 如果 `docs/` 或 `TASKS/` 文件夹不存在，应主动创建

# GuardFlow Project

## Project Overview

GuardFlow is a real-time network traffic anomaly detection system. The project is structured as a monorepo consisting of three main components:

1. **Go Backend**: Responsible for capturing raw network packets, parsing them into flows, interacting with Kafka, and providing a REST API and Server-Sent Events (SSE) stream for the frontend.
    * **Key Technologies**: Go, `gopacket` (packet capture), `sarama` (Kafka client).
    * **Core Endpoints**: `/api/detect/stream`, `/api/detect/summary`, `/api/detect/status`, `/api/detect/start`, `/api/detect/pause`, `/api/detect/stop`.
2. **Python Machine Learning Service**: Responsible for training machine learning models on network flow data (e.g., CSE-CIC-IDS2018 dataset) and performing real-time inference on the parsed flows received via Kafka to detect anomalies. It implements a **Hybrid Dual-Engine Architecture** (Engine 1: Supervised XGBoost for known attacks, Engine 2: Unsupervised anomaly detection for unknown threats).
    * **Key Technologies**: Python 3.10+, `xgboost` (ML), `scikit-learn` (ML), `kafka-python` (Kafka client).
    * **Model**: Uses a pre-trained model bundle (e.g., `guardflow_xgboost_phase3_a6.pkl`) with SHA256 validation for security.
3. **Web Frontend**: A real-time dashboard that consumes the SSE stream from the Go backend to display detection results, attack types, and system statistics.
    * **Key Technologies**: Vue 3, TypeScript, Vite.

## Architecture

The system relies on Apache Kafka as a central message broker:
* **Go Backend** captures packets and produces to `guardflow.raw.packets` (or parses them directly).
* **Go/Python** components produce and consume parsed flow features via `guardflow.parsed.flows`.
* **Python Service** consumes parsed flows, performs cascade inference (Dual-Engine), and produces results to `guardflow.infer.results` (and errors to `guardflow.infer.results.dlq`).
* **Go Backend** consumes the inference results and broadcasts them to connected frontend clients via SSE.

## Building and Running

### Prerequisites
* **Kafka**: A running Kafka instance is required. Default address is `localhost:9092` (configurable via `KAFKA_ADDR` in `config.json` or environment variables).
* **Go**: Version 1.25.0+.
* **Python**: Version 3.10+.
* **Node.js**: For the frontend.

### Starting the Services
The project includes a unified startup script that handles starting the Go backend, Python service, and Web frontend together. Note that the Go packet capture requires elevated privileges.

```bash
# From the project root
./start.sh
```
The Vite development server will start alongside the backend services (defaulting to port 5173).

### Python Environment and Training
To manage the Python environment and run training scripts:
```bash
cd python
# Assuming venv is used, or poetry based on pyproject.toml
python3 -m venv venv
source venv/bin/activate
pip install .

# Example Training Command (Phase-3 model)
python train_model.py \
  --dataset ids2018 \
  --ids2018-dir ./data/cic-ids2018 \
  --ids2018-days Wednesday-21-02-2018 Thursday-22-02-2018 \
  --download auto \
  --sample-rate 0.01 \
  --output ../python/model/guardflow_xgboost_phase3_a6.pkl \
  --metadata-output ../python/model/guardflow_xgboost_phase3_a6_metadata.json \
  --config ../config.json
```

## Configuration

Configuration is managed via environment variables and a `config.json` file. Environment variables take highest precedence.

**Key Configuration Variables:**
* `KAFKA_ADDR`: Kafka broker address (default: `localhost:9092`).
* `CAPTURE_DEVICE`: Network interface for packet capture (default: `en0`).
* `MODEL_PATH`: Path to the Python model file.
* `MODEL_SHA256`: Expected SHA256 hash of the model for validation.
* `FEATURE_KEYS`: Comma-separated list of flow features required for model inference.
* `MOCK`: Set to `1` to run the Python service in mock mode.

## Development Conventions
* **Environment Variables First**: Configuration strongly prefers environment variables for overriding defaults and file configurations.
* **Security Checks**: The Python inference service performs strict model validation, including path whitelisting (`MODEL_ALLOWLIST_DIRS`, `MODEL_ALLOWLIST_FILES`), owner/group ID checks (`MODEL_OWNER_UID`), and SHA256 hash verification to prevent loading malicious models.
* **Frontend Typing**: Strict TypeScript usage is enforced in the Vue frontend (`npm run type-check`).
* **Taxonomy Synchronization**: The single source of truth for attack types, labels, and fallback mapping is `taxonomy.json` at the project root. Any changes to attack types must be made there and synchronized to Go and TypeScript by running `./scripts/sync_taxonomy.sh`.
