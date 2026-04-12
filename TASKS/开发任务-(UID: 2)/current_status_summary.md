# UID: 2 当前阶段总结

## 当前主方向

`A6 Engine1 + 更强的 routed Infilteration 专项子模型`

## 当前状态

`UID: 2` 已以当前成果结项：

- 统一主基线：`A6 Engine1`
- routed 专项子模型工作基线：`S3`
- 后续模型迭代方案另开新任务推进

## 已确认结论

- 特征补齐与特征门控已通过
- 统一 `Engine1` 单独达成原始主防线目标：`No-Go`
- `A6 Engine1` 适合作为当前高置信拦截基线保留
- `Infilteration` 专项子模型不适合作为统一 `Engine1` 替代品
- `Infilteration` 专项子模型作为 routed 二级判定器：`Conditional Go`

## 已失败或已停止的方向

- 无显式独立验证集的树模型重训
- 继续逼统一 `Engine1` 单独过原始总指标
- A7 口径下继续做统一 `Engine1` 微调
- 专项子模型直接替代统一 `Engine1`
- 继续缩小联动触发范围到 `Engine2` 未命中 routed 子集

## 当前技术判断

- 当前主要瓶颈不是联动触发逻辑
- 当前主要瓶颈是 routed 子空间内专项子模型的排序能力不足
- 因此下一步应优先改训练目标、样本构造和 hard negative / spillover negative 设计
- routed manifest 已生成，`S1` 朴素 routed 重训基线已完成，但 routed test OOT 泛化明显失效
- `S2 hard negative` 已完成方向验证，明显优于 `S1`
- `S3 spillover attack negative` 已完成，并优于 `S2 mixed_hard_negative`
- 当前 routed 专项子模型的最佳已知训练基线为：
  - `mixed_hard_negative + spillover attack negative`
- `S4` 首轮正类增强实验已完成：
  - `2x` 受限过采样略有收益信号，但带来额外告警面积恶化
  - `2x target_family_boost` 不优于 `S3`
- `S4` 轻量过采样对照已完成：
  - `1.25x` / `1.5x` 都比 `2x` 更温和
  - 但仍未超过 `S3`
- 因此当前 routed 专项子模型的最佳可保留工作基线仍是 `S3`
- 当前主要结论是：
  - routed `Infilteration` 正类增强值得继续小步试探
  - 但不能用当前这版 `S4` 直接替代 `S3`
  - 当前继续线性微调过采样倍率的收益预期已经较低

## 后续说明

1. 当前任务不再继续推进 `S4` 或其他同类微调实验
2. 若后续继续研究，应新开任务，优先分析 routed validation 阈值搜索、模型形式与校准方式
3. 当前任务的最终成果与失败边界，以 [plan.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/TASKS/开发任务-(UID:%202)/plan.md:1) 与 [phase_failure_reanalysis.md](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/TASKS/开发任务-(UID:%202)/phase_failure_reanalysis.md:1) 为准
