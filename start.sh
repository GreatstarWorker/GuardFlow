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
trap 'kill "${SUDO_KEEP_ALIVE_PID}" >/dev/null 2>&1' EXIT INT TERM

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
export MODEL_SHA256="${MODEL_SHA256:-$(python - <<'PY'
import json
import os
from pathlib import Path

config_path = Path(os.environ.get("CONFIG_PATH", "")).expanduser()
if not config_path.is_absolute():
    root_dir = Path(os.environ.get("ROOT_DIR", "")).resolve()
    config_path = (root_dir / config_path).resolve() if str(config_path) else root_dir / "config.json"

if not config_path.exists():
    print("")
else:
    data = json.loads(config_path.read_text())
    print(data.get("model_sha256", ""))
PY
)}"
export MODEL_ALLOWLIST_FILES="${MODEL_ALLOWLIST_FILES:-${MODEL_PATH}}"
export MODEL_OWNER_UID="${MODEL_OWNER_UID:-$(id -u)}"
export MODEL_OWNER_GID="${MODEL_OWNER_GID:-$(id -g)}"
export FEATURE_KEYS="${FEATURE_KEYS:-packet_size,dst_port,protocol,window_size,flags,payload_len}"

PREDICTOR_PREFLIGHT_CMD=(python -m python.service.predictor --preflight)
PYTHON_CMD=(python -m python.service.predictor)
GO_CMD=(sudo -E go run cmd/server/main.go)

if ! "${PREDICTOR_PREFLIGHT_CMD[@]}"; then
  echo "Predictor preflight failed; aborting startup."
  exit 1
fi

"${PYTHON_CMD[@]}" &
PYTHON_PID=$!

"${GO_CMD[@]}" &
GO_PID=$!

echo "Python service started (PID: ${PYTHON_PID})"
echo "Go service started (PID: ${GO_PID})"

echo "To stop: kill ${PYTHON_PID} ${GO_PID}"
wait
