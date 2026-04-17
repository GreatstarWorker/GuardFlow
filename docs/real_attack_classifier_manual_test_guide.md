# GuardFlow 真实细粒度攻击分类器人工测试指南

> 日期：2026-04-17
> 适用范围：`UID:6 / Phase 5.1`

## 1. 目标

本指南用于人工验证 `UID:6` 的真实细粒度攻击分类链路，覆盖：

- 默认运行时 bundle `python/model/guardflow.pkl` 的启动前预检查
- 支持家族细分类是否能输出具体 `attack_type`
- OOD 攻击是否能高概率回退到 `attack_uncertain`
- `Engine2` routed 分支是否仍能输出 `unknown_anomaly`
- 真实 Kafka / 抓包 / 前端联调时的人工核验步骤

注意：

- 任何涉及真实网卡抓包、`sudo`、`tcpreplay`、`go run cmd/server/main.go` 抓包模式的步骤都只允许人工执行
- 不要把本指南中的 `sudo` 命令接入自动化测试、CI 或单元测试

## 2. 当前目标产物

当前默认运行时模型为：

- `MODEL_PATH=$PWD/python/model/guardflow.pkl`
- `MODEL_SHA256=64ca453ffcf2668890940b51d423a0aa84efd26b1700150665c122efe1baa025`

当前第三模型支持集为：

- `ddos_hoic`
- `ddos_loic_http`
- `dos_hulk`
- `ftp_bruteforce`
- `ssh_bruteforce`

当前默认拒判阈值为：

- `attack_classifier_thresholds.default = 0.9996706247329712`

## 3. 人工测试前置条件

### 3.1 通用前置条件

1. 当前分支已包含 Phase 4 的所有变更
2. Python 环境使用项目虚拟环境：`./.venv/bin/python`
3. 前端依赖已安装，可执行 `cd web && npm run type-check`
4. `python/model/guardflow.pkl`、`config.json`、`taxonomy.json` 为当前分支最新版本

### 3.2 `sudo` 前置条件

以下步骤只有在需要真实抓包或 `tcpreplay` 回放时才需要：

1. Kafka 已启动，默认地址 `localhost:9092`
2. 测试人员已手动确认当前机器允许使用 `sudo`
3. 已确认真实抓包网卡名，例如 `en0`
4. 已明确这部分操作只做人工验证，不进入自动化流程

## 4. 建议先完成的无 `sudo` 预检查

先确认当前默认 bundle 能通过 preflight：

```bash
MODEL_PATH=$PWD/python/model/guardflow.pkl \
MODEL_DIR=$PWD/python/model \
MODEL_SHA256=64ca453ffcf2668890940b51d423a0aa84efd26b1700150665c122efe1baa025 \
MODEL_ALLOWLIST_FILES=$PWD/python/model/guardflow.pkl \
MODEL_OWNER_UID=$(id -u) \
MODEL_OWNER_GID=$(id -g) \
FEATURE_KEYS=$(ROOT_DIR=$PWD ./.venv/bin/python -c 'import os, sys; from pathlib import Path; root = Path(os.environ["ROOT_DIR"]); sys.path.insert(0, str(root / "python")); import train_model; print(",".join(train_model.FEATURE_KEYS))') \
./.venv/bin/python -m python.service.predictor --preflight
```

预期检查点：

- `engine2_enabled = true`
- `attack_classifier_enabled = true`
- `attack_classifier_label_mapping` 包含 5 个支持家族 key
- `attack_classifier_thresholds.default = 0.9996706247329712`

## 5. 无 `sudo` 离线人工验证

本节不依赖真实抓包，直接复用 Phase 3 的 manifest 数据，适合先验证模型语义。

### 5.1 支持家族细分类验证

执行以下脚本，按支持家族逐类抽样，直接调用真实 `Predictor.predict()`：

