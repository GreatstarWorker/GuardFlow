# v0.4.0 (Draft)

## ✨ Highlights
- Completed Phase-4 online inference validation and rollback drill workflow.
- Added predictor preflight checks before service startup to block unsafe model deployments.
- Added reusable runbook for bad-model interception, rollback, and recovery verification.

## ✅ Deployment & Runtime Hardening
- `start.sh`
  - Runs `python -m python.service.predictor --preflight` before launching services.
  - Auto-wires deployment defaults for:
    - `MODEL_PATH`
    - `MODEL_DIR`
    - `MODEL_SHA256` (resolved from `CONFIG_PATH` / `config.json`)
    - `MODEL_ALLOWLIST_FILES`
    - `MODEL_OWNER_UID` / `MODEL_OWNER_GID`
    - `FEATURE_KEYS`
- `python/service/predictor.py`
  - Added `--preflight` mode for deployment contract verification.
  - Refactored model loading into reusable validation path.
  - Added explicit runtime dependency checks for Kafka client availability.

## 📘 Runbook & Docs
- Added `docs/PHASE4_ONLINE_VALIDATION.md` with:
  - Online inference validation steps
  - DLQ verification flow
  - Rollback drill SOP
  - Reusable command templates
  - SHA retrieval helper and verification message injection example
- Updated README with Phase-4 runbook entry and preflight-first startup guidance.

## 🧪 Verification
- Python tests:
  - `python -m pytest python/tests/ -q -v`
  - **42 passed**
- Rollback drill validated:
  - bad permission model blocked
  - bad SHA model blocked
  - rollback to phase-3 model recovered inference chain

---

# v0.3.0

## ✨ Highlights
- Completed Phase-3 IDS2018 optimization workflow for model training and evaluation.
- Added cross-day evaluation matrix and feature drift reporting for Wednesday/Thursday split.
- Introduced supervised baseline (offline reference only) and retained IsolationForest as online model.

## ✅ Model & Training Updates
- Phase-3 model artifact: `python/model/guardflow_phase3.pkl`
- Model SHA256: `ad6a031e1cc8dca59e1f25be0c936aa3aa94e3d513117d268ca8aa108e7f5247`
- Active runtime-aligned feature keys:
  - `packet_size,dst_port,protocol,window_size,flags,payload_len`
- Added deterministic cross-day split behavior and robust stratify fallback for small samples.
- Fixed supervised baseline split leakage and scaler consistency in evaluation path.

## 📊 Evaluation (Phase-3)
- Main metrics:
  - `roc_auc`: `0.32702496664760816`
  - `average_precision`: `0.000504903592320213`
- Cross-day matrix:
  - `Thursday-22-02-2018 -> Wednesday-21-02-2018`
    - `roc_auc`: `0.003559597888338712`
    - `average_precision`: `0.4675402009743413`
  - `Wednesday-21-02-2018 -> Thursday-22-02-2018`
    - `roc_auc`: `0.4877167905469792`
    - `average_precision`: `0.0006266750204734406`
- Supervised baseline (offline upper-bound reference):
  - `roc_auc`: `0.99978971057757`
  - `average_precision`: `0.9998880876362201`

## 🧪 Testing
- Python test suite:
  - `python -m pytest python/tests/ -q -v`
  - **40 passed**

## 🔧 Notes
- `config.json` has been updated to the v0.3 model hash.
- Metadata output available at `python/model/guardflow_phase3_metadata.json`.

---

# v0.1.0

## ✨ Highlights
- Introduced dependency-injected packet capture abstractions (`PacketCapture` / `PacketHandle`) for testability.
- Added comprehensive unit tests across core modules (stream, summary, capture).
- Improved concurrency safety by avoiding shared mutable feature maps.

## ✅ New Features
- **Capture Layer Abstraction**
  - `Collector` now accepts injected capture implementations with a default pcap-backed adapter.
- **SSE Hub Testing**
  - Full coverage for SSE heartbeat, broadcast, and error paths.

## 🧪 Testing & Coverage
- `internal/capture` coverage reached **91.9%**
- `go test -race ./...` passes
- Added tests for:
  - SSE streaming behavior
  - JSONL result writing
  - Capture pipeline edge cases
  - Controller concurrency

## 🔧 Refactors
- `Collector` now uses interface-based injection instead of direct `pcap.OpenLive`.
- Shared feature map between Raw/Flow records is now deep-copied to avoid data races.

## 🚀 Recommended Verification
```
go test ./... -cover
go test -race ./...
```

---

## 📌 Commits
```
976710b test: add capture interfaces and Run mocks
4c3f23e fix: harden model pickle trust boundary
```

---

## 📦 Build / Download
**Build from source**
```
go build ./cmd/server
```

**Run locally**
```
./server
```

(暂无预编译二进制，如需请在 CI 或本地构建后上传到 Release Assets)
