# GuardFlow 前端开发执行规则

> **目的**: 避免上下文窗口耗尽,确保前端开发任务顺利完成

## 核心原则

**每个 Phase 必须使用独立的子 Agent 执行**

### 执行流程

1. **用户指定任务**: "执行 Phase X"
2. **主 Agent 调用子 Agent**: 使用 Agent 工具启动 `general-purpose` 子代理
3. **子 Agent 完成任务**: 独立上下文窗口中执行所有步骤
4. **返回结果**: 子 Agent 完成后返回主对话

---

## Phase 执行指南

### Phase 1: 项目初始化（已完成 ✅）

```bash
# 无需执行，已在上一次对话中完成
# 文件状态：
# - web/package.json
# - web/vite.config.ts
# - web/tsconfig.json
# - web/index.html
```

### Phase 2: 核心类型与 API 客户端（部分完成）

**已完成的任务**:
- ✅ 2.1 类型定义
- ✅ 2.2 API 客户端基础结构
- ✅ 2.3 控制类 API 函数
- ✅ 2.4 查询类 API 函数

**待执行的任务**:
```bash
# 调用子 Agent 执行 Phase 2.5-2.6
Agent(
  subagent_type: "general-purpose",
  description: "Phase 2.5-2.6: SSE 组合式函数",
  prompt: """
完成 GuardFlow 前端 Phase 2.5-2.6 任务：

## 任务清单
- Phase 2.5: 创建 SSE 组合式函数基础结构
- Phase 2.6: 实现 SSE 消息处理和错误恢复

## 参考资料
- 任务详情: TASKS.md
- 类型定义: web/src/types/index.ts
- API 客户端: web/src/api/client.ts

## 要求
1. 参考 TASKS.md 的验收标准
2. 创建 web/src/composables/useDetectStream.ts
3. 实现响应式状态管理
4. 实现断线重连逻辑
5. 更新 TASKS.md 标记任务完成
6. 输出简洁，避免重复已读文件内容
"""
)
```

### Phase 3: UI 组件开发

```bash
Agent(
  subagent_type: "general-purpose",
  description: "Phase 3: UI 组件开发",
  prompt: """
完成 GuardFlow 前端 Phase 3 所有任务：

## 任务清单（参考 TASKS.md）
- 3.1 创建控制面板组件 - 基础结构
- 3.2 实现控制面板按钮状态逻辑
- 3.3 创建统计概览组件
- 3.4 创建最近记录列表组件
- 3.5 创建异常类型卡片组件
- 3.6 创建根组件 - 基础结构
- 3.7 实现根组件数据流

## 参考资料
- TASKS.md (详细验收标准)
- web/src/types/index.ts (类型定义)
- web/src/api/client.ts (API 函数)
- web/src/composables/useDetectStream.ts (SSE 组合式函数)

## 要求
1. 按顺序执行每个任务
2. 参考 TASKS.md 的验收标准
3. 创建 5 个 .vue 组件文件
4. 完成后更新 TASKS.md
5. 输出简洁，避免重复代码片段
"""
)
```

### Phase 4: 样式与完善

```bash
Agent(
  subagent_type: "general-purpose",
  description: "Phase 4: 样式与完善",
  prompt: """
完成 GuardFlow 前端 Phase 4 所有任务：

## 任务清单（参考 TASKS.md）
- 4.1 创建全局样式文件
- 4.2 添加响应式布局样式
- 4.3 创建应用入口文件
- 4.4 安装依赖并测试开发环境
- 4.5 测试完整功能流程
- 4.6 优化与错误处理

## 参考资料
- TASKS.md
- Phase 3 创建的所有组件

## 要求
1. 创建 web/src/style.css
2. 创建 web/src/main.ts
3. 运行 npm install 和 npm run dev
4. 测试与后端的集成
5. 更新 TASKS.md
"""
)
```

---

## 子 Agent 执行规范

### Prompt 模板

```
完成 GuardFlow 前端 Phase X 任务：

## 任务清单
[列出 TASKS.md 中的具体任务]

## 参考资料
- TASKS.md
- [相关文件路径]

## 要求
1. 按顺序执行任务
2. 参考验收标准
3. 创建/修改文件
4. 更新 TASKS.md
5. 输出简洁，避免重复
```

### 避免的错误模式

❌ **错误**: 在主对话中直接生成大量代码
✅ **正确**: 调用子 Agent，独立上下文执行

❌ **错误**: 重复读取已读文件
✅ **正确**: 子 Agent 按需读取，避免冗余

❌ **错误**: 输出完整的文件内容
✅ **正确**: 简洁总结关键实现

---

## 任务跟踪规范

### TASKS.md 更新规则

1. **开始任务前**: 将 `[ ]` 改为 `[x]`
2. **完成任务后**: 添加完成时间和备注
3. **示例**:
```markdown
### [x] 2.5 创建 SSE 组合式函数
**完成时间**: 2026-04-05
**备注**: 实现了自动重连和心跳检测
```

---

## 紧急情况处理

### 如果仍然超限

1. **拆分 Phase**: 将一个 Phase 拆分为多个子任务
2. **增量执行**: 每次只执行 2-3 个具体任务
3. **重启对话**: 使用 TASKS.md 恢复进度

### 示例：拆分 Phase 3

```bash
# 执行 Phase 3.1-3.3
Agent(prompt: "完成 Phase 3.1-3.3: 控制面板和统计概览")

# 执行 Phase 3.4-3.7
Agent(prompt: "完成 Phase 3.4-3.7: 记录列表和根组件")
```

---

## 成功标准

- ✅ 每个 Phase 独立执行，互不干扰
- ✅ 上下文窗口不会耗尽
- ✅ TASKS.md 实时更新进度
- ✅ 最终完成所有前端开发任务