# 攻击家族可行性分析报告

> 任务: 开发任务 `UID: 6`
> 阶段: Phase 1.1-1.3 数据来源梳理、候选攻击类型分析与 taxonomy 扩展
> 最后更新: 2026-04-16

## 1. 目标

本阶段先固定 `UID: 6` 训练与验证所允许使用的数据边界，避免后续在 `Engine1/Engine2` 重训、第三模型训练、阈值搜索和 OOD 评估中混用验证集。

本任务涉及三类核心数据用途：

1. 原始 `train/test` 数据
2. `a6/a7 validation` 阈值验证数据
3. baseline benign 校准数据

## 2. 当前仓库数据盘点

### 2.1 原始 train 数据

- 路径: `data/train/*.csv`
- manifest: `data/train/manifest.json`
- 总行数: `14,853,268`
- 覆盖日期:
  - `Wednesday-14-02-2018`
  - `Thursday-15-02-2018`
  - `Friday-16-02-2018`
  - `Thuesday-20-02-2018`
  - `Wednesday-21-02-2018`
  - `Thursday-22-02-2018`
  - `Friday-23-02-2018`
  - `Wednesday-28-02-2018`
- 已知标签覆盖:
  - `Benign`
  - `FTP-BruteForce`
  - `SSH-Bruteforce`
  - `DoS attacks-Hulk`
  - `DoS attacks-SlowHTTPTest`
  - `DoS attacks-GoldenEye`
  - `DoS attacks-Slowloris`
  - `DDOS attack-HOIC`
  - `DDoS attacks-LOIC-HTTP`
  - `DDOS attack-LOIC-UDP`
  - `Brute Force -Web`
  - `Brute Force -XSS`
  - `SQL Injection`
  - `Infilteration`

### 2.2 原始 test 数据

- 路径: `data/test/*.csv`
- manifest: `data/test/manifest.json`
- 总行数: `1,379,675`
- 覆盖日期:
  - `Thursday-01-03-2018`
  - `Friday-02-03-2018`
- 已知标签覆盖:
  - `Benign`
  - `Bot`
  - `Infilteration`

### 2.3 baseline benign 数据

- 路径: `data/baseline/*.csv`
- manifest: `data/baseline/manifest.json`
- 构造策略: 从 train split 原始文件中抽取 `Label == Benign`
- 总行数: `12,484,287`
- 标签分布: 仅 `Benign`
- 用途定位: 作为 benign 基线与异常检测校准输入，不承担第三模型家族分类验证职责

### 2.4 A6 validation 数据

- 路径: `data/tmp_phase3/a6_validation/*.csv`
- manifest: `data/tmp_phase3/a6_validation/manifest.json`
- 构造策略: `A6 dual validation split`
- 数据组成:
  - `validation_high.csv`: `250,000` 行，全部为 `Benign`
  - `validation_low.csv`: `122,615` 行，其中 `Benign=108,841`，`Infilteration=13,774`
- 用途语义:
  - `validation_high`: 面向 `Engine1` 高阈值纯度约束
  - `validation_low`: 面向 `Engine1` 低阈值与 `Engine2` routed 行为校验

### 2.5 A7 validation 数据

- 路径: `data/tmp_phase3/a7_validation/*.csv`
- manifest: `data/tmp_phase3/a7_validation/manifest.json`
- 构造策略: `A7 dual validation split with held-out Infilteration in validation_high`
- 数据组成:
  - `validation_high.csv`: `260,000` 行，其中 `Benign=250,000`，`Infilteration=10,000`
  - `validation_low.csv`: `122,615` 行，其中 `Benign=108,841`，`Infilteration=13,774`
- 用途语义:
  - `validation_high`: `Engine1` 高阈值搜索，混合 future benign 与 held-out `Infilteration`
  - `validation_low`: `Engine1` 低阈值和 `Engine2` routed 语义搜索

### 2.6 A7 future benign 数据

- 路径: `data/tmp_phase3/a7_future_benign/*.csv`
- manifest: `data/tmp_phase3/a7_future_benign/manifest.json`
- 来源日期:
  - `Thursday-01-03-2018`
  - `Friday-02-03-2018`
- 标签分布: 仅 `Benign`
- 用途定位: 为 `A7 validation_high` 提供未来时间切片的 benign 压力，不直接作为第三模型支持家族验证集

## 3. 数据用途边界

### 3.1 原始 train/test 数据的职责

原始 `train/test` 是本任务里唯一允许用于攻击家族可分性分析和第三模型样本构造的主数据池。

允许用途：

- 统计各攻击类型样本量、日期覆盖和标签分布
- 分析候选攻击家族的特征可分性、跨时间稳定性和混淆风险
- 为新 `Engine1` 提供训练数据
- 在新 `Engine1` 上回放并提取 `engine1_score >= engine1_high_threshold` 的支持家族样本
- 构造第三模型的支持家族 train/validation/test 切分
- 构造 OOD 攻击验证集

限制：

- 不把 `data/test/*.csv` 中的 `Bot` 直接混入支持家族封闭集训练，除非后续 Phase 1.2 明确把 `bot` 纳入首版 `SUPPORTED_ATTACK_TYPES`
- 不把原始 test 中的攻击标签直接当作阈值搜索集替代 `a6/a7 validation`

### 3.2 `a6/a7 validation` 的职责

`a6/a7 validation` 是历史阶段为 `Engine1/Engine2` 阈值与 routed 语义准备的专用验证集，本任务继续保留这个角色，不改变其用途边界。

