# UID: 2 Go/No-Go 结论

## 1. 文档目的

本文件用于对 `UID: 2` 当前已完成的 `Phase 3.1` 探索结果做阶段性路线裁决，明确：

- 哪些目标继续推进。
- 哪些路线应停止重复投入。
- 哪些方向可以进入下一轮低成本验证。

本结论不替代 [proposal.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/TASKS/开发任务-(UID:%202)/proposal.md:1) 中保留的原始核心指标，仅用于当前阶段的工程决策。

## 2. 核心结论

### 2.1 总体判断

`UID: 2` 的原始目标并非一开始就可以直接判定为“不可能完成”，但基于当前 `A1-A8` 的实验结果，已经可以判定：

- 原始“统一 Engine1 作为单模型主防线，同时满足 `Known Attack FNR <= 3%` 且 `FPR <= 5%`”的目标，对当前实现路径为 `No-Go`。
- “Engine1 负责高置信已知攻击拦截，Engine2 承接 suspect/routed 样本补召回”的双引擎职责重构，为 `Go`。
- “基于 A6 保留当前最接近目标的统一 Engine1 基线，再验证二级专项判定器是否带来净收益”的推进方式，为 `Go`。
- “Infilteration 专项子模型直接替代统一 Engine1 成为主防线”的方向，为 `No-Go`。
- “Infilteration 专项子模型仅作为 Engine1 routed/suspect 样本的二级判定器”这一方向，为 `Conditional Go`。

### 2.2 一句话裁决

当前最合理的推进方式不是继续逼统一 `Engine1` 单独达成原始主防线目标，而是保留 `A6` 作为主基线，将后续验证聚焦到：

1. `Engine1` 能否稳定承担高置信拦截职责。
2. `Infilteration` 专项子模型接入 `routed/suspect` 链路后，是否能带来端到端净收益。

当前主方向已进一步明确为：

- `A6 Engine1 + 更强的 routed Infilteration 专项子模型`

## 3. 原始指标与当前证据的关系

### 3.1 已通过的门控

以下门控不是当前阻塞点：

- 单特征 AUC 门槛：已达到 `> 0.55`
- 专项模型 FNR 门槛：已达到 `< 80%`

这说明前期“特征补齐 -> 特征门控”的方向成立，问题主要出现在 Phase 3 的主模型职责和验收定义上。

### 3.2 当前真正失配的指标

真正暴露出结构性问题的是原始全局主防线指标：

- `Known Attack FNR <= 3%`
- `FPR <= 5%`

当前证据表明，这组指标把两类不同语义混在了一起：

- `block FPR`：真正高置信拦截的误报成本。
- `alert/suspect rate`：进入二次判定或后续处理链路的面积。

在双引擎架构里，这两者不应继续合并成同一类误报口径。

## 4. 关键证据

### 4.1 A6 是当前最接近目标的基线

来自 [phase3_1_attempt_log.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/TASKS/开发任务-(UID:%202)/phase3_1_attempt_log.md:232)：

- `engine1_block_fpr = 0.0000019991583543`
- `engine1_alert_fpr = 0.9181704502404487`
- `end_to_end_known_attack_fnr = 0.040263253650587735`

解释：

- `Engine1` 的高置信拦截误报已经极低。
- 双引擎端到端 `Known Attack FNR` 已接近目标，但仍高于 `3%`。
- 真正未解决的问题是 `alert/suspect` 面积过大，而不是 `block` 误报失控。

### 4.2 A7 证明“修正验证口径”不等于自然达标

来自同一文档中 `A7` 与 `A7.2`：

- `A7 family_balance`
  - `engine1_block_fpr = 2.85%`
  - `end_to_end_known_attack_fnr = 14.37%`
- `A7 no_weighting`
  - `engine1_block_fpr = 2.57%`
  - `end_to_end_known_attack_fnr = 14.46%`
- `A7 Infilteration-only boost x3`
  - `engine1_block_fpr = 0.04%`
  - `end_to_end_known_attack_fnr = 13.21%`

解释：

- A7 已经修正了 `validation_high` 为纯 benign 的缺陷，也固化了双引擎评估语义。
- 但即使关闭全局 family balance，加权和不加权都无法把 `Known Attack FNR` 拉回 A6 水平。
- 这说明问题已经不是“评估定义不对”，而是当前训练目标、阈值搜索与统一 Engine1 的职责之间存在结构性冲突。

### 4.3 专项子模型不适合作为主防线替代

来自 `A8`：

- `engine1_block_fpr = 2.41%`
- `engine1_alert_fpr = 78.53%`
- `infilteration_alert_fnr = 14.33%`
- `bot_alert_rate = 45.29%`

解释：

