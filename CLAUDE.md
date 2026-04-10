# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## AI Assistant Guidelines

### Language Constraints
- **All communication MUST be in Chinese (Simplified)** when:
   - Responding to user queries
   - Generating documentation
   - Writing code comments
   - Creating commit messages
   - Producing any explanatory text
- Technical terms, code, variable names, and error messages should remain in English as needed

### Documentation Storage
- **Before executing any task**, all generated documentation MUST be saved to `./docs/` directory
- File naming convention: `YYYYMMDD_HHMMSS_[descriptive_name].md`
- For task-specific outputs, create subdirectories: `./docs/[task_name]/`
- Exceptions: README.md, CHANGELOG.md, and other root-level docs remain in project root

### Task Execution Workflow
1. Plan the task and identify documentation requirements
2. Create necessary documentation files in `./docs/` **before** starting work
3. Execute the task
4. Update documentation with results

## Project Overview

GuardFlow is a real-time network traffic anomaly detection system combining Go-based packet capture with Python ML inference, coordinated through Kafka and exposed via REST/SSE APIs.

**Architecture:**
```
Go Collector → Kafka (raw.packets) → Kafka (parsed.flows) → Python Predictor → Kafka (infer.results) → Go API Server → SSE Stream
```

**Components:**
- **Go Collector** (`internal/capture/`): Captures packets via gopacket/pcap, publishes to Kafka
- **Python Predictor** (`python/service/predictor.py`): Consumes parsed flows, runs ML model, publishes inference results
- **Go API Server** (`cmd/server/main.go`, `internal/api/`): REST endpoints + SSE streaming, aggregates results
- **Kafka Topics**: `guardflow.raw.packets` → `guardflow.parsed.flows` → `guardflow.infer.results` (+ DLQ topic for errors)

## Commands

### Go Development
```bash
# Run server (requires sudo for packet capture)
sudo -E go run cmd/server/main.go

# Run all tests with race detection
go test -race ./...

# Run tests for specific package
go test -race ./internal/capture

# Run specific test
go test -race -run TestCollector ./internal/capture

# Build
go build ./...
```

### Python Development
```bash
# Run predictor service (from project root)
python3 -m python.service.predictor

# Run preflight validation (checks model, SHA256, Kafka topics)
python3 -m python.service.predictor --preflight

# Run Python tests
cd python && python -m pytest

# Train model (see README.md for full training options)
python train_model.py --dataset ids2018 --ids2018-dir ./data/cic-ids2018 --ids2018-days Wednesday-21-02-2018 --download auto --sample-rate 0.01 --output ../python/model/guardflow_test.pkl
```

### Full System
```bash
# Start both Go and Python services (handles sudo, env vars, backups)
./start.sh

# Services run on:
# - Go API: http://localhost:8080
# - Kafka: localhost:9092 (must be running before start.sh)
```

### Testing APIs
```bash
# Start detection
curl -X POST http://localhost:8080/api/detect/start

# Pause detection
curl -X POST http://localhost:8080/api/detect/pause

# Stop detection (writes result log)
curl -X POST http://localhost:8080/api/detect/stop

# Get summary
curl http://localhost:8080/api/detect/summary

# SSE stream
curl -N http://localhost:8080/api/detect/stream
```

## High-Level Architecture

### State Machine
The detection system uses a state machine (`internal/state/manager.go`) with three states:
- `StatusIdle`: Initial state, no detection running
- `StatusRunning`: Active packet capture and inference
- `StatusPaused`: Capture paused, can be resumed

State transitions are enforced in `internal/api/server.go`.

### Packet Flow

1. **Capture** (`internal/capture/collector.go`):
   - Opens live packet capture on network device (default: `en0`)
   - Parses packets into `FlowRecord` (src/dst IP, ports, protocol, flags, etc.)
   - Publishes to Kafka `parsed.flows` topic

2. **Inference** (`python/service/predictor.py`):
   - Consumes from `parsed.flows`
   - Validates active features: `packet_size,dst_port,protocol,window_size,flags,payload_len`
   - Runs ML model (Isolation Forest in v0.3)
   - Publishes `InferResult` to `infer.results` topic (or DLQ on error)

3. **Aggregation** (`internal/summary/tracker.go`):
   - Go consumer reads from `infer.results`
   - Maintains running counts: total flows, anomalies, by attack type
   - Broadcasts updates via SSE (`internal/stream/hub.go`)

4. **Persistence** (`internal/summary/result_writer.go`):
   - On stop, writes all results to JSONL log (default: `result/result.log`)
   - Backup logic in `start.sh` moves existing logs to `result/backup/`

### Model Security

Python predictor implements defense-in-depth model loading (`python/service/predictor.py:load_and_validate`):
1. **Path validation**: Model must be in allowlisted directory or file
2. **Ownership check**: Verifies model file owner UID/GID
3. **SHA256 verification**: Validates hash against expected value
4. **Feature alignment**: Confirms `active_feature_keys` match training

Run `--preflight` before starting services to verify all constraints.

### Configuration Hierarchy

Environment variables > `config.json` > defaults (defined in `cmd/server/main.go`)

Key config paths:
- `KAFKA_ADDR` / `kafka_addr`: Kafka broker address
- `KAFKA_PARSED_TOPIC` / `parsed_topic`: Input topic for predictor
- `KAFKA_RESULT_TOPIC` / `result_topic`: Output topic from predictor
- `MODEL_PATH`: Path to `.pkl` model file
- `MODEL_SHA256`: Expected model hash (from training metadata)
- `FEATURE_KEYS`: Comma-separated active feature list

## Important Files

- `start.sh`: Startup orchestration (sudo handling, env propagation, backup)
- `config.json`: Central configuration file
- `python/model/guardflow_phase3_metadata.json`: Model metadata including SHA256
- `docs/PHASE4_ONLINE_VALIDATION.md`: Runbook for online validation and rollback

## Phase-Specific Notes

**Phase 3 (current):**
- Model: Isolation Forest trained on CSE-CIC-IDS2018 (Wednesday + Thursday)
- Active features: 6 features (see `FEATURE_KEYS` above)
- Cross-day evaluation shows low ROC-AUC (0.327) — model is weak on unseen data

**Phase 4:**
- Online validation runbook: `docs/PHASE4_ONLINE_VALIDATION.md`
- Always run `--preflight` before starting services
- Check model SHA256 matches `config.json`

## Common Tasks

**Adding a new feature to the model:**
1. Update feature extraction in `internal/capture/collector.go`
2. Update `FEATURE_KEYS` env var or config
3. Retrain model with new feature in training script
4. Update `active_feature_keys` in predictor
5. Run preflight validation

**Debugging inference issues:**
1. Check DLQ topic: `guardflow.infer.results.dlq`
2. Verify feature alignment: `--preflight` output
3. Check Python logs for parse errors
4. Verify Kafka consumer lag

**Testing with mock model:**
```bash
MOCK=1 python3 -m python.service.predictor
```
Mock model skips SHA256 validation and uses deterministic scoring.