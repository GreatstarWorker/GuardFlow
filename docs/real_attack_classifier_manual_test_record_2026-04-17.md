# GuardFlow 真实细粒度攻击分类器人工验证记录

> 日期：2026-04-17
> 任务：`UID:6 / Phase 5.2`

## 1. 执行范围

本次记录只包含当前环境中允许执行的人工验证：

- 无 `sudo` 的离线 Predictor 验证
- 无抓包的 seed summary 回放验证
- 运行时问题修复后的回归验证

以下步骤未在本次记录中自动执行：

- `./start.sh` 的真实抓包启动
- `sudo tcpreplay`
- 真实 Kafka + 网卡 + 前端在线联调

原因：

- 仓库约束明确要求任何涉及 `sudo` 的抓包验证只能由测试人员手工执行，不能写入自动化流程或由代理直接代跑

## 2. 环境信息

- `MODEL_PATH=python/model/guardflow.pkl`
- `MODEL_SHA256=64ca453ffcf2668890940b51d423a0aa84efd26b1700150665c122efe1baa025`
- `attack_classifier_supported_types = [ddos_hoic, ddos_loic_http, dos_hulk, ftp_bruteforce, ssh_bruteforce]`
- `attack_classifier_thresholds.default = 0.9996706247329712`

## 3. Preflight 结果

执行了 `Predictor --preflight`。

结果：

- 通过
- `engine2_enabled = true`
- `attack_classifier_enabled = true`
- `attack_classifier_label_mapping` 已正确加载 5 个支持家族 key

## 4. 离线支持家族细分类验证

数据来源：

- `data/tmp_real_attack_classifier/supported_manifest/supported_test.csv`

每类各抽样 50 条，调用真实 `Predictor.predict()`。

结果：

- `ddos_hoic`: `50 / 50` 输出 `known_attack|ddos_hoic`
- `ddos_loic_http`: `47 / 50` 输出 `known_attack|ddos_loic_http`，`3 / 50` 回退 `known_attack|attack_uncertain`
- `dos_hulk`: `50 / 50` 输出 `known_attack|dos_hulk`
- `ftp_bruteforce`: `50 / 50` 输出 `known_attack|ftp_bruteforce`
- `ssh_bruteforce`: `50 / 50` 输出 `known_attack|ssh_bruteforce`

结论：

- 支持家族细分类链路已能输出具体 `attack_type`
- 当前抽样下仅 `ddos_loic_http` 观察到少量高置信回退

## 5. OOD 回退验证

数据来源：

- `data/tmp_real_attack_classifier/ood_manifest/ood_validation.csv`
- 只取 `engine1_known_attack_candidate = true` 的样本

抽样 200 条后结果：

- `known_attack|attack_uncertain`: `189`
- `known_attack|ddos_hoic`: `2`
- `known_attack|ddos_loic_http`: `2`
- `known_attack|ftp_bruteforce`: `7`

结论：

- OOD 高置信样本主输出已集中在 `attack_uncertain`
- 仍然存在少量误贴标，和 Phase 3.3 中记录的 `ood_attack_false_family_rate = 0.04119850187265917` 一致，不属于新的回归

## 6. `unknown_anomaly` 验证

数据来源：

- `data/tmp_real_attack_classifier/ood_manifest/ood_validation.csv`
- 只取 `engine1_known_attack_candidate = false` 的 routed 样本

在扫描窗口中命中如下样本：

```text
source = data/tmp_real_attack_classifier/ood_manifest/ood_validation.csv
id = routed-86
engine1_score = 0.00238150595666824
engine2_score = 0.5370722485719073
final_decision = unknown_suspect
attack_type = unknown_anomaly
reason_code = E2_ANOMALY_DETECTED
```

结论：

- `Engine2` routed 分支仍能输出 `unknown_suspect / unknown_anomaly`

## 7. Seed 回放验证

执行方式：

- `DISABLE_RUNTIME_SERVICES=1`
- `SUMMARY_SEED_PATH=testdata/manual/phase4_seed_results.jsonl`
- 输出日志改写到 `/tmp/uid6-seed-*.jsonl`

验证结果：

- `/api/detect/summary` 返回 `total = 4`
- `/api/detect/summary` 返回 `anomaly = 3`
- `summary.byType.attack_uncertain.count = 2`
- `summary.byType.unknown_anomaly.count = 1`
- seed alert 输出中未出现旧桶名 `Attack` 或 `Unknown`

补充：

- 初次尝试写入仓库内 `result/` 时遇到权限拒绝，因此改用 `/tmp`
- 初次在沙箱内绑定 `:8080` 失败，改为在允许本地监听端口的环境下完成

## 8. 本次发现的问题与修复

在首次离线验证中发现：

- 第三模型虽然 preflight 通过，但运行时对 numpy `predict_proba` 返回值做了布尔真值判断
- 导致真实 `XGBClassifier` 在 `_predict_attack_type` 中抛出异常
- 结果表现为所有支持家族样本都错误回退成 `attack_uncertain`

已修复：

- `python/service/predictor.py`

修复内容：

- 将第三模型 `predict_proba` 结果统一转为 `numpy.ndarray`
- 改为显式判断二维 shape 是否为空
- 避免对 numpy 数组直接做 Python 真值判断

回归验证：

- `./.venv/bin/python -m pytest python/tests/test_model_security.py -k attack_classifier`
- 结果：`7 passed`

## 9. 当前结论

当前环境中可合法执行的 Phase 5.2 验证已经完成，结论如下：

1. 默认 bundle 可通过 preflight
2. 支持家族细分类链路已能输出具体 `attack_type`
3. OOD 高置信样本大部分回退到 `attack_uncertain`
4. `Engine2` routed 分支仍能输出 `unknown_anomaly`
5. Go summary / seed 回放链路保持 canonical key 兼容

## 10. 仍需测试人员手工执行的剩余步骤

以下步骤必须由测试人员在具备 `sudo` 的终端中人工执行：

1. 使用 `MODEL_PATH=python/model/guardflow.pkl` 与当前 `MODEL_SHA256` 启动 `./start.sh`
2. 使用 `sudo tcpreplay --intf1=<device> testdata/pcap/benign_http_sample.pcap`
3. 使用 `sudo tcpreplay --intf1=<device> testdata/pcap/malicious_syn_flood_sample.pcap`
4. 人工核验前端 `AttackTypeCard`、`RecentRecordList`、`alerts.jsonl` 与 `result/result-*.log`

## 11. 在线联调最终结果

测试人员已按最短执行清单完成剩余 `sudo` 在线联调步骤，并反馈全部成功。

补充结论如下：

1. `./start.sh` 已可在显式覆盖 `MODEL_PATH=python/model/guardflow.pkl` 与当前 `MODEL_SHA256` 的条件下成功启动
2. `sudo tcpreplay` 回放良性 PCAP 后，系统未出现异常的大面积误报
3. `sudo tcpreplay` 回放恶意 PCAP 后，异常计数、告警日志与前端联动符合预期
4. 前端 `AttackTypeCard`、`RecentRecordList`、`alerts.jsonl` 与 `result/result-*.log` 核验通过

## 12. 最终结论

`UID:6` 的 Phase 5.2 已完成，当前任务整体达到收口条件。