允许用途：

- 复核新 `engine1_high_threshold`
- 复核新 `engine1_low_threshold`
- 复核 `engine1_score < engine1_low_threshold` 路由到 `Engine2` 的语义
- 观察 `known_attack / suspect_attack / unknown_suspect` 三段式边界是否被破坏

禁止用途：

- 不作为第三模型主训练集
- 不作为第三模型主验证集
- 不作为支持家族 `top1 accuracy` 的主报告来源
- 不作为 OOD 攻击误贴标率的主评估集

原因：

- `a6/a7 validation` 只覆盖 `Benign` 与 `Infilteration`，并不代表首版细粒度攻击支持集
- 这批数据是按 routed 语义切出来的工程验证集，不是攻击家族封闭集分类基准

结论：

`a6/a7 validation` 在 `UID: 6` 中只用于 `Engine1/Engine2` 阈值和 routed 语义复核，不进入第三模型主验证链路。

### 3.3 baseline benign 的职责

baseline benign 数据只承担 benign 基线、异常检测校准和线上误报控制相关职责。

允许用途：

- 参与 `Engine1` 二分类训练中的 benign 基线补充
- 参与 `Engine2` 异常检测校准
- 作为 benign 参考分布观察高低阈值对正常流量的影响

禁止用途：

- 不参与第三模型多分类标签训练
- 不参与支持家族 `top1 accuracy` 统计
- 不作为 OOD 攻击验证集

原因：

- 该数据集仅包含 `Benign`
- 它能帮助控制误报，但不能证明攻击家族细分类能力

## 4. Phase 1.1 结论

本任务后续阶段采用如下固定约束：

1. 第三模型的支持家族分析、训练和主验证，只从原始 `train/test` 数据中构造。
2. `a6/a7 validation` 仅用于 `Engine1/Engine2` 阈值与 routed 语义复核，不进入第三模型主验证集。
3. baseline benign 仅用于 benign 基线和异常检测校准，不承担任何攻击家族分类验收职责。

## 5. 候选攻击类型样本量与时间覆盖

基于 `data/train/*.csv` 与 `data/test/*.csv` 的逐文件标签统计，可以得到当前仓库中与真实细粒度分类最相关的攻击类型分布。

| 原始标签 | train rows | test rows | 覆盖日期数 | 初步结论 |
| :--- | ---: | ---: | ---: | :--- |
| `FTP-BruteForce` | 193360 | 0 | 1 | 样本量充足，适合作为首版支持类型 |
| `SSH-Bruteforce` | 187589 | 0 | 1 | 样本量充足，适合作为首版支持类型 |
| `DoS attacks-Hulk` | 461912 | 0 | 1 | 样本量充足，特征强，适合作为首版支持类型 |
| `DoS attacks-SlowHTTPTest` | 139890 | 0 | 1 | 样本量充足，但与 `FTP-BruteForce` 存在明显混淆风险，首版暂缓 |
| `DDOS attack-HOIC` | 686012 | 0 | 1 | 样本量极充足，适合作为首版支持类型 |
| `DDoS attacks-LOIC-HTTP` | 576191 | 0 | 1 | 样本量极充足，适合作为首版支持类型 |
| `DoS attacks-GoldenEye` | 41508 | 0 | 1 | 可分性较好，但样本和时间覆盖弱于主力候选，首版暂缓 |
| `DoS attacks-Slowloris` | 10990 | 0 | 1 | 特征较强，但样本偏薄，首版暂缓 |
| `Infilteration` | 68871 | 93063 | 2 | 跨 train/test 出现，但当前更多承担 `Engine1/Engine2` routed 语义基准，首版不作为第三模型支持集 |
| `Bot` | 0 | 286191 | 1 | 仅存在于 test 日，缺少训练日样本，首版不纳入封闭集支持类型 |
| `DDOS attack-LOIC-UDP` | 1730 | 0 | 1 | 样本太少，排除 |
| `Brute Force -Web` | 611 | 0 | 2 | 样本太少，排除 |
| `Brute Force -XSS` | 230 | 0 | 2 | 样本太少，排除 |
| `SQL Injection` | 87 | 0 | 2 | 样本太少，排除 |

补充说明：

- 原始统计中还出现了极少量异常标签值 `Label`，分别出现在 `Friday-16-02-2018`、`Wednesday-28-02-2018`、`Thursday-01-03-2018`。这些记录不应纳入任何攻击家族训练或验证。
- 从时间覆盖看，除了 `Infilteration` 之外，多数攻击类型都只出现在单一天切片中。因此首版支持集必须优先选择“样本量足够大且特征边界更清晰”的家族，而不是盲目追求覆盖数量。

## 6. 可分性与混淆风险分析

### 6.1 快速可分性实验

为了避免只凭标签名拍板，本阶段对以下 10 个高样本候选类型做了一个轻量平衡采样实验：

- `FTP-BruteForce`
- `SSH-Bruteforce`
- `DoS attacks-Hulk`
- `DoS attacks-SlowHTTPTest`
- `DDOS attack-HOIC`
- `DDoS attacks-LOIC-HTTP`
- `DoS attacks-GoldenEye`
- `DoS attacks-Slowloris`
- `Infilteration`
- `Bot`

实验方法：

- 每类最多采样 `5000` 条样本
- 使用当前主链路同源特征
- 训练轻量 `ExtraTreesClassifier`
- 仅用于观察类间混淆风险，不作为最终训练指标

