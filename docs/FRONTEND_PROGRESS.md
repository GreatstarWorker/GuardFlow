# GuardFlow 前端开发进度总结

> 最后更新: 2026-04-06

## 当前状态

**已完成**: Phase 1 + Phase 2 + Phase 3 + Phase 4.1 + Phase 4.2 + Phase 4.3
**待执行**: Phase 4.4 ~ 4.6

> 注: Phase 4.2 的响应式布局已在 App.vue 的 scoped 样式中实现，无需在 style.css 中追加额外样式。Phase 4.3 已创建 `web/src/main.ts` 应用入口文件。

---

## 已完成的工作

### Phase 1: 项目初始化 ✅

**创建的文件**:
- `web/package.json` - 依赖配置（Vue 3 + Vite + TypeScript）
- `web/vite.config.ts` - Vite 配置（开发服务器代理）
- `web/tsconfig.json` - TypeScript 配置
- `web/tsconfig.node.json` - Node 环境 TS 配置
- `web/src/env.d.ts` - Vue 类型声明
- `web/index.html` - 入口 HTML

**关键配置**:
- 开发服务器: `http://localhost:5173`
- API 代理: `/api/*` → `http://localhost:8080`
- 路径别名: `@` → `src/`

---

### Phase 2: 核心类型与 API 客户端 ✅

**已完成的文件**:

1. **`web/src/types/index.ts`** - TypeScript 类型定义
   - DetectStatus (idle, running, paused)
   - InferResult (推理结果)
   - Summary / SummaryBucket (统计摘要)
   - StatusResponse / SummaryResponse (API 响应)

2. **`web/src/api/client.ts`** - REST API 客户端
   - APIError 错误类
   - handleResponse<T>() 响应处理
   - fetchWithTimeout() 超时控制
   - start() / pause() / stop() - 控制函数
   - getStatus() / getSummary() - 查询函数

3. **`web/src/composables/useDetectStream.ts`** - SSE 组合式函数
   - 响应式状态 (status, summary, error, connected)
   - EventSource 连接管理
   - JSON 消息解析
   - 3 秒自动重连
   - onMounted/onUnmounted 生命周期管理

**API 映射**:
```
前端函数              后端接口
─────────────────────────────────────
start()          → POST /api/detect/start
pause()          → POST /api/detect/pause
stop()           → POST /api/detect/stop
getStatus()      → GET  /api/detect/status
getSummary()     → GET  /api/detect/summary
connect()        → SSE  /api/detect/stream
```

---

### Phase 3: UI 组件开发 ✅

**已完成的文件**:

1. **`web/src/components/ControlPanel.vue`** - 控制面板
   - 开始/暂停/停止三个按钮
   - 根据 status 计算属性禁用/启用按钮
   - idle → 仅开始可用，running → 暂停+停止，paused → 继续+停止

2. **`web/src/components/StatsOverview.vue`** - 统计概览
   - 大字号展示总流量和异常数
   - 异常比例百分比计算
   - 颜色区分正常/异常
   - 响应式布局 (4→2→1 列)

3. **`web/src/components/RecentRecordList.vue`** - 最近记录列表
   - 表格展示时间/源IP/目标IP/分数/攻击类型
   - 时间本地化格式化
   - 分数颜色标识风险等级
   - 空状态提示

4. **`web/src/components/AttackTypeCard.vue`** - 异常类型卡片
   - attackType 标题 + count 计数
   - 嵌入 RecentRecordList 组件
   - 卡片边框/阴影/悬停效果
   - 严重等级颜色

5. **`web/src/App.vue`** - 根组件
   - 导入所有子组件
   - 调用 useDetectStream() 获取响应式状态
   - status → ControlPanel, total/anomaly → StatsOverview
   - v-for byType → AttackTypeCard
   - 控制事件调用 API 客户端

---

## 待完成的工作

### Phase 4: 样式与完善

**已完成**:
- 4.1 全局样式文件 (`web/src/style.css`) — CSS 变量 + 全局重置，额外定义了圆角、阴影、过渡、容器宽度、脉冲动画等变量

**待完成**:
- 4.2 响应式布局样式（各组件内已有 scoped 媒体查询，大部分已实现）
- 4.3 应用入口文件 (`web/src/main.ts`)
- 4.4 安装依赖并测试开发环境
- 4.5 测试完整功能流程
- 4.6 优化与错误处理

**需要创建**:
- `web/src/main.ts` - 应用入口

**需要执行**:
- `npm install`
- `npm run dev`
- 功能测试
- 优化与错误处理

**注意**: 各组件内已有 scoped 媒体查询，Phase 4.2 的响应式布局大部分已实现。

---

## 文件导航

```
web/
├── src/
│   ├── types/index.ts                ✅ 类型定义
│   ├── api/client.ts               ✅ API 客户端
│   ├── composables/
│   │   └── useDetectStream.ts     ✅ SSE 组合式函数
│   ├── components/
│   │   ├── ControlPanel.vue        ✅ 控制面板
│   │   ├── StatsOverview.vue       ✅ 统计概览
│   │   ├── RecentRecordList.vue   ✅ 最近记录
│   │   └── AttackTypeCard.vue     ✅ 异常卡片
│   ├── App.vue                     ✅ 根组件
│   ├── style.css                   ✅ 全局样式
│   └── main.ts                     ⬜ 待创建
├── package.json                    ✅
├── vite.config.ts                  ✅
└── tsconfig.json                   ✅
```

---

## 快速恢复指南

### 新对话中继续开发

```
用户提示:
"继续 GuardFlow 前端开发。
查看 TASKS.md 了解任务清单。
查看 .claude/rules/frontend-development.md 了解执行规则。
从 Phase 4 开始执行。"
```

---

## 技术要点

### 后端 API 基础路径

- 开发环境: `http://localhost:8080/api/detect/*`
- 前端代理: `/api/detect/*` (通过 Vite proxy)

### SSE 端点

- URL: `/api/detect/stream`
- 格式: Server-Sent Events
- 消息: `{ status, summary }`

### 后端服务启动

```bash
# 启动 Go 后端
sudo -E go run cmd/server/main.go

# 或使用 start.sh
./start.sh
```

---

## 验收标准

参考 `TASKS.md` 中每个任务的验收标准。
