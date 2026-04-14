# Repository Guidelines

## Project Structure & Module Organization
`cmd/server` contains the Go entrypoint. Core backend packages live under `internal/` and are grouped by concern: `api`, `capture`, `kafka`, `state`, `stream`, `summary`, and shared types in `model`. The Vue frontend is in `web/` with UI components under `web/src/components`, composables under `web/src/composables`, and API helpers in `web/src/api`. Python training and inference code lives in `python/`; tests are in `python/tests`, and trained artifacts are stored in `python/model`. Runtime defaults are defined in [`config.json`](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/config.json).

## Build, Test, and Development Commands
Use the smallest command that matches the area you changed.

- `go test ./...` runs all Go unit tests.
- `go run cmd/server/main.go` starts only the Go API server.
- `cd web && npm run dev` starts the Vite frontend.
- `cd web && npm run build` performs Vue type-checking and a production build.
- `cd web && npm run type-check` validates TypeScript without building.
- `./.venv/bin/python -m pytest python/tests` runs Python tests.
- `./.venv/bin/python -m python.service.predictor --preflight` validates model path, hash, and Kafka-related config before startup.
- `./start.sh` launches the integrated Go, Python, and frontend stack.

## Python Execution Rules
- Use `python3` as the project-wide Python command name. Do not assume a `python` executable exists in the environment.
- For project-local Python execution, prefer the repository virtual environment: `./.venv/bin/python ...`.
- For Python tests, training, evaluation, and helper scripts, run them inside `./.venv` unless the user explicitly asks for a different interpreter.

## Coding Style & Naming Conventions
Follow the language defaults already used in the repo: Go should stay `gofmt`-formatted with package-focused file names such as `manager.go` and `manager_test.go`. Vue and TypeScript use 2-space indentation, `PascalCase` for components (`ControlPanel.vue`), and `camelCase` for composables and helpers (`useDetectStream.ts`). Python uses 4-space indentation, snake_case modules, and `test_*.py` filenames. Keep comments short and only where behavior is not obvious.

## Testing Guidelines
Add or update tests with each behavior change. Go tests sit beside the package they cover and use `TestXxx` names. Python tests live in `python/tests` and should focus on model-loading safety, training behavior, and inference edge cases. Prefer targeted runs while iterating, then finish with `go test ./...` and `./.venv/bin/python -m pytest python/tests`.

## Commit & Pull Request Guidelines
Recent history follows Conventional Commit prefixes: `feat:`, `fix:`, `test:`, and `chore:`. Keep the subject imperative and specific, for example `fix: harden model pickle trust boundary`. Pull requests should describe the change, list validation commands run, link the related task or issue, and include screenshots for frontend updates.

## Security & Configuration Tips
Do not commit secrets or environment-specific overrides. Prefer environment variables over editing shared defaults directly. When changing model files or startup behavior, verify `MODEL_PATH`, `MODEL_SHA256`, allowlist settings, and Kafka topics before merging.

## 特别注意

本项目需要使用网卡进行抓包，因此必须通过 sudo 命令来获取相应权限。关于任何涉及 sudo 的自动化验证（如单元测试、集成测试等），请全部改为手动测试，并在相应的测试文档或 PR 描述中生成清晰的手动测试指南，供评审者按步骤验证。不要在自动化测试流程中直接调用需要 sudo 的命令。
