# 细粒度攻击分类手工测试指南

本文档用于验证 `UID:5` 细粒度攻击类型分类链路。自动化测试只覆盖不需要 `sudo` 的单元测试、seed JSONL 回放、前端编译和 taxonomy 一致性检查。任何真实网卡抓包、PCAP 回放、`tcpreplay`、`hping3` 或其他需要 `sudo` 的步骤都只允许人工执行，不进入 CI 或自动化脚本。

## 前置条件

- 当前分支为 `feature/fine-grained-attack-classification`。
- 已执行 `./scripts/check_taxonomy_sync.sh`，确认 `taxonomy.json`、Go 生成文件和前端生成 JSON 同步。
- Python 环境使用项目虚拟环境：`./.venv/bin/python`。
- 前端依赖已安装，可执行 `cd web && npm run type-check`。
- 若执行真实 Kafka/PCAP 联调，需本机 Kafka 正常运行，并由测试人员手动确认可使用 `sudo` 抓包。

## 自动化验证清单

以下命令不涉及真实网卡抓包，可作为流水线或本地自动化验证：

```bash
./scripts/check_taxonomy_sync.sh
go test ./...
./.venv/bin/python -m pytest python/tests
cd web && npm run type-check
cd web && npm run build
```

验收标准：

- taxonomy 派生文件保持同步。
- Go 端 `NormalizeAttackType` / `NormalizeInferResult` 测试通过。
- Python 端子模型 fallback、出站白名单、四字段 preflight、mapping fail-fast 测试通过。
- 前端 TypeScript 与生产构建通过。

## Seed 回放验证

该流程不需要 `sudo`，用于人工或自动化环境验证 Go API/SSE/summary 对旧泛指标签和 canonical key 的兼容。

1. 准备 seed 文件。可复用既有样本：

```bash
testdata/manual/phase4_seed_results.jsonl
```

该样本包含旧标签 `Attack`、`Unknown` 和 `normal`，可验证 Go ingress 归一化：

- `Attack` -> `attack_uncertain`
- `Unknown` -> `unknown_anomaly`
- `normal` 保持正常流量

2. 启动 Go API/SSE 层，不启用 Kafka、Python、collector：

```bash
DISABLE_RUNTIME_SERVICES=1 \
SUMMARY_SEED_PATH="$PWD/testdata/manual/phase4_seed_results.jsonl" \
ALERT_LOG_PATH="$PWD/result/fine-grained-seed-alerts.jsonl" \
RESULT_LOG_PATH="$PWD/result/fine-grained-seed-results.jsonl" \
go run cmd/server/main.go
```

3. 查询 summary：

```bash
curl -s http://localhost:8080/api/detect/summary
```

验收标准：

- `summary.total` 为 4。
- `summary.anomaly` 为 3。
- `summary.byType.attack_uncertain.count` 至少为 2。
- `summary.byType.unknown_anomaly.count` 至少为 1。
- `summary.byType` 中不应再出现旧桶名 `Attack` 或 `Unknown`。

4. 检查 alert JSONL：

```bash
cat result/fine-grained-seed-alerts.jsonl
```

验收标准：

- alert 记录中的 `attack_type` 已归一化为 `attack_uncertain` 或 `unknown_anomaly`。
- alert 日志中不应出现 `"attack_type":"Attack"` 或 `"attack_type":"Unknown"`。

5. 打开前端：

```bash
cd web && npm run dev
```

访问 Vite 输出的本地地址。验收标准：

- 异常类型分布按 family 聚合展示。
- 最近记录使用 taxonomy label 和 family，而不是直接暴露 raw key。
- `attack_uncertain` 显示为 Generic Attack 相关标签。
- `unknown_anomaly` 显示为 Unknown Threat 相关标签。

## Python Preflight 验证

使用当前默认模型包时执行：

```bash
MODEL_PATH="$PWD/python/model/guardflow_xgboost_phase3_a6.pkl" \
MODEL_DIR="$PWD/python/model" \
MODEL_SHA256="$(jq -r '.model_sha256' config.json)" \
MODEL_ALLOWLIST_FILES="$PWD/python/model/guardflow_xgboost_phase3_a6.pkl" \
FEATURE_KEYS="$(./.venv/bin/python -c 'import sys; sys.path.insert(0, "python"); import train_model; print(",".join(train_model.FEATURE_KEYS))')" \
./.venv/bin/python -m python.service.predictor --preflight
```

验收标准：

- 输出 JSON 包含 `attack_classifier_enabled`。
- 输出 JSON 包含 `attack_classifier_feature_keys`、`attack_classifier_label_mapping`、`attack_classifier_thresholds`。
- 若模型包中 mapping 指向不存在的 taxonomy key，preflight 必须失败。

## 真实 Kafka/PCAP 人工联调

本节涉及 `sudo`、真实网卡或 PCAP 回放，必须由测试人员手工执行，不能写入自动化测试流程。

1. 启动完整服务：

```bash
CAPTURE_DEVICE=en0 ./start.sh
```

如测试机网卡不是 `en0`，替换为实际网卡名。启动过程中 `start.sh` 会执行 predictor preflight，并用 `sudo -E` 启动 Go 抓包服务。

2. 回放良性流量 PCAP：

```bash
sudo tcpreplay --intf1=en0 testdata/pcap/benign_http_sample.pcap
```

验收标准：

- 前端总流量增加。
- 良性记录不进入异常类型卡片。
- `alerts.jsonl` 不应新增良性 alert。

3. 回放恶意/高风险 PCAP：

```bash
sudo tcpreplay --intf1=en0 testdata/pcap/malicious_syn_flood_sample.pcap
```

验收标准：

- 前端 anomaly 数量增加。
- 已知攻击高置信结果应展示为 taxonomy canonical key 对应 label/family；如果阶段 1 mock 子模型未能提供高置信细分类，则安全回退到 `attack_uncertain`。
- Engine2 异常应展示为 `unknown_anomaly`。
- `alerts.jsonl` 中落盘的 `attack_type` 必须是 taxonomy canonical key 或 `normal`，不能出现 `Attack`、`Unknown`、`known_attack`、`suspect_attack` 作为最终 `attack_type`。

4. 停止服务：

```text
在 ./start.sh 所在终端按 Ctrl+C
```

验收标准：

- 脚本输出关闭流程。
- Go、Python、前端进程退出。
- 停止检测后 `RESULT_LOG_PATH` 指向的结果日志可正常生成。

## 验收记录模板

```text
测试日期:
测试人员:
分支/提交:
Kafka 地址:
CAPTURE_DEVICE:
PCAP 文件:
Seed 文件:

自动化验证:
- check_taxonomy_sync:
- go test ./...:
- python pytest:
- web type-check/build:

Seed 回放:
- total/anomaly:
- attack_uncertain bucket:
- unknown_anomaly bucket:
- alert log canonical key 检查:
- 前端 family 聚合检查:

PCAP 人工联调:
- predictor preflight:
- 良性 PCAP 结果:
- 恶意 PCAP 结果:
- alerts.jsonl 检查:
- result log 检查:

结论:
遗留问题:
```