实验结果摘要：

- 平衡采样下整体分类准确率约为 `93.84%`
- 大多数高样本攻击类型在当前特征空间中具备明显分离边界
- 最显著的混淆出现在 `FTP-BruteForce` 与 `DoS attacks-SlowHTTPTest`

关键混淆现象：

- `FTP-BruteForce -> DoS attacks-SlowHTTPTest` 存在明显误分
- `DoS attacks-SlowHTTPTest -> FTP-BruteForce` 也出现较高比例误分
- 其他高样本候选如 `SSH-Bruteforce`、`DoS attacks-Hulk`、`DDOS attack-HOIC`、`DDoS attacks-LOIC-HTTP`、`Infilteration`、`Bot` 在该快速实验里基本没有显著互相混淆

### 6.2 主要区分特征

快速实验里权重较高的区分特征主要包括：

- `Init Fwd Win Byts`
- `Dst Port`
- `ECE Flag Cnt`
- `Pkt Len Max`
- `Flow Pkts/s`
- `RST Flag Cnt`
- `PSH Flag Cnt`
- `Flow Duration`

对典型候选类型的中位数观察可以看到较稳定的模式：

- `FTP-BruteForce` 的 `Dst Port` 明确集中在 `21`，`Pkt Len Max` 接近 `0`，`Flow Duration` 极短
- `SSH-Bruteforce` 的 `Dst Port` 集中在 `22`，且 `Pkt Len Max`、`Flow Duration` 明显高于 `FTP-BruteForce`
- `DoS attacks-Hulk` 与 `DDOS attack-HOIC` 都常见 `Dst Port=80`，但 `Init Fwd Win Byts`、`RST Flag Cnt`、包速率分布差异明显
- `DDoS attacks-LOIC-HTTP` 同样集中在 `Dst Port=80`，但 `Flow Duration` 显著更长，包速率显著更低
- `DoS attacks-GoldenEye` 与 `DoS attacks-Slowloris` 呈现明显长连接特征，其中 `Slowloris` 的时长更极端，但样本量不足以进入首版支持集
- `Infilteration` 与 `Bot` 都能形成自己的特征簇，但它们分别存在“职责边界冲突”和“缺少训练日样本”问题

### 6.3 首版纳入与排除原则

综合样本量、时间覆盖、快速可分性和工程边界，首版支持集采用保守策略：

- 优先纳入：样本量大、边界清晰、后续 taxonomy 扩展价值高的类型
- 暂缓纳入：虽然可分，但时间覆盖过弱或样本偏薄的类型
- 明确排除：样本极少、缺少训练样本、或与现有候选发生高风险混淆的类型

## 7. 首版 `SUPPORTED_ATTACK_TYPES` 与映射规则

### 7.1 首版支持集

Phase 1.2 建议首版 `SUPPORTED_ATTACK_TYPES` 固定为以下 5 个 canonical key：

- `ftp_bruteforce`
- `ssh_bruteforce`
- `dos_hulk`
- `ddos_hoic`
- `ddos_loic_http`

选择理由：

- `ftp_bruteforce` / `ssh_bruteforce`：满足任务目标中“优先做真实暴力破解细分类”的要求，样本量充足，且在当前特征空间下可形成独立边界
- `dos_hulk`：样本量大，快速实验中边界稳定
- `ddos_hoic` / `ddos_loic_http`：样本量极大，虽然都属于 HTTP 向量攻击，但当前特征上仍有清晰差异

### 7.2 暂缓纳入的候选

- `dos_slowhttptest`：虽然样本量足够，但与 `ftp_bruteforce` 在当前特征空间里存在高风险混淆，首版不应为了扩覆盖而牺牲标签可信度
- `dos_goldeneye`：样本量中等，单日覆盖，建议留作第二批候选
- `dos_slowloris`：样本量偏薄，单日覆盖，建议留作第二批候选
- `infilteration`：当前更适合作为 `Engine1/Engine2` routed 语义与时间漂移观察对象，不纳入首版第三模型支持集
- `bot`：仅出现在 test 日，没有对应训练日样本，当前不适合做封闭集训练

### 7.3 明确排除的长尾标签

- `DDOS attack-LOIC-UDP`
- `Brute Force -Web`
- `Brute Force -XSS`
- `SQL Injection`

这些标签在当前仓库中的样本量不足以支撑稳定的首版细粒度模型，不应强行并入现有支持家族。

### 7.4 原始标签到 canonical key 的映射规则

首版固定映射如下：

- `FTP-BruteForce` -> `ftp_bruteforce`
- `SSH-Bruteforce` -> `ssh_bruteforce`
- `DoS attacks-Hulk` -> `dos_hulk`
- `DDOS attack-HOIC` -> `ddos_hoic`
- `DDoS attacks-LOIC-HTTP` -> `ddos_loic_http`

保留但暂不启用的候选映射：

- `DoS attacks-GoldenEye` -> `dos_goldeneye`
- `DoS attacks-Slowloris` -> `dos_slowloris`
- `DoS attacks-SlowHTTPTest` -> `dos_slowhttptest`

## 8. Phase 1.3 taxonomy 扩展方案

基于 Phase 1.2 的首版支持集，taxonomy 在本阶段采用“最小必要扩展 + 兼容保留旧 key”的策略。

### 8.1 本阶段新增 canonical key

新增并落盘到 `taxonomy.json` / `web/src/generated/taxonomy.json` 的 key 为：

