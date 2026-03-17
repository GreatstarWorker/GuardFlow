#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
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

PYTHON_CMD=(python -m python.service.predictor)
GO_CMD=(sudo -E go run cmd/server/main.go)

"${PYTHON_CMD[@]}" &
PYTHON_PID=$!

"${GO_CMD[@]}" &
GO_PID=$!

echo "Python service started (PID: ${PYTHON_PID})"
echo "Go service started (PID: ${GO_PID})"

echo "To stop: kill ${PYTHON_PID} ${GO_PID}"
wait
