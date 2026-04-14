# GuardFlow 强特征架构人工测试指南

> 日期：2026-04-14
> 适用范围：`UID:3 / Task 4.1`

## 1. 目标

本指南用于人工验证强特征自动化攻击检测架构的在线链路，重点覆盖：

- 强特征模型 `guardflow_xgboost_strong_feature.pkl` 的启动与预检查
- 真实 Kafka 消息链路与真实网卡抓包 / `tcpreplay` 回放
- `known_attack` / `suspect_attack` / `unknown_suspect` / `benign` 四类判定语义
- `reason_code`、`action`、`final_decision` 在 Kafka / REST / SSE / 前端中的一致性
- `alerts.jsonl` 与 `result.log` 的人工核验

注意：

- 涉及真实网卡抓包、`sudo`、`tcpreplay`、压力回放的步骤全部按人工测试执行
- 不要把本指南中的抓包或发包命令接入自动化测试流程

## 2. 当前目标模型

本任务对应的强特征 bundle 为：

- `MODEL_PATH=python/model/guardflow_xgboost_strong_feature.pkl`
- `MODEL_SHA256=81573fbf87b0fb45cac4521d6ca7394501e829d7cc3fdf96cf0c5a21d1e09277`

当前 metadata 中的核心指标为：

- `system_fpr = 0.002944411606471749`
- `known_attack_fnr = 0.0000029010565648009006`
- `engine1_high_threshold = 0.004452662035061901`
- `engine1_low_threshold = 0.004452662035061901`
- `engine2_anomaly_threshold = 0.7888817812938297`

说明：

- `start.sh` 默认仍指向旧的 `guardflow_xgboost_phase3_a6.pkl`
- 执行本手册时，必须显式覆盖 `MODEL_PATH` 与 `MODEL_SHA256`

## 3. 环境前置检查

先确认同一个 Python 解释器同时具备 `kafka-python` 与 `xgboost`：

```bash
./.venv/bin/python -c 'import kafka, xgboost; print("venv ok")'
```

如果实际使用系统 `python3`：

```bash
python3 -c 'import kafka, xgboost; print("python3 ok")'
```

再确认以下前置条件：

1. Kafka 已启动，默认地址 `localhost:9092`
2. `CAPTURE_DEVICE` 已替换为真实可监听网卡，例如 `en0`
3. `result/` 目录可写
4. 当前用户对 `python/model/guardflow_xgboost_strong_feature.pkl` 具备读取权限

推荐先执行 predictor 预检查：

```bash
MODEL_PATH=$PWD/python/model/guardflow_xgboost_strong_feature.pkl \
MODEL_SHA256=81573fbf87b0fb45cac4521d6ca7394501e829d7cc3fdf96cf0c5a21d1e09277 \
MODEL_ALLOWLIST_FILES=$PWD/python/model/guardflow_xgboost_strong_feature.pkl \
MODEL_OWNER_UID=$(id -u) \
MODEL_OWNER_GID=$(id -g) \
FEATURE_KEYS=$(ROOT_DIR=$PWD ./.venv/bin/python -c 'import os, sys; from pathlib import Path; root = Path(os.environ["ROOT_DIR"]); sys.path.insert(0, str(root / "python")); import train_model; print(",".join(train_model.FEATURE_KEYS))') \
./.venv/bin/python -m python.service.predictor --preflight
```

预期检查点：

- 模型路径存在且哈希匹配
- Python 运行时可导入模型依赖
- Kafka 地址与 topic 配置正确
- 输出中不存在 allowlist、owner 或 hash 校验失败

## 4. 启动方式

推荐使用一体化启动，但必须覆盖强特征模型环境变量：

```bash
MODEL_PATH=$PWD/python/model/guardflow_xgboost_strong_feature.pkl \
MODEL_SHA256=81573fbf87b0fb45cac4521d6ca7394501e829d7cc3fdf96cf0c5a21d1e09277 \
MODEL_ALLOWLIST_FILES=$PWD/python/model/guardflow_xgboost_strong_feature.pkl \
MODEL_OWNER_UID=$(id -u) \
MODEL_OWNER_GID=$(id -g) \
CAPTURE_DEVICE=en0 \
./start.sh
```

如果需要分开观察日志，可分别启动：

```bash
MODEL_PATH=$PWD/python/model/guardflow_xgboost_strong_feature.pkl \
MODEL_SHA256=81573fbf87b0fb45cac4521d6ca7394501e829d7cc3fdf96cf0c5a21d1e09277 \
MODEL_ALLOWLIST_FILES=$PWD/python/model/guardflow_xgboost_strong_feature.pkl \
MODEL_OWNER_UID=$(id -u) \
MODEL_OWNER_GID=$(id -g) \
FEATURE_KEYS=$(ROOT_DIR=$PWD ./.venv/bin/python -c 'import os, sys; from pathlib import Path; root = Path(os.environ["ROOT_DIR"]); sys.path.insert(0, str(root / "python")); import train_model; print(",".join(train_model.FEATURE_KEYS))') \
./.venv/bin/python -m python.service.predictor
```

```bash
sudo -E CAPTURE_DEVICE=en0 go run cmd/server/main.go
```

```bash
cd web
npm run dev
```

## 5. 在线观察窗口

建议至少准备 4 个终端：