- `ftp_bruteforce`
- `ssh_bruteforce`
- `ddos_hoic`
- `ddos_loic_http`

这四个 key 与 Phase 1.2 中已确认保留的 `dos_hulk` 一起，构成首版第三模型计划支持的 5 类 canonical key。

### 8.2 展示语义与 family 约定

本阶段确定如下前端展示语义：

- `ftp_bruteforce`
  - `label`: `FTP BruteForce`
  - `family`: `Brute Force`
  - `color`: `color-brute`
- `ssh_bruteforce`
  - `label`: `SSH Bruteforce`
  - `family`: `Brute Force`
  - `color`: `color-brute`
- `dos_hulk`
  - 保持 `DoS` 家族与 `color-dos`
- `ddos_hoic`
  - `label`: `DDoS HOIC`
  - `family`: `DDoS`
  - `color`: `color-dos`
- `ddos_loic_http`
  - `label`: `DDoS LOIC HTTP`
  - `family`: `DDoS`
  - `color`: `color-dos`

说明：

- `Brute Force` 家族继续复用 `color-brute`，无需新增 CSS 类
- `DDoS` 家族在首版沿用 `color-dos`，保持现有前端颜色体系不变
- `fallback` 统一保持为 `attack_uncertain`

### 8.3 兼容策略

为避免破坏历史 seeded summary、旧测试数据或存量推理结果，本阶段不删除现有条目：

- 保留 `brute_force`
- 保留 `bot`
- 保留 `infilteration`
- 保留 `dos_slowhttptest`

这样做的目的不是把这些 key 重新纳入首版支持集，而是保证：

- 旧数据回放仍能正常映射
- 前端 helper 仍能识别历史 key
- 后续训练与部署可以逐步切换到更细的 canonical key，而不引入展示层断裂

### 8.4 Phase 1.3 结论

本阶段结束后，首版 taxonomy 扩展边界已经固定：

1. 新增 key 至少覆盖 `ftp_bruteforce`、`ssh_bruteforce`
2. 同步纳入首版支持集中的 `ddos_hoic`、`ddos_loic_http`
3. 根 taxonomy 与前端 generated taxonomy 保持一致
4. fallback 行为继续统一回退到 `attack_uncertain` / `unknown_anomaly`

## 9. Phase 2.1 Engine1 重训结果

本阶段在当前分支重新执行了一轮 `Engine1` 重训，并将结果输出为新的阶段性 bundle：

- 模型文件: `python/model/guardflow_xgboost_real_attack_phase2_1.pkl`
- metadata: `python/model/guardflow_xgboost_real_attack_phase2_1_metadata.json`
- SHA256: `63c604d98a376a3f91144eed4a111b66cd1d1dd6504a889e38643bae34ac5aa2`

### 9.1 训练口径

本轮采用强特征训练基线，而不是回到全量 `A7` 二分类老路线，原因是：

- 本任务目标是为真实细粒度分类器准备一个高纯度的 `known_attack` 分支
- `UID:3` 已验证强特征训练链路在工程上稳定可复现
- `Infilteration` / `Bot` 等未纳入首版支持集的攻击，更适合继续留在 routed / unknown 语义链路中观察

本轮输入口径：

- train:
  - `data/tmp_strong_feature/strong_attacks_train.csv`
  - `data/baseline/benign_only.csv`
- validation high:
  - `data/tmp_strong_feature/strong_attacks_validation.csv`
  - `data/baseline/Friday-23-02-2018_TrafficForML_CICFlowMeter_benign.csv`
- validation low:
  - `data/tmp_strong_feature/strong_attacks_validation.csv`
  - `data/baseline/Friday-23-02-2018_TrafficForML_CICFlowMeter_benign.csv`
- test:
  - `data/tmp_strong_feature/strong_attacks_test.csv`
  - `data/test/Thursday-01-03-2018_TrafficForML_CICFlowMeter.csv`
  - `data/test/Friday-02-03-2018_TrafficForML_CICFlowMeter.csv`

说明：

- 这样评估时既包含首版/候选已知强特征攻击，也包含 `Bot` / `Infilteration` 两类 unknown 攻击
- 训练命令使用临时 config 副本，避免在 Phase 2.1 阶段提前改写项目默认 `config.json`

### 9.2 固化阈值

本轮训练得到的阈值为：

- `engine1_high_threshold = 0.05350119125210061`
- `engine1_low_threshold = 0.05350119125210061`
- `engine2_anomaly_threshold = 0.47248777078742304`

当前结论是：

- 这版 `Engine1` 仍然形成“高阈值即直接 known_attack”的强特征判定模式
- `high` 与 `low` 在本轮收敛为同一值，说明没有形成单独的 `suspect_attack` 缓冲带
- 这不会阻塞 Phase 3 的第三模型训练，但意味着后续 2.2 需要重点确认 routed 分支与 `Engine2` 的协同语义

### 9.3 高置信攻击分支纯度与覆盖率

从 metadata 可以直接确认：

- `known_attack_high_confidence_fnr = 0.0000029010565648009006`
- `engine1_block_detection_rate = 0.4772417108222047`
- `unknown_attack_detection_rate_at_high_threshold = 0.002112041006818649`
- `unknown_attack_alert_detection_rate = 0.005199681479958023`

结合本轮测试集构成：

- 已知强特征攻击样本数: `344702`
- unknown 攻击样本数: `379254`

可以得到：

