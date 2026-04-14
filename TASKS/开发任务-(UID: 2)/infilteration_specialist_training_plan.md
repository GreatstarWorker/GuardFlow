# UID: 2 Infilteration 专项子模型训练策略改造方案

## 1. 文档目的

本方案用于指导 `UID: 2` 后续对 `Infilteration` 专项子模型的训练侧改造。

目标不是继续修改联动触发逻辑，而是直接提升专项子模型在 `Engine1 routed/suspect` 子空间内的排序能力，验证它是否能成为稳定的二级判定器。

## 2. 当前问题定义

基于 [phase3_1_attempt_log.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/TASKS/开发任务-(UID:%202)/phase3_1_attempt_log.md:1) 中的 `A8-A10`，当前结论已经足够明确：

- `Infilteration` 专项子模型作为独立主防线：`No-Go`
- `Infilteration` 专项子模型作为 routed 二级判定器：`Conditional Go`
- 继续收窄触发范围到 `Engine2` 未命中的 routed 子集：收益不明显

这说明当前主要瓶颈已经不是“子模型触发得太宽”，而是“子模型本身在 routed 子空间里排不动样本”。

## 3. 设计目标

专项子模型后续训练要从“全量 `Benign vs Infilteration` 二分类器”改成“面向 routed 子空间的专项排序器”。

验收目标分三层：

1. 模型级目标
   - 提升 routed 子空间内 `Benign vs Infilteration` 的排序能力
   - 优先关注 routed 子集上的 `roc_auc`、`average_precision`

2. 联动级目标
   - 在 `A6 Engine1` 基线下，进一步降低 `end_to_end_known_attack_fnr`
   - 保持 `engine1_block_fpr` 不变

3. 成本级目标
   - 尽量降低 benign 额外告警面积
   - 尽量控制 `Bot` 外溢

## 4. 当前训练方案为什么不够

### 4.1 训练样本空间错位

当前专项子模型仍然使用：

- 正类：`Infilteration`
- 负类：全局 `Benign`

问题在于上线时它并不处理全局流量，而只处理 `Engine1 routed` 子空间。  
也就是说，训练分布和实际推理分布不一致。

### 4.2 负样本过于容易

当前负样本中有大量“Engine1 一眼就能放行”的 easy benign。

这些样本会让专项子模型学到过多低价值边界，不能有效区分真正困难的：

- routed benign
- routed bot-like benign
- Engine2 未命中的边界样本

### 4.3 优化目标过于粗糙

当前阈值搜索只是在 routed 子集上约束 benign 额外告警率，但训练损失本身并没有明确强调：

- routed 区域内的 hard negative
- `Infilteration` 的 recall
- `Bot` 的外溢成本

## 5. 新训练策略

### 5.1 训练目标改造

专项子模型从现在开始应改为：

`Engine1 routed 子空间下的 Infilteration 专项重排模型`

具体定义：

- 正类：`Engine1 routed` 中的 `Infilteration`
- 负类：`Engine1 routed` 中的 `Benign`
- 辅助负类：`Engine1 routed` 中的 `Bot`

解释：

- `Bot` 不作为主负类标签单独分类
- 但要作为 hard negative 纳入训练或验证，用于抑制外溢

### 5.2 样本构造改造

建议把专项子模型训练样本拆成三层：

1. `core_positive`
   - `Engine1 routed` 的 `Infilteration`
   - 这是最重要的正样本

2. `hard_negative`
   - `Engine1 routed` 的 `Benign`
   - 尤其是靠近专项阈值、被误告警风险高的 benign

3. `spillover_negative`
   - `Engine1 routed` 的 `Bot`
   - 用于抑制专项子模型把其他攻击族当成 `Infilteration` 告警

样本优先级建议：

- `hard_negative` 权重大于 easy benign
- `spillover_negative` 权重低于 `hard_negative`，但不能缺失
- `core_positive` 权重最高

### 5.3 训练数据生成方式

建议新增一份 routed 专项训练清单，由 `A6 bundle` 回放生成：

1. 用 `A6 Engine1` 跑训练集和验证集
2. 仅保留 `score < engine1_low_threshold` 的 routed 样本
3. 在 routed 样本上按标签拆出：
   - `Benign`
   - `Infilteration`
   - `Bot`
4. 生成专项训练 manifest，作为后续专项子模型唯一训练输入

这一步比继续改模型更重要。因为如果 routed 子集不先固化，后面的训练对照都不干净。

## 6. 建议实验路线

### 6.1 S1：Routed 子空间重训基线

目标：

- 不改模型类型
- 只把训练数据改成 routed 子空间样本

做法：

- 保持 `xgboost`
- 使用 routed `Benign + Infilteration`
- 阈值仍在 routed validation 上搜索

验收：

- routed validation 上 `roc_auc` 是否优于当前专项模型
- 联动后 `known_attack_fnr_improvement` 是否超过 `A9`

### 6.2 S2：Hard Negative 增强

目标：

- 强化 routed benign 中最难分的一部分

做法：

- 在 routed benign 内做 top-k hard negative 采样
- 可按以下规则取样：
  - 最接近专项阈值的 benign
  - 被当前专项模型高分误报的 benign

验收：

- benign 额外告警面积是否下降
- `known_attack_fnr_improvement` 不得明显回退

### 6.3 S3：Bot Spillover 抑制

目标：

- 专门压 `Bot` 外溢

做法：

- 在训练或验证中加入 routed `Bot` 作为 spillover negative
- 对 routed `Bot` 误告警施加额外惩罚

验收：

- `routed_specialist_bot_alert_rate` 低于 `A9`
- benign 增量和已知攻击收益至少持平

### 6.4 S4：受限加权实验

目标：

- 避免重演 `A7 family_balance` 的全局失控

做法：

- 仅对 routed `Infilteration` 正类做受限加权
- 不做全局 family balance
- 不扩大到统一 Engine1 主模型

建议权重范围：

- `1.5x`
- `2.0x`
- `3.0x`

验收：

- 只接受在 routed validation 上排序能力真实变好的版本

## 7. 不建议继续的路线

以下路线不建议再继续投入：

1. 继续收窄联动触发范围
   - `A10` 已证明收益不明显

2. 继续用全量 `Benign vs Infilteration` 训练专项子模型
   - 训练分布与实际 routed 子空间不一致

3. 把专项子模型直接推成主防线
   - `A8` 已证伪

4. 对统一 Engine1 和专项子模型同时大改
   - 这会丢失归因能力

## 8. 推荐实施顺序

建议按以下顺序推进：

1. 先做 routed 子空间样本固化
2. 再做 `S1` routed 重训基线
3. 然后做 `S2` hard negative 增强
4. 最后才做 `S3/S4`

原因：

- 先把样本空间对齐，才能判断模型训练策略是否真的有效
- 如果连 `S1` 都没有明显改善，后续复杂策略大概率也不会有高收益

## 9. 成功标准

专项子模型训练策略改造若要被视为成功，至少需要满足：

- 相比 `A9`，`known_attack_fnr_improvement` 继续提高
- benign `alert_fpr_delta` 不高于 `A9`
- `Bot` 外溢优于或不差于 `A9`

若做不到这三点，则应接受当前结论：

- routed 二级判定器方向成立
- 但在 `UID: 2` 当前范围内，专项子模型已经接近收益上限

## 10. 下一步落点

如果按本方案继续实现，下一步应先补一项基础能力：

- 生成 routed 专项训练 manifest 的脚本

完成这一步后，再进入 `S1` 的首轮真实实验。