- 该模型在 benign 告警面积和 `Bot` 外溢上比统一 `Engine1 A6` 更可控。
- 但它对 `Infilteration` 的召回明显差于统一 `Engine1 A6` 的已知攻击告警漏报水平。
- 因此它不适合直接替代统一 `Engine1` 成为主防线。

## 5. 路线裁决

### 5.1 统一 Engine1 单独达成原始主防线目标

结论：`No-Go`

原因：

- `A1-A6` 已完整覆盖“换模型、换验证集、换阈值语义、换加权策略”的主要变体。
- 最接近目标的 `A6` 仍未达到原始 `Known Attack FNR <= 3%`。
- 更贴近线上语义的 `A7` 反而显著恶化到 `13%~15%`。
- 当前没有证据表明继续在统一 `Engine1` 上做小修小补，能稳定跨越这个缺口。

执行要求：

- 不再把“统一 Engine1 单独过原始总指标”作为当前主要推进目标。

### 5.2 双引擎职责重构

结论：`Go`

定义：

- `Engine1`：高置信已知攻击拦截。
- `Engine2`：承接 `score < engine1_low_threshold` 的 routed 样本，以及必要的 suspect 区间补召回与异常判定。

原因：

- 这是目前唯一与已得证据一致的职责划分。
- `A6` 已证明 `Engine1` 可以做到非常低的 `block FPR`。
- 当前问题更像“谁来处理大面积边界样本”，而不是“Engine1 是否完全无效”。

### 5.3 Infilteration 专项子模型直接替代统一 Engine1

结论：`No-Go`

原因：

- 它没有比统一 `Engine1 A6` 提供更好的 `Infilteration` 召回。
- 它只能证明“专项模型在 routed/suspect 子空间可能有辅助价值”，不能证明“它更适合做全局主防线”。

### 5.4 Infilteration 专项子模型作为二级判定器

结论：`Conditional Go`

适用位置：

- 不替换统一 `Engine1`
- 只接 `Engine1 suspect/routed` 样本

进入下一步的条件：

- 必须以 `A6 unified Engine1` 为主基线
- 必须只评估 routed 链路上的净收益，不得重新混淆 `block` 与 `alert` 语义

已完成的推进结果：

- `A9` 已证明 routed 二级判定器存在净收益
- `A10` 已证明继续缩小到 `Engine2` 未命中的 routed 子集，收益不再明显增加

因此，当前该方向的下一步不再是继续改触发范围，而是改造专项子模型的训练策略与样本构造。

下一轮训练改造的最低验收标准：

- `end_to_end_known_attack_fnr` 相比 A6 至少改善 `0.5` 个百分点
- `engine1_block_fpr` 不得恶化
- `end_to_end_alert/suspect rate` 不得明显扩大
- 若无法同时满足以上条件，则该方向转为 `No-Go`

## 6. 当前建议的推进顺序

### 6.1 立即继续的事项

1. 保留 `A6` 作为当前统一 `Engine1` 的基线结果。
2. 保留 `A9` 作为 routed 二级判定器存在净收益的当前联动基线。
3. 下一步进入 routed 专项子模型训练改造，而不是继续修改联动触发逻辑。
4. 继续沿当前执行版指标衡量：
   - `engine1_block_fpr <= 5%`
   - `end_to_end_known_attack_fnr <= 5%`
   - `alert/suspect rate <= 40%`

### 6.2 立即停止的事项

1. 停止继续把统一 `Engine1` 当成单模型最终解来逼原始总指标。
2. 停止重复 A7 这类仅更换加权策略、但不改变职责边界的微调实验。
3. 停止把 `low_threshold` 下的告警面积继续等价为最终拦截误报。
4. 停止继续在 `A10` 方向上细化联动触发范围。

## 7. 关于“原始目标是否一开始就不可能完成”的判断

结论：

不是。

更准确的说法是：

- 原始目标在任务启动时具有探索价值，因此前期推进是合理的。
- 但到 `A6-A8` 这个阶段，已经可以确认原始目标对当前架构和模型职责设定过重，且误报语义定义不够清晰。
- 因此当前应把原始目标保留为结项对比基线，而不应继续把它作为唯一推进口径。

## 8. 阶段性决策结果

本阶段建议正式采纳以下决策：

- 原始单模型主防线目标：`No-Go`
- 双引擎职责重构：`Go`
- 统一 `Engine1 A6` 基线保留：`Go`
- `Infilteration` 专项子模型替代统一 `Engine1`：`No-Go`
- `Infilteration` 专项子模型接入 `Engine1 routed/suspect` 作为二级判定器：`Conditional Go`

当前执行主方向：

- `A6 Engine1 + 更强的 routed Infilteration 专项子模型`

这意味着 `UID: 2` 后续工作应转入“双引擎联动优化”，而不是继续停留在“统一 Engine1 单模型达标”的路径上。