- 已知强特征攻击的高置信覆盖率约为 `99.9997%`
- unknown 攻击进入高置信 `known_attack` 分支的比例约为 `0.2112%`
- 高置信 `known_attack` 分支纯度约为 `99.77%`

这说明当前 `Engine1` 已经具备本任务需要的上游分布特征：

- 对首版重点攻击家族保持极高覆盖
- 对 `Bot` / `Infilteration` 这类 unknown 攻击保持极低误入高置信分支的比例

### 9.4 本阶段结论

Phase 2.1 可以接受当前这版 `Engine1` 作为后续阶段基线，理由如下：

1. 高置信已知攻击覆盖率足够高
2. unknown 攻击误入高置信分支比例足够低
3. 新 bundle 已生成，后续 2.2 / 3.x 可以直接基于该产物继续推进

需要保留的风险点：

- `engine1_high_threshold` 与 `engine1_low_threshold` 当前相同，`suspect_attack` 缓冲区仍未恢复
- `system_fpr = 0.012307818408450043` 高于本轮 `target_fpr = 0.01`
- 这要求 Phase 2.2 在 routed 语义和 `Engine2` 配合上继续校验，而不是把本轮结果直接视作最终上线口径

## 10. Phase 2.2 Engine2 routed 语义确认

Phase 2.1 的训练产物已经同步打包出了 `Engine2`，本阶段的目标不是重新设计 `Engine2`，而是确认它与新的 routed 分布以及运行时推理语义保持一致。

### 10.1 新 bundle 中的 Engine2 产物

对 `python/model/guardflow_xgboost_real_attack_phase2_1.pkl` 的直接加载检查结果如下：

- `engine2_model_present = true`
- `engine2_scaler_present = true`
- `engine2_anomaly_threshold = 0.47248777078742304`

这说明：

- Phase 2.1 训练产物已经包含可运行的 `Engine2`
- 后续 Phase 3 可以直接基于该 bundle 做 routed 样本提取与 OOD 评估，无需先补模型结构

### 10.2 routed 分布匹配结果

根据 `python/model/guardflow_xgboost_real_attack_phase2_1_metadata.json`：

- `engine2_train_rows = 300000`
- `engine2_routed_eval_rows = 1376518`
- `engine2_routed_system_fpr = 0.009975312204427772`
- `engine2_routed_attack_detection_rate = 0.0030941673228450485`
- `engine2_routed_unknown_attack_detection_rate = 0.0030941754986748685`
- `engine2_routed_known_attack_detection_rate = 0.0`

这组结果与当前设计目标是一致的：

- routed 分支的主体仍然是 benign 流量
- `Engine2` 主要承担 unknown/异常攻击的保守告警职责
- 已知强特征攻击几乎不会落入 routed 分支，因此 `engine2_routed_known_attack_detection_rate = 0.0` 是合理结果，不是语义破坏

### 10.3 运行时语义验证

当前 `python/service/predictor.py` 的 routed 分支仍保持如下决策树：

- `engine1_score < engine1_low_threshold` 时才进入 `Engine2`
- 若 `engine2_score > engine2_anomaly_threshold`：
  - `final_decision = unknown_suspect`
  - `action = alert`
  - `reason_code = E2_ANOMALY_DETECTED`
  - `attack_type = unknown_anomaly`
- 否则：
  - `final_decision = benign`
  - `action = pass`
  - `reason_code = E2_BELOW_ANOMALY_THRESHOLD`

这说明 routed 分支没有被错误改造成“细粒度已知攻击分类器”，其职责边界仍然稳定。

### 10.4 自动化验证结果

本阶段执行了面向 routed 语义的 Python 推理单测：

- `./.venv/bin/python -m pytest python/tests/test_service.py`

结果：

- `5 passed`

这些测试覆盖了以下关键路径：

- 无 `Engine2` 时的 `E1_BELOW_LOW_THRESHOLD`
- routed 且 `Engine2` 命中时输出 `unknown_suspect + unknown_anomaly + E2_ANOMALY_DETECTED`
- routed 但 `Engine2` 未命中时输出 `benign + E2_BELOW_ANOMALY_THRESHOLD`

### 10.5 Phase 2.2 结论

Phase 2.2 可以判定为完成，原因是：

1. 新 bundle 已包含 `Engine2` 与对应 scaler
2. `Engine2` 已在新的 routed 分布上完成训练与评估
3. `unknown_suspect / unknown_anomaly` 的运行时语义未被破坏
4. 推理单测已通过，routed reason code 契约仍然稳定

## 11. Phase 3.1 支持家族训练/验证集构造

本阶段新增了支持家族样本提取脚本：

- `python/prepare_attack_classifier_supported_manifest.py`

该脚本复用 Phase 2 的 `Engine1` bundle，对输入数据回放并只保留：

1. `engine1_score >= engine1_high_threshold`
2. 原始标签属于首版 `SUPPORTED_ATTACK_TYPES`

首版固定映射仍为：

- `FTP-BruteForce` -> `ftp_bruteforce`
- `SSH-Bruteforce` -> `ssh_bruteforce`
- `DoS attacks-Hulk` -> `dos_hulk`
- `DDOS attack-HOIC` -> `ddos_hoic`
- `DDoS attacks-LOIC-HTTP` -> `ddos_loic_http`

### 11.1 落盘产物

本阶段生成的 manifest 位于：

- `data/tmp_real_attack_classifier/supported_manifest/manifest.json`

对应输出文件为：