1. Go 服务日志
2. Python predictor 日志
3. Kafka `guardflow.parsed.flows` 观察窗口
4. Kafka `guardflow.infer.results` 观察窗口

如果安装了 `kcat`，可直接使用：

```bash
kcat -b localhost:9092 -t guardflow.parsed.flows -C -J
```

```bash
kcat -b localhost:9092 -t guardflow.infer.results -C -J
```

若没有 `kcat`，改用 Kafka 自带 consumer。

## 6. 流量回放建议

### 6.1 正常流量

先回放 benign 样本，验证不会出现大面积误报：

```bash
sudo tcpreplay --intf1=en0 testdata/pcap/benign_http_sample.pcap
```

### 6.2 强特征恶意流量

回放具备明显强特征的样本，例如 SYN Flood 或高频 DoS：

```bash
sudo tcpreplay --intf1=en0 testdata/pcap/malicious_syn_flood_sample.pcap
```

如果测试环境没有 PCAP，也可以人工使用压测工具发包，但同样只做人工执行，不纳入自动化：

```bash
sudo hping3 -S --flood -p 80 <target-ip>
```

说明：

- `hping3` / `tcpreplay` 二选一即可
- 使用 `hping3` 时请在隔离测试环境执行，不要对生产或未知网络发包

## 7. 验收步骤

### 7.1 流级特征输出

检查 `guardflow.parsed.flows` 中至少包含：

- `id`
- `src_ip` / `dst_ip`
- `src_port` / `dst_port`
- `protocol`
- `features`

并确认 `features` 中可见强特征相关统计值，例如：

- `bytes_per_sec`
- `pkts_per_sec`
- `syn_flag_count`
- `packet_len_mean`
- `flow_duration`

### 7.2 推理结果协议

检查 `guardflow.infer.results` 中每条消息至少包含：

- `id`
- `attack_type`
- `engine1_label`
- `engine1_score`
- `engine2_score`
- `final_decision`
- `action`
- `reason_code`
- `is_attack`
- `score`

四类判定语义应满足：

- `known_attack -> action=block`
- `suspect_attack -> action=alert`
- `unknown_suspect -> action=alert`
- `benign -> action=pass`

本任务当前固定的 `reason_code` 仅有以下 5 个：

- `E1_HIGH_CONFIDENCE`
- `E1_LOW_CONFIDENCE_SUSPECT`
- `E1_BELOW_LOW_THRESHOLD`
- `E2_ANOMALY_DETECTED`
- `E2_BELOW_ANOMALY_THRESHOLD`

### 7.3 REST / SSE / 前端联动

检查 REST 摘要接口：

```bash
curl -s http://127.0.0.1:8080/api/detect/summary
```

检查 SSE 首帧：

```bash
curl -sN --max-time 3 http://127.0.0.1:8080/api/detect/stream | sed -n '1,4p'
```

前端核对点：

1. `summary.total` 持续增长
2. `summary.anomaly` 同时统计 `block` 和 `alert`
3. `AttackTypeCard` 能正确展示 `known_attack` / `suspect_attack` / `unknown_suspect` 这类回退桶
4. `RecentRecordList` 中能正确显示中文决策标签与 `reason_code` 对应说明
5. 页面无 `undefined`、空白卡片或前端控制台异常

### 7.4 告警落盘与停止归档

检查告警文件：

```bash
tail -n 20 result/alerts.jsonl
```

检查完整结果日志：

```bash
tail -n 20 result/result.log
```

确认：

- `alert` 事件进入 `result/alerts.jsonl`
- `pass` 事件不进入 `result/alerts.jsonl`
- 日志记录包含 `final_decision`、`action`、`reason_code`
- 停止检测后完整结果归档到 `result/result.log`

## 8. 强特征专项观察点

人工验证时建议额外记录以下现象：

- benign 回放期间是否出现 `unknown_suspect` 或 `suspect_attack`
- 强特征攻击回放期间是否以 `known_attack` 为主，是否出现明显漏检
- `reason_code` 是否与路径一致
- `summary.byType` 是否优先按 `attack_type` 分桶，缺失时是否回退到 `final_decision`
- 前端“异常类型分布”和“最近异常记录”是否与 Kafka / REST 输出一致

## 9. 验收记录模板

```text
日期：
执行人：
环境：
- Kafka 地址：
- 抓包网卡：
- Python 解释器：
- MODEL_PATH：
- MODEL_SHA256：

功能回归：
- [通过/不通过] predictor --preflight
- [通过/不通过] parsed.flows 输出
- [通过/不通过] infer.results 协议
- [通过/不通过] REST / SSE
- [通过/不通过] 前端展示
- [通过/不通过] alerts.jsonl 落盘
- [通过/不通过] stop 后结果归档

专项观察：
- benign 误报条数：
- 恶意回放 block 条数：
- 恶意回放 alert 条数：
- 是否出现 panic / traceback：
- 是否出现 SSE 断流：

备注：
```

## 10. 关联文档

- [TASKS/开发任务-(UID: 3)/proposal.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/TASKS/开发任务-(UID:%203)/proposal.md:1)
- [TASKS/开发任务-(UID: 3)/plan.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/TASKS/开发任务-(UID:%203)/plan.md:105)
- [docs/dual_engine_testing_guide.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/docs/dual_engine_testing_guide.md:1)
- [docs/phase4-online-validation-2026-04-14.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/docs/phase4-online-validation-2026-04-14.md:1)