```bash
MODEL_PATH=$PWD/python/model/guardflow.pkl \
MODEL_DIR=$PWD/python/model \
MODEL_SHA256=64ca453ffcf2668890940b51d423a0aa84efd26b1700150665c122efe1baa025 \
MODEL_ALLOWLIST_FILES=$PWD/python/model/guardflow.pkl \
MODEL_OWNER_UID=$(id -u) \
MODEL_OWNER_GID=$(id -g) \
FEATURE_KEYS=$(ROOT_DIR=$PWD ./.venv/bin/python -c 'import os, sys; from pathlib import Path; root = Path(os.environ["ROOT_DIR"]); sys.path.insert(0, str(root / "python")); import train_model; print(",".join(train_model.FEATURE_KEYS))') \
./.venv/bin/python - <<'PY'
import os
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

repo = Path.cwd()
sys.path.insert(0, str(repo / "python"))
sys.path.insert(0, str(repo / "python" / "service"))

from predictor import Predictor  # noqa: E402
from train_model import _build_feature_frame  # noqa: E402

csv_path = repo / "data/tmp_real_attack_classifier/supported_manifest/supported_test.csv"
frame = pd.read_csv(csv_path, low_memory=False)
predictor = Predictor(os.environ["MODEL_PATH"], os.environ["MODEL_DIR"], os.environ["MODEL_SHA256"])

targets = ["ddos_hoic", "ddos_loic_http", "dos_hulk", "ftp_bruteforce", "ssh_bruteforce"]
for target in targets:
    subset = frame.loc[frame["attack_type"] == target].head(50).copy()
    feature_rows = _build_feature_frame(subset, predictor.active_feature_keys)
    outputs = Counter()
    for idx, (_, row) in enumerate(subset.iterrows()):
        features = {key: float(feature_rows.iloc[idx][key]) for key in predictor.active_feature_keys}
        record = {
            "id": f"{target}-{idx}",
            "src_ip": "10.0.0.1",
            "dst_ip": "10.0.0.2",
            "src_port": 40000 + idx,
            "dst_port": int(float(row["Dst Port"])),
            "protocol": "TCP",
            "ts": "2026-04-17T00:00:00Z",
            "features": features,
        }
        result = predictor.predict(record)
        outputs[result.attack_type] += 1
    print(target, dict(outputs))
PY
```

验收标准：

- 输出中每个目标家族都应出现与目标相同的 `attack_type`
- 对应记录的主路径应为 `final_decision=known_attack`
- 不应大面积回退成其他支持家族

### 5.2 OOD 回退 `attack_uncertain` 验证

执行以下脚本，针对 `engine1_known_attack_candidate = true` 的 OOD 攻击样本检查回退结果：

```bash
MODEL_PATH=$PWD/python/model/guardflow.pkl \
MODEL_DIR=$PWD/python/model \
MODEL_SHA256=64ca453ffcf2668890940b51d423a0aa84efd26b1700150665c122efe1baa025 \
MODEL_ALLOWLIST_FILES=$PWD/python/model/guardflow.pkl \
MODEL_OWNER_UID=$(id -u) \
MODEL_OWNER_GID=$(id -g) \
FEATURE_KEYS=$(ROOT_DIR=$PWD ./.venv/bin/python -c 'import os, sys; from pathlib import Path; root = Path(os.environ["ROOT_DIR"]); sys.path.insert(0, str(root / "python")); import train_model; print(",".join(train_model.FEATURE_KEYS))') \
./.venv/bin/python - <<'PY'
import os
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

repo = Path.cwd()
sys.path.insert(0, str(repo / "python"))
sys.path.insert(0, str(repo / "python" / "service"))

from predictor import Predictor  # noqa: E402
from train_model import _build_feature_frame  # noqa: E402

csv_path = repo / "data/tmp_real_attack_classifier/ood_manifest/ood_validation.csv"
frame = pd.read_csv(csv_path, low_memory=False)
frame = frame.loc[frame["engine1_known_attack_candidate"] == True].head(200).copy()
predictor = Predictor(os.environ["MODEL_PATH"], os.environ["MODEL_DIR"], os.environ["MODEL_SHA256"])
feature_rows = _build_feature_frame(frame, predictor.active_feature_keys)

outputs = Counter()
for idx, (_, row) in enumerate(frame.iterrows()):
    features = {key: float(feature_rows.iloc[idx][key]) for key in predictor.active_feature_keys}
    record = {
        "id": f"ood-{idx}",
        "src_ip": "10.0.1.1",
        "dst_ip": "10.0.1.2",
        "src_port": 50000 + idx,
        "dst_port": int(float(row["Dst Port"])),
        "protocol": "TCP",
        "ts": "2026-04-17T00:00:00Z",
        "features": features,
    }
    result = predictor.predict(record)
    outputs[(result.final_decision, result.attack_type)] += 1
print(dict(outputs))
PY
```