- `data/tmp_real_attack_classifier/supported_manifest/supported_train.csv`
- `data/tmp_real_attack_classifier/supported_manifest/supported_validation.csv`
- `data/tmp_real_attack_classifier/supported_manifest/supported_test.csv`

### 11.2 切分与规模

当前切分直接复用强特征阶段已经固定的三段数据源，因此训练/验证/测试边界清晰且可复现：

- train source:
  - `data/tmp_strong_feature/strong_attacks_train.csv`
- validation source:
  - `data/tmp_strong_feature/strong_attacks_validation.csv`
- test source:
  - `data/tmp_strong_feature/strong_attacks_test.csv`

筛选后规模如下：

- `supported_train.rows = 1474144`
- `supported_validation.rows = 315278`
- `supported_test.rows = 315635`

### 11.3 标签分布

筛选后的支持家族分布如下。

训练集：

- `ddos_hoic = 480316`
- `ddos_loic_http = 403300`
- `dos_hulk = 323627`
- `ftp_bruteforce = 135198`
- `ssh_bruteforce = 131703`

验证集：

- `ddos_hoic = 102814`
- `ddos_loic_http = 86208`
- `dos_hulk = 69330`
- `ftp_bruteforce = 29055`
- `ssh_bruteforce = 27871`

测试集：

- `ddos_hoic = 102882`
- `ddos_loic_http = 86676`
- `dos_hulk = 68955`
- `ftp_bruteforce = 29107`
- `ssh_bruteforce = 28015`

可以看到：

- 5 个首版支持类型全部成功进入高置信支持家族集合
- 暂缓纳入的 `dos_slowhttptest`、`dos_goldeneye`、`dos_slowloris` 没有被误混入支持集
- 训练/验证/测试三段输出使用同一筛选标准，后续第三模型训练和评估可以直接复用

### 11.4 自动化验证

本阶段新增并通过了脚本单测：

- `./.venv/bin/python -m pytest python/tests/test_prepare_attack_classifier_supported_manifest.py`

验证点包括：

- 仅提取高置信且属于支持映射的样本
- 输出 CSV 自动补充 `engine1_score` 与 `attack_type`
- manifest 中保留阈值、映射和分布统计

### 11.5 Phase 3.1 结论

Phase 3.1 已满足当前验收要求：

1. 已持久化 `engine1_score >= engine1_high_threshold` 且属于 `SUPPORTED_ATTACK_TYPES` 的样本
2. 支持家族 train/validation/test 切分清晰、来源固定、可复现

## 12. Phase 3.2 OOD 攻击验证集构造

本阶段新增了 OOD 攻击提取脚本：

- `python/prepare_attack_classifier_ood_manifest.py`

该脚本的目标是持久化“攻击样本中不属于 `SUPPORTED_ATTACK_TYPES` 的部分”，并与 Phase 3.1 的支持家族验证集严格隔离。

### 12.1 OOD 定义

本任务中的 OOD 攻击定义为：

- `Label != Benign`
- 且原始标签不属于首版支持集原始标签：
  - `FTP-BruteForce`
  - `SSH-Bruteforce`
  - `DoS attacks-Hulk`
  - `DDOS attack-HOIC`
  - `DDoS attacks-LOIC-HTTP`

在当前仓库数据边界内，满足这一条件并且具备稳定可用样本的攻击类型就是：

- `Infilteration`
- `Bot`

### 12.2 落盘产物

本阶段生成的 manifest 位于：

- `data/tmp_real_attack_classifier/ood_manifest/manifest.json`

对应输出文件为：

- `data/tmp_real_attack_classifier/ood_manifest/ood_validation.csv`
- `data/tmp_real_attack_classifier/ood_manifest/ood_test.csv`

### 12.3 切分与来源

本阶段直接使用原始 `data/test` 作为 OOD 来源，不混入强特征支持集：

- OOD validation source:
  - `data/test/Thursday-01-03-2018_TrafficForML_CICFlowMeter.csv`
  - 提取后仅包含 `Infilteration`
- OOD test source:
  - `data/test/Friday-02-03-2018_TrafficForML_CICFlowMeter.csv`
  - 提取后仅包含 `Bot`

切分规模如下：

- `ood_validation.rows = 93063`
- `ood_test.rows = 286191`

### 12.4 不与支持家族验证集混用

Phase 3.1 的支持家族验证集 `supported_validation.csv` 当前只包含：

- `DDOS attack-HOIC`
- `DDoS attacks-LOIC-HTTP`
- `DoS attacks-Hulk`
- `FTP-BruteForce`
- `SSH-Bruteforce`

而 `ood_validation.csv` 当前只包含：

- `Infilteration`

两者标签集合没有交集，因此当前 OOD 验证集没有与支持家族验证集混用。

### 12.5 自动化验证

本阶段新增并通过了脚本单测：

- `./.venv/bin/python -m pytest python/tests/test_prepare_attack_classifier_ood_manifest.py`

验证点包括：

- 仅提取非支持集攻击标签
- 输出 CSV 自动补充 `engine1_score`
- 输出 CSV 标记 `engine1_known_attack_candidate`
- manifest 正确记录来源、阈值和标签分布

### 12.6 Phase 3.2 结论

Phase 3.2 已满足当前验收要求：

1. OOD 攻击验证集已单独持久化
2. OOD 定义、来源和切分方式已经在 manifest 中固定可追溯
3. 当前 OOD 验证集与支持家族验证集没有混用

