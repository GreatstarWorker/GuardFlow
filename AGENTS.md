# Repository Guidelines

## Project Functionality Overview
GuardFlow is a real-time network anomaly detection system built around a Go capture/control plane, a Python online inference worker, and a Vue dashboard. The Go service captures packets from a local network interface, aggregates them into flow-level features, publishes parsed flows to Kafka, consumes inference results, maintains in-memory runtime state and summary statistics, writes result and alert logs, and exposes HTTP APIs plus an SSE stream for the frontend. It also supports seeded summary playback via `SUMMARY_SEED_PATH` and a no-runtime mode via `DISABLE_RUNTIME_SERVICES`.

The Python service is the online predictor. It loads a guarded local model bundle, enforces model path/hash/allowlist/ownership checks during preflight, validates that attack-type outputs match `taxonomy.json`, consumes parsed flow records from Kafka, applies the configured feature list, and emits dual-engine style decisions containing fields such as `attack_type`, `engine1_label`, `engine1_score`, `engine2_score`, `final_decision`, `reason_code`, and final actions such as `alert`, `block`, or `pass`. It also exposes a DLQ topic for invalid records. The repository additionally contains Python training, dataset preparation, bundle assembly, evaluation, specialist-baseline, and diagnostic scripts for the staged IDS2018/CSE-CIC-IDS2018 offline workflow.

The Vue frontend is an operations dashboard rather than a generic demo page. It connects to `/api/detect/stream` over SSE, reflects the current running state, summarizes total/anomalous traffic, shows anomaly buckets and recent suspicious records, tracks connection status, and provides start/pause/stop controls for the capture pipeline. Attack-type presentation in both Go and Vue is driven by the shared taxonomy source and generated artifacts.

## Project Structure & Module Organization
`cmd/server` contains the Go entrypoint. Core backend packages live under `internal/` and are grouped by concern: `api` for HTTP endpoints, `capture` for packet collection/control, `kafka` for producers and consumers, `state` for runtime status transitions, `stream` for SSE delivery, `summary` for rolling aggregation and log writers, and shared wire/taxonomy types in `model`. The Vue frontend is in `web/` with UI components under `web/src/components`, composables under `web/src/composables`, shared types in `web/src/types`, API helpers in `web/src/api`, and generated taxonomy data under `web/src/generated`. Python runtime and offline scripts live in `python/`; `python/service` contains the online predictor, `python/tests` contains automated tests, and `python/model` stores bundled model artifacts and metadata. Shared attack taxonomy source lives in `taxonomy.json`; `scripts/sync_taxonomy.sh` regenerates Go and frontend outputs from it, and `scripts/check_taxonomy_sync.sh` verifies they are up to date. Supporting design notes, validation guides, and phased rollout documents live in `docs/`; task records live in `TASKS/`; manual fixtures and sample PCAPs live in `testdata/`. Runtime defaults are defined in [`config.json`](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/config.json).

## Build, Test, and Development Commands
Use the smallest command that matches the area you changed.

- `go test ./...` runs all Go unit tests.
- `go run cmd/server/main.go` starts only the Go API server.
- `DISABLE_RUNTIME_SERVICES=1 go run cmd/server/main.go` starts the Go API/SSE layer without Kafka, consumer, or collector side effects.
- `cd web && npm run dev` starts the Vite frontend.
- `cd web && npm run build` performs Vue type-checking and a production build.
- `cd web && npm run type-check` validates TypeScript without building.
- `bash scripts/check_taxonomy_sync.sh` verifies `taxonomy.json`, `internal/model/taxonomy_generated.go`, and `web/src/generated/taxonomy.json` are in sync.
- `bash scripts/sync_taxonomy.sh` regenerates taxonomy outputs after editing `taxonomy.json`.
- `./.venv/bin/python -m pytest python/tests` runs Python tests.
- `./.venv/bin/python -m python.service.predictor --preflight` validates model path, hash, and Kafka-related config before startup.
- `./.venv/bin/python python/train_model.py --help` shows the main offline training entrypoint and supported staged dataset options.
- `./.venv/bin/python python/assemble_real_attack_bundle.py --help` shows how to assemble the current engine bundle with the attack-classifier artifact.
- `./start.sh` launches the integrated Go, Python, and frontend stack.

## Python Execution Rules
- Use `python3` as the project-wide Python command name. Do not assume a `python` executable exists in the environment.
- For project-local Python execution, prefer the repository virtual environment: `./.venv/bin/python ...`.
- For Python tests, training, evaluation, and helper scripts, run them inside `./.venv` unless the user explicitly asks for a different interpreter.
- `start.sh` auto-detects a usable interpreter (`.venv/bin/python` first, then `python3`) but requires that same runtime to have both `kafka-python` and `xgboost`.

## Coding Style & Naming Conventions
Follow the language defaults already used in the repo: Go should stay `gofmt`-formatted with package-focused file names such as `manager.go` and `manager_test.go`. Vue and TypeScript use 2-space indentation, `PascalCase` for components (`ControlPanel.vue`), and `camelCase` for composables and helpers (`useDetectStream.ts`). Python uses 4-space indentation, snake_case modules, and `test_*.py` filenames. Keep comments short and only where behavior is not obvious.

## Testing Guidelines
Add or update tests with each behavior change. Go tests sit beside the package they cover and use `TestXxx` names. Python tests live in `python/tests` and currently cover model-loading safety, taxonomy/model-contract validation, staged data preparation, offline evaluation, and inference edge cases. Prefer targeted runs while iterating, then finish with `go test ./...`, `cd web && npm run type-check` when frontend code changes, `./.venv/bin/python -m pytest python/tests`, and `bash scripts/check_taxonomy_sync.sh` when taxonomy-related files change.

## Commit & Pull Request Guidelines
Recent history follows Conventional Commit prefixes: `feat:`, `fix:`, `test:`, and `chore:`. Keep the subject imperative and specific, for example `fix: harden model pickle trust boundary`. Pull requests should describe the change, list validation commands run, link the related task or issue, and include screenshots for frontend updates.

## Security & Configuration Tips
Do not commit secrets or environment-specific overrides. Prefer environment variables over editing shared defaults directly. When changing model files or startup behavior, verify `MODEL_PATH`, `MODEL_SHA256`, allowlist settings, ownership constraints, `FEATURE_KEYS`, `TAXONOMY_PATH`, Kafka topics, and any `SUMMARY_SEED_PATH` / runtime-disable flags before merging. If you edit `taxonomy.json`, regenerate the derived Go and frontend artifacts in the same change rather than patching generated files by hand.

## 特别注意

本项目需要使用网卡进行抓包，因此必须通过 sudo 命令来获取相应权限。关于任何涉及 sudo 的自动化验证（如单元测试、集成测试等），请全部改为手动测试，并在相应的测试文档或 PR 描述中生成清晰的手动测试指南，供评审者按步骤验证。不要在自动化测试流程中直接调用需要 sudo 的命令。