验收标准：

- 主输出应集中在 `("known_attack", "attack_uncertain")`
- 不应大面积被误贴为 5 个支持家族中的具体类型

### 5.3 `unknown_anomaly` 验证

执行以下脚本，在 routed OOD 样本中搜索 `unknown_suspect / unknown_anomaly`：

```bash
MODEL_PATH=$PWD/python/model/guardflow.pkl \
MODEL_DIR=$PWD/python/model \
MODEL_SHA256=64ca453ffcf2668890940b51d423a0aa84efd26b1700150665c122efe1baa025 \
MODEL_ALLOWLIST_FILES=$PWD/python/model/guardflow.pkl \
MODEL_OWNER_UID=$(id -u) \
MODEL_OWNER_GID=$(id -g) \
FEATURE_KEYS=$(ROOT_DIR=$PWD ./.venv/bin/python -c 'import os, sys; from pathlib import Path; root = Path(os.environ["ROOT_DIR"]); sys.path.insert(0, str(root / "python")); import train_model; print(",".join(train_model.FEATURE_KEYS))') \
./.venv/bin/python - <<'PY'
import os
import sys
from pathlib import Path

import pandas as pd

repo = Path.cwd()
sys.path.insert(0, str(repo / "python"))
sys.path.insert(0, str(repo / "python" / "service"))

from predictor import Predictor  # noqa: E402
from train_model import _build_feature_frame  # noqa: E402

csv_path = repo / "data/tmp_real_attack_classifier/ood_manifest/ood_validation.csv"
frame = pd.read_csv(csv_path, low_memory=False)
frame = frame.loc[frame["engine1_known_attack_candidate"] == False].head(20000).copy()
predictor = Predictor(os.environ["MODEL_PATH"], os.environ["MODEL_DIR"], os.environ["MODEL_SHA256"])
feature_rows = _build_feature_frame(frame, predictor.active_feature_keys)

for idx, (_, row) in enumerate(frame.iterrows()):
    features = {key: float(feature_rows.iloc[idx][key]) for key in predictor.active_feature_keys}
    record = {
        "id": f"routed-{idx}",
        "src_ip": "10.0.2.1",
        "dst_ip": "10.0.2.2",
        "src_port": 60000 + idx,
        "dst_port": int(float(row["Dst Port"])),
        "protocol": "TCP",
        "ts": "2026-04-17T00:00:00Z",
        "features": features,
    }
    result = predictor.predict(record)
    if result.final_decision == "unknown_suspect" and result.attack_type == "unknown_anomaly":
        print({
            "id": result.id,
            "engine1_score": result.engine1_score,
            "engine2_score": result.engine2_score,
            "final_decision": result.final_decision,
            "attack_type": result.attack_type,
            "reason_code": result.reason_code,
        })
        break
else:
    print("NO_UNKNOWN_ANOMALY_FOUND_IN_WINDOW")
PY
```

验收标准：

- 期望至少找到一条 `final_decision=unknown_suspect` 且 `attack_type=unknown_anomaly`
- 如果 2 万条窗口内未命中，可扩大扫描窗口到 `ood_test.csv` 或更大样本量后再试

## 6. 真实 Kafka / 抓包人工联调