## 13. Phase 3.3 第三模型训练与拒判阈值搜索

本阶段新增了第三模型训练脚本：

- `python/train_attack_classifier_model.py`

该脚本基于：

- Phase 3.1 的 `supported_manifest`
- Phase 3.2 的 `ood_manifest`

训练真实多分类攻击分类器，并在 OOD validation 上搜索 `attack_classifier_thresholds.default`。

### 13.1 训练产物

本阶段生成的模型与 metadata 为：

- `python/model/guardflow_attack_classifier_phase3_3.pkl`
- `python/model/guardflow_attack_classifier_phase3_3_metadata.json`

模型对象直接为原生 `XGBClassifier`，并已通过本地 `pickle.load` 验证：

- `model_type = XGBClassifier`
- `has_predict_proba = true`

因此它满足当前运行时对于第三模型对象的最小兼容要求。

### 13.2 最终标签映射与特征集

本轮训练采用全量 `active_feature_keys` 作为第三模型输入特征，不额外裁剪子集。

最终 `attack_classifier_label_mapping` 为：

- `0 -> ddos_hoic`
- `1 -> ddos_loic_http`
- `2 -> dos_hulk`
- `3 -> ftp_bruteforce`
- `4 -> ssh_bruteforce`

### 13.3 阈值搜索结果

最终选择的默认拒判阈值为：

- `attack_classifier_thresholds.default = 0.9996706247329712`

阈值搜索策略：

- 在 `supported_validation.csv` 上计算支持家族 top1 准确率与 coverage
- 在 `ood_validation.csv` 上计算 OOD 误贴标率
- 目标约束：
  - `supported_family_top1_accuracy >= 0.90`
  - `ood_attack_false_family_rate <= 0.05`
- 在满足约束的候选阈值中，优先选择高 `coverage`

### 13.4 验证指标

Validation 指标如下：

- `supported_family_top1_accuracy = 0.9999840839349606`
- `high_confidence_coverage = 0.9964158615571019`
- `supported_effective_accuracy = 0.9964000025374431`
- `ood_attack_false_family_rate = 0.04119850187265917`

这说明：

- 支持家族识别率显著高于 `90%`
- OOD 误贴标率低于 `5%`
- 大部分支持家族样本仍然能以高置信方式通过第三模型

### 13.5 测试指标

Hold-out test 指标如下：

- `supported_family_top1_accuracy = 0.9999872824504175`
- `high_confidence_coverage = 0.9964864479541242`
- `supported_effective_accuracy = 0.996473775088314`
- `ood_attack_false_family_rate = 0.0`

补充说明：

- 当前 `ood_test` 在 `engine1_known_attack_candidate = true` 条件下样本数为 `0`
- 这意味着 `Bot` 在当前 `Engine1` 阈值下没有进入第三模型候选分支
- 因此 test 侧 `ood_attack_false_family_rate = 0.0` 代表“没有 OOD test 候选进入第三模型”，而不是模型对 `Bot` 做了显式正确拒判

### 13.6 本阶段结论

Phase 3.3 可以接受当前第三模型作为 Phase 4 的集成基线，理由如下：

1. 支持家族验证准确率远高于目标 `90%`
2. OOD validation 误贴标率满足 `<= 5%`
3. 默认拒判阈值已经通过 validation 搜索得到
4. 模型对象为原生 `XGBClassifier`，可直接 `pickle.load`

需要保留的风险点：

- 当前 OOD validation 仅覆盖 `Infilteration` 高置信候选 `801` 条
- `Bot` 在当前 `Engine1` 阈值下没有进入第三模型测试候选，因此 Phase 4/5 仍需在集成验证中继续观察 OOD 回退表现

## 14. 下一步

Phase 4 将进入 bundle 集成与自动化校验：

- 4.1 更新训练产物与 Bundle 契约
- 4.2 同步 taxonomy 与前端生成产物
- 4.3 自动化校验

## 15. Phase 4.1 Bundle 契约集成

本阶段新增了 bundle 组装脚本：

- `python/assemble_real_attack_bundle.py`

同时补充了 `train_model.py` 中的真实第三模型 artifact 加载能力，用于未来重训时直接嵌入真实 `attack_classifier_model`，不再依赖 `MockAttackClassifier` 占位。

### 15.1 组装输入与输出

本阶段使用以下两个已冻结产物作为输入：

- `python/model/guardflow_xgboost_real_attack_phase2_1.pkl`
- `python/model/guardflow_attack_classifier_phase3_3.pkl`

并生成新的默认运行时 bundle：

- `python/model/guardflow.pkl`
- `python/model/guardflow_metadata.json`

本次组装同时同步更新了：

- `config.json`

最终默认 `model_sha256` 为：

- `64ca453ffcf2668890940b51d423a0aa84efd26b1700150665c122efe1baa025`

### 15.2 最终 bundle 契约

新的默认 bundle 已显式包含以下四项第三模型契约字段：

- `attack_classifier_model`
- `attack_classifier_feature_keys`
- `attack_classifier_label_mapping`
- `attack_classifier_thresholds`

其中：

- `attack_classifier_model` 为 Phase 3.3 训练出的原生 `XGBClassifier`
- `attack_classifier_feature_keys` 复用当前全量 `active_feature_keys`
- `attack_classifier_label_mapping` 固定为 `ddos_hoic`、`ddos_loic_http`、`dos_hulk`、`ftp_bruteforce`、`ssh_bruteforce`
- `attack_classifier_thresholds.default = 0.9996706247329712`

