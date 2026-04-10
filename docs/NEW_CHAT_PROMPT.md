# 新对话启动提示

> 复制以下内容到新对话的第一条消息

---

## 启动提示（请复制）

```
我正在开发 GuardFlow 前端界面，需要继续之前的工作。

## 当前进度
查看 docs/FRONTEND_PROGRESS.md 了解已完成的工作。

## 任务清单
查看 TASKS.md 了解待完成的任务（Phase 2.5-4）。

## 执行规则
查看 .claude/rules/frontend-development.md 了解如何使用子 Agent 执行各个 Phase。

## 开始任务
请从 Phase 2.5 开始执行（创建 SSE 组合式函数）。
```

---

## 预期行为

Claude 将：
1. 读取 `docs/FRONTEND_PROGRESS.md` 了解已完成的工作
2. 读取 `TASKS.md` 了解待执行的任务
3. 读取 `.claude/rules/frontend-development.md` 了解执行规则
4. 调用子 Agent 执行 Phase 2.5

---

## 注意事项

**重要**: 每次只执行一个 Phase！

正确示例:
```
用户: 执行 Phase 2.5
Claude: [调用子 Agent 完成 Phase 2.5]
Claude: Phase 2.5 已完成。是否继续 Phase 2.6？
用户: 执行 Phase 2.6
```

错误示例:
```
用户: 完成所有剩余任务  ❌
# 这可能导致上下文再次耗尽
```