本节涉及 `sudo`，必须由测试人员手工执行，不能接入自动化流程。

### 6.1 启动前说明

`start.sh` 当前默认已指向 `python/model/guardflow.pkl`。如需手工覆盖路径或哈希，可使用以下方式：

```bash
MODEL_PATH=$PWD/python/model/guardflow.pkl \
MODEL_SHA256=64ca453ffcf2668890940b51d423a0aa84efd26b1700150665c122efe1baa025 \
MODEL_ALLOWLIST_FILES=$PWD/python/model/guardflow.pkl \
MODEL_OWNER_UID=$(id -u) \
MODEL_OWNER_GID=$(id -g) \
CAPTURE_DEVICE=en0 \
./start.sh
```

如网卡不是 `en0`，替换为实际值。

### 6.2 在线观察窗口

建议至少准备 4 个终端：

1. `start.sh` 主日志
2. Kafka `guardflow.parsed.flows` 消费窗口
3. Kafka `guardflow.infer.results` 消费窗口
4. 前端页面和浏览器控制台

如果本机安装了 `kcat`：

```bash
kcat -b localhost:9092 -t guardflow.parsed.flows -C -J
```

```bash
kcat -b localhost:9092 -t guardflow.infer.results -C -J
```

### 6.3 良性与恶意 PCAP 回放

先回放良性流量：

```bash
sudo tcpreplay --intf1=en0 testdata/pcap/benign_http_sample.pcap
```

再回放恶意样本：

```bash
sudo tcpreplay --intf1=en0 testdata/pcap/malicious_syn_flood_sample.pcap
```

验收标准：

- 良性回放不会导致大面积 `alert` / `block`
- 恶意回放后 `summary.anomaly` 增长
- `alerts.jsonl` 新增告警记录
- 前端 `RecentRecordList` 和 `AttackTypeCard` 无空白或 `undefined`

### 6.4 在线链路核对点

检查 REST 摘要接口：

```bash
curl -s http://127.0.0.1:8080/api/detect/summary
```

检查 SSE 首帧：

```bash
curl -sN --max-time 3 http://127.0.0.1:8080/api/detect/stream | sed -n '1,4p'
```

检查日志：

```bash
tail -n 20 result/alerts.jsonl
```

```bash
ls -t result/result-*.log | head -n 1
```

在线验收标准：

- `summary.total` 持续增长
- `summary.anomaly` 同时覆盖 `alert` 和 `block`
- `alerts.jsonl` 中 `attack_type` 只能是 canonical key、`attack_uncertain`、`unknown_anomaly` 或 `normal`
- 不应出现最终 `attack_type=Attack`、`Unknown`、`known_attack`、`suspect_attack`

## 7. 非抓包兼容回放

如果评审环境暂时不适合 `sudo` 抓包，可额外使用 seed 回放验证前端和 Go 侧聚合：

```bash
DISABLE_RUNTIME_SERVICES=1 \
SUMMARY_SEED_PATH="$PWD/testdata/manual/phase4_seed_results.jsonl" \
ALERT_LOG_PATH="$PWD/result/uid6-seed-alerts.jsonl" \
RESULT_LOG_PATH="$PWD/result/uid6-seed-results.jsonl" \
go run cmd/server/main.go
```

验收标准：

- `summary.byType` 中不再出现旧桶名 `Attack` 或 `Unknown`
- 前端 family 聚合仍可正常展示

## 8. 验收记录模板

```text
测试日期:
测试人员:
分支/提交:
CAPTURE_DEVICE:
Kafka 地址:
MODEL_PATH:
MODEL_SHA256:

无 sudo 离线验证:
- preflight:
- 支持家族细分类:
- OOD 回退 attack_uncertain:
- unknown_anomaly 搜索:

真实联调:
- start.sh 启动:
- benign pcap:
- malicious pcap:
- REST/SSE:
- alerts.jsonl:
- 前端展示:

seed 回放（可选）:
- summary.byType:
- 前端 family 聚合:

结论:
遗留问题:
```