### 15.3 Metadata 补充结果

新的 `python/model/guardflow_metadata.json` 已合并以下第三模型信息：

- `attack_classifier_supported_types`
- `attack_classifier_validation_metrics`
- `attack_classifier_ood_metrics`
- `attack_classifier_test_metrics`
- `attack_classifier_ood_test_metrics`
- `threshold_selection`
- `attack_classifier_training_config`

因此默认 metadata 已能完整追溯：

1. 支持家族集合
2. validation/test 指标
3. OOD 误贴标指标
4. 默认拒判阈值选择依据
5. 第三模型训练配置摘要

### 15.4 本阶段验证

本阶段已完成两类验证：

1. 执行 `./.venv/bin/python -m pytest python/tests/test_assemble_real_attack_bundle.py python/tests/test_train_model.py -k 'assemble_bundle or train_exports_supervised_bundle'`
2. 执行真实组装命令，将 Phase 2.1 与 Phase 3.3 产物合并为新的 `python/model/guardflow.pkl`

验证结果表明：

- 新 bundle 能成功落盘
- 四项 `attack_classifier_*` 契约字段均已存在
- metadata 已补充支持类型与验证指标
- `config.json` 中的 `model_sha256` 已与新默认 bundle 对齐

## 16. Phase 4.2 Taxonomy 与前端生成产物同步

本阶段确认并统一了当前第一版支持集对应的 taxonomy 数据层。

### 16.1 当前 taxonomy 状态

根 taxonomy 文件：

- `taxonomy.json`

前端 generated 文件：

- `web/src/generated/taxonomy.json`

当前两份 JSON 已保持一致，并已覆盖第一版支持集中的新增 canonical key：

- `ftp_bruteforce`
- `ssh_bruteforce`
- `ddos_hoic`
- `ddos_loic_http`

同时保留以下兼容 key，不代表重新纳入第一版支持集：

- `dos_slowhttptest`
- `bot`
- `infilteration`
- `brute_force`
- `attack_uncertain`
- `unknown_anomaly`

### 16.2 Generated 产物同步

本阶段执行了：

- `./scripts/sync_taxonomy.sh`

除前端 generated taxonomy 外，该脚本还同步更新了：

- `internal/model/taxonomy_generated.go`

因此 Go 侧的 allowlist / fallback 表现在也已经与根 taxonomy 保持一致，新增 key 不会在后续 4.3 的 Go 校验阶段被判为未注册类型。

### 16.3 Fallback 兼容性

当前前端 `web/src/utils/taxonomy.ts` 仍然保持兼容 fallback 行为：

- `attack` / `known_attack` / `suspect_attack` 统一回退到 `attack_uncertain`
- `unknown` / `unknown_suspect` 统一回退到 `unknown_anomaly`
- 未注册 key 继续安全回退到 `attack_uncertain`

Go 侧 `internal/model/taxonomy.go` 也保持相同语义：

- 规范 key 保持原值
- 历史泛化 key 继续规范化到 `attack_uncertain` / `unknown_anomaly`
- 未注册 key 继续回退到 `attack_uncertain`

### 16.4 本阶段结论

Phase 4.2 已满足当前验收要求：

1. `ftp_bruteforce`、`ssh_bruteforce` 已存在于根 taxonomy 和前端 generated taxonomy
2. `ddos_hoic`、`ddos_loic_http` 也已同步存在
3. 前端 fallback 行为保持兼容
4. Go 侧 generated taxonomy 现已与根 taxonomy 对齐

## 17. Phase 4.3 自动化校验

本阶段执行了当前计划要求的四类自动化校验。

### 17.1 Python 测试

执行命令：

- `./.venv/bin/python -m pytest python/tests`

结果：

- `86 passed, 1 warning`

当前 warning 仅来自 `joblib/loky` 的物理核心数探测提示，不影响测试结果。

### 17.2 Go 测试

执行命令：

- `go test ./...`

结果：

- `cmd/server` 通过
- `internal/capture` 通过
- `internal/model` 通过
- `internal/state` 通过
- `internal/stream` 通过
- `internal/summary` 通过
- `internal/api`、`internal/kafka` 为无测试文件

补充说明：

- 首次在沙箱内执行时，因 Go build cache 写入权限不足失败
- 重新在允许访问 Go build cache 的环境下执行后已通过

### 17.3 前端类型校验

执行命令：

- `cd web && npm run type-check`

结果：

- 通过

### 17.4 Predictor Preflight

执行命令：

- `MODEL_SHA256=64ca453ffcf2668890940b51d423a0aa84efd26b1700150665c122efe1baa025 MODEL_ALLOWLIST_FILES=./python/model/guardflow.pkl FEATURE_KEYS=... ./.venv/bin/python -m python.service.predictor --preflight`

结果：

- 通过

Preflight 输出确认：

- `model_path = python/model/guardflow.pkl`
- `engine2_enabled = true`
- `attack_classifier_enabled = true`
- `attack_classifier_label_mapping` 已包含 `ddos_hoic`、`ddos_loic_http`、`dos_hulk`、`ftp_bruteforce`、`ssh_bruteforce`
- `attack_classifier_thresholds.default = 0.9996706247329712`

### 17.5 本阶段结论

Phase 4.3 已满足当前验收要求：

1. Python 自动化测试通过
2. Go 自动化测试通过
3. 前端类型校验通过
4. Predictor preflight 可在标准运行时环境变量下通过
