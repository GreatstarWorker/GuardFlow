#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export ROOT_DIR
LOG_TIMESTAMP="$(date +"%Y%m%d-%H%M%S")"

detect_python_runtime() {
  local candidates=()
  local candidate=""
  local report=""

  if [[ -x "${ROOT_DIR}/.venv/bin/python" ]]; then
    candidates+=("${ROOT_DIR}/.venv/bin/python")
  fi
  if command -v python3 >/dev/null 2>&1; then
    candidates+=("python3")
  fi

  if [[ ${#candidates[@]} -eq 0 ]]; then
    echo "未找到可用的 Python 解释器；请先安装 python3 或创建 .venv。" >&2
    return 1
  fi

  for candidate in "${candidates[@]}"; do
    if "${candidate}" -c 'import kafka, xgboost, pandas' >/dev/null 2>&1; then
      printf '%s\n' "${candidate}"
      return 0
    fi

    report="$("${candidate}" -c 'import importlib.util
mods = []
for name in ("kafka", "xgboost", "pandas"):
    if importlib.util.find_spec(name) is None:
        mods.append(name)
print(",".join(mods))' 2>/dev/null || true)"
    if [[ -z "${report}" ]]; then
      report="unknown"
    fi
    echo "Python 依赖检查失败: ${candidate} 缺少模块 [${report}]。" >&2
  done

  echo "请在同一个 Python 运行时中安装 kafka-python 与 xgboost 后重试。" >&2
  return 1
}

PYTHON_RUNTIME="$(detect_python_runtime)"
readonly PYTHON_RUNTIME

sudo -v
keep_sudo_alive() {
  while true; do
    sudo -n true
    sleep 60
  done
}
keep_sudo_alive &
SUDO_KEEP_ALIVE_PID=$!
SHUTDOWN_CALLED=0
graceful_shutdown() {
  if [[ "${SHUTDOWN_CALLED}" == "1" ]]; then
    return
  fi
  SHUTDOWN_CALLED=1
  echo "正在关闭所有服务..."
  [[ -n "${FRONTEND_PID:-}" ]] && kill "${FRONTEND_PID}" >/dev/null 2>&1
  [[ -n "${PYTHON_PID:-}" ]]   && kill "${PYTHON_PID}"   >/dev/null 2>&1
  [[ -n "${GO_PID:-}" ]]       && kill "${GO_PID}"        >/dev/null 2>&1
  kill "${SUDO_KEEP_ALIVE_PID}" >/dev/null 2>&1
  local wait_pids=()
  [[ -n "${FRONTEND_PID:-}" ]] && wait_pids+=("${FRONTEND_PID}")
  [[ -n "${PYTHON_PID:-}" ]] && wait_pids+=("${PYTHON_PID}")
  [[ -n "${GO_PID:-}" ]] && wait_pids+=("${GO_PID}")
  if [[ ${#wait_pids[@]} -gt 0 ]]; then
    wait "${wait_pids[@]}" 2>/dev/null || true
  fi
  echo "所有服务已成功关闭。"
}
trap graceful_shutdown EXIT INT TERM

export CONFIG_PATH="${CONFIG_PATH:-${ROOT_DIR}/config.json}"
export KAFKA_ADDR="${KAFKA_ADDR:-localhost:9092}"
export CAPTURE_DEVICE="${CAPTURE_DEVICE:-en0}"
export RESULT_LOG_PATH="${RESULT_LOG_PATH:-${ROOT_DIR}/result/result-${LOG_TIMESTAMP}.log}"
export SSE_HEARTBEAT_INTERVAL="${SSE_HEARTBEAT_INTERVAL:-10s}"

export MODEL_PATH="${MODEL_PATH:-${ROOT_DIR}/python/model/guardflow.pkl}"
export MODEL_DIR="${MODEL_DIR:-${ROOT_DIR}/python/model}"
export MODEL_SHA256="${MODEL_SHA256:-$("${PYTHON_RUNTIME}" -c 'import json, os; from pathlib import Path; config_path = Path(os.environ.get("CONFIG_PATH", "")).expanduser(); config_path = (Path(os.environ.get("ROOT_DIR", "")).resolve() / config_path).resolve() if str(config_path) and not config_path.is_absolute() else config_path; print(json.loads(config_path.read_text()).get("model_sha256", "") if config_path.exists() else "")')}"
export MODEL_ALLOWLIST_FILES="${MODEL_ALLOWLIST_FILES:-${MODEL_PATH}}"
export MODEL_OWNER_UID="${MODEL_OWNER_UID:-$(id -u)}"
export MODEL_OWNER_GID="${MODEL_OWNER_GID:-$(id -g)}"
export FEATURE_KEYS="${FEATURE_KEYS:-$("${PYTHON_RUNTIME}" -c 'import os, sys; from pathlib import Path; root = Path(os.environ["ROOT_DIR"]); sys.path.insert(0, str(root / "python")); import train_model; print(",".join(train_model.FEATURE_KEYS))')}"

PREDICTOR_PREFLIGHT_CMD=("${PYTHON_RUNTIME}" -m python.service.predictor --preflight)
PYTHON_CMD=("${PYTHON_RUNTIME}" -m python.service.predictor)
GO_CMD=(sudo -E go run cmd/server/main.go)

if ! "${PREDICTOR_PREFLIGHT_CMD[@]}"; then
  echo "Predictor preflight failed; aborting startup."
  exit 1
fi

"${PYTHON_CMD[@]}" &
PYTHON_PID=$!

"${GO_CMD[@]}" &
GO_PID=$!

WEB_CMD=(npm --prefix "${ROOT_DIR}/web" run dev)
"${WEB_CMD[@]}" &
FRONTEND_PID=$!

echo "Python service started   (PID: ${PYTHON_PID})"
echo "Go service started       (PID: ${GO_PID})"
echo "Frontend service started (PID: ${FRONTEND_PID})"

echo "To stop: kill ${PYTHON_PID} ${GO_PID} ${FRONTEND_PID}"
wait
