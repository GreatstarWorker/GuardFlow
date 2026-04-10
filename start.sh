#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export ROOT_DIR
RESULT_PATH="${RESULT_LOG_PATH:-${ROOT_DIR}/result/result.log}"
BACKUP_DIR="${ROOT_DIR}/result/backup"

sudo -v
keep_sudo_alive() {
  while true; do
    sudo -n true
    sleep 60
  done
}
keep_sudo_alive &
SUDO_KEEP_ALIVE_PID=$!
graceful_shutdown() {
  echo "正在关闭所有服务..."
  [[ -n "${FRONTEND_PID:-}" ]] && kill "${FRONTEND_PID}" >/dev/null 2>&1
  [[ -n "${PYTHON_PID:-}" ]]   && kill "${PYTHON_PID}"   >/dev/null 2>&1
  [[ -n "${GO_PID:-}" ]]       && kill "${GO_PID}"        >/dev/null 2>&1
  kill "${SUDO_KEEP_ALIVE_PID}" >/dev/null 2>&1
}
trap graceful_shutdown EXIT INT TERM

if [[ -f "${RESULT_PATH}" ]]; then
  mkdir -p "${BACKUP_DIR}"
  timestamp="$(date +"%Y%m%d-%H%M%S")"
  backup_path="${BACKUP_DIR}/result-${timestamp}.log"
  cp "${RESULT_PATH}" "${backup_path}"
  rm -f "${RESULT_PATH}"
  echo "Backed up result.log to ${backup_path}"
fi

export CONFIG_PATH="${CONFIG_PATH:-${ROOT_DIR}/config.json}"
export KAFKA_ADDR="${KAFKA_ADDR:-localhost:9092}"
export CAPTURE_DEVICE="${CAPTURE_DEVICE:-en0}"
export RESULT_LOG_PATH="${RESULT_LOG_PATH:-${ROOT_DIR}/result/result.log}"
export SSE_HEARTBEAT_INTERVAL="${SSE_HEARTBEAT_INTERVAL:-10s}"

export MODEL_PATH="${MODEL_PATH:-${ROOT_DIR}/python/model/guardflow_phase3.pkl}"
export MODEL_DIR="${MODEL_DIR:-${ROOT_DIR}/python/model}"
export MODEL_SHA256="${MODEL_SHA256:-$(python3 -c 'import json, os; from pathlib import Path; config_path = Path(os.environ.get("CONFIG_PATH", "")).expanduser(); config_path = (Path(os.environ.get("ROOT_DIR", "")).resolve() / config_path).resolve() if str(config_path) and not config_path.is_absolute() else config_path; print(json.loads(config_path.read_text()).get("model_sha256", "") if config_path.exists() else "")')}"
export MODEL_ALLOWLIST_FILES="${MODEL_ALLOWLIST_FILES:-${MODEL_PATH}}"
export MODEL_OWNER_UID="${MODEL_OWNER_UID:-$(id -u)}"
export MODEL_OWNER_GID="${MODEL_OWNER_GID:-$(id -g)}"
export FEATURE_KEYS="${FEATURE_KEYS:-packet_size,dst_port,protocol,window_size,flags,payload_len}"

PREDICTOR_PREFLIGHT_CMD=(python3 -m python.service.predictor --preflight)
PYTHON_CMD=(python3 -m python.service.predictor)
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
