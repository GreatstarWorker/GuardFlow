# GuardFlow 前端开发任务清单

> 创建时间: 2026-04-05
> 预计总时长: 8-11 小时
> 技术栈: Vue 3 + Vite + TypeScript

## ⚠️ 执行规则

**每个 Phase 必须使用独立的子 Agent 执行**

详细规则请查看: `.claude/rules/frontend-development.md`

**执行方式**:
```
用户: "执行 Phase X"
Claude: 调用 Agent 工具，启动子 Agent 完成任务
```

## 任务执行说明

- 每个任务预计耗时 10-30 分钟
- 请按照依赖关系顺序执行
- 完成一个任务后，修改 `[ ]` 为 `[x]`
- 如果某个任务被跳过或需要修改，请在备注栏说明

---

## Phase 1: 项目初始化与基础结构 (预计 30-45 分钟)

### [x] 1.1 创建 package.json 文件
**描述**: 初始化 Vue 3 + Vite + TypeScript 项目依赖配置
**文件**: `web/package.json`
**预计耗时**: 10 分钟
**依赖**: 无
**验收标准**:
- [ ] 包含 vue@^3.4.0 依赖
- [ ] 包含 vite@^5.0.0 依赖
- [ ] 包含 typescript@^5.0.0 依赖
- [ ] 配置 dev、build、preview 脚本

**关键内容**:
```json
{
  "name": "guardflow-web",
  "version": "0.1.0",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "vue": "^3.4.0"
  },
  "devDependencies": {
    "@vitejs/plugin-vue": "^5.0.0",
    "typescript": "^5.0.0",
    "vite": "^5.0.0",
    "vue-tsc": "^2.0.0"
  }
}
```

---

### [x] 1.2 创建 Vite 配置文件
**描述**: 配置开发服务器代理到 Go 后端
**文件**: `web/vite.config.ts`
**预计耗时**: 15 分钟
**依赖**: 1.1
**验收标准**:
- [ ] 配置 Vue 插件
- [ ] 配置开发服务器代理 `/api` 到 `localhost:8080`
- [ ] 配置构建输出目录为 `dist`

**关键内容**:
```typescript
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    proxy: {
      '/api': {
        target: 'http://localhost:8080',
        changeOrigin: true
      }
    }
  }
})
```

---

### [x] 1.3 创建 TypeScript 配置文件
**描述**: 配置 TypeScript 编译选项
**文件**: `web/tsconfig.json`, `web/tsconfig.node.json`, `web/src/env.d.ts`
**预计耗时**: 10 分钟
**依赖**: 1.1
**验收标准**:
- [x] 配置 target 为 ES2020
- [x] 启用 strict 模式
- [x] 配置 Vue JSX 支持
- [x] 配置模块解析策略
**完成时间**: 2026-04-05
**备注**: 额外创建了 tsconfig.node.json 和 env.d.ts 文件

---

### [x] 1.4 更新 index.html
**描述**: 修改现有 index.html，添加 Vue 应用挂载点
**文件**: `web/index.html`
**预计耗时**: 5 分钟
**依赖**: 1.1
**验收标准**:
- [x] 添加 `<div id="app"></div>`
- [x] 添加 `<script type="module" src="/src/main.ts"></script>`
- [x] 保留原有的 meta 标签
**完成时间**: 2026-04-05
**备注**: 添加了中文语言、描述、主题色等增强 meta 标签

---

## Phase 2: 核心类型与 API 客户端 (预计 1.5-2 小时)

### [x] 2.1 创建类型定义文件
**描述**: 定义与后端 Go 结构体对应的 TypeScript 类型
**文件**: `web/src/types/index.ts`
**预计耗时**: 20 分钟
**依赖**: Phase 1 完成
**验收标准**:
- [x] 定义 DetectStatus 类型 (idle, running, paused)
- [x] 定义 InferResult 接口
- [x] 定义 Summary 接口
- [x] 定义 SummaryBucket 接口
- [x] 所有字段类型与后端 JSON 标签一致
**完成时间**: 2026-04-05
**备注**:
- 额外添加了 ApiResponse、SSEMessage 等辅助类型
- 添加了组件 Props 类型定义
- 包含完整的 JSDoc 注释

**参考后端结构**:
```go
type InferResult struct {
    ID         string    `json:"id"`
    Timestamp  time.Time `json:"ts"`
    SrcIP      string    `json:"src_ip"`
    DstIP      string    `json:"dst_ip"`
    AttackType string    `json:"attack_type"`
    IsAttack   bool      `json:"is_attack"`
    Score      float64   `json:"score"`
}
```

---

### [x] 2.2 创建 REST API 客户端 - 基础结构
**描述**: 创建 API 客户端文件和错误处理函数
**文件**: `web/src/api/client.ts`
**预计耗时**: 15 分钟
**依赖**: 2.1
**验收标准**:
- [x] 定义 API_BASE 常量为 '/api/detect'
- [x] 定义 ApiResponse<T> 泛型接口（从 types 导入）
- [x] 实现 handleResponse<T> 错误处理函数
- [x] 处理 HTTP 错误状态码
**完成时间**: 2026-04-05
**备注**:
- 额外实现了 APIError 错误类
- 添加了 fetchWithTimeout 支持请求超时
- 添加了 buildURL 工具函数
- 包含完整的 JSDoc 注释和使用示例

---

### [x] 2.3 实现控制类 API 函数
**描述**: 实现 start, pause, stop 三个控制函数
**文件**: `web/src/api/client.ts` (追加内容)
**预计耗时**: 20 分钟
**依赖**: 2.2
**验收标准**:
- [x] start() 发送 POST 请求到 /api/detect/start
- [x] pause() 发送 POST 请求到 /api/detect/pause
- [x] stop() 发送 POST 请求到 /api/detect/stop
- [x] 所有函数返回 Promise<StatusResponse>
- [x] 正确处理网络错误和服务器错误
**完成时间**: 2026-04-05
**备注**:
- 每个函数都有完整的 JSDoc 注释
- 包含使用示例和错误处理示例
- 标注了后端对应的接口和处理函数
- 说明了状态转换逻辑

---

### [x] 2.4 实现查询类 API 函数
**描述**: 实现 getStatus 和 getSummary 函数
**文件**: `web/src/api/client.ts` (追加内容)
**预计耗时**: 15 分钟
**依赖**: 2.2
**验收标准**:
- [x] getStatus() 发送 GET 请求到 /api/detect/status
- [x] getSummary() 发送 GET 请求到 /api/detect/summary
- [x] 返回正确的类型化数据
**完成时间**: 2026-04-05
**备注**:
- 添加了 SummaryResponse 类型别名
- 包含完整的使用示例
- 标注了后端对应的接口和处理函数

---

### [x] 2.5 创建 SSE 组合式函数 - 基础结构
**描述**: 创建 SSE 连接的基础结构和响应式状态
**文件**: `web/src/composables/useDetectStream.ts`
**预计耗时**: 20 分钟
**依赖**: 2.1
**验收标准**:
- [x] 定义 ref 状态: status, summary, error, connected
- [x] 定义 EventSource 变量
- [x] 实现 connect() 函数创建 EventSource
- [x] 实现 disconnect() 函数关闭连接
**完成时间**: 2026-04-05
**备注**: 使用 ref 和 Ref 泛型提供类型安全

---

### [x] 2.6 实现 SSE 消息处理和错误恢复
**描述**: 处理 SSE 消息更新和断线重连逻辑
**文件**: `web/src/composables/useDetectStream.ts` (追加内容)
**预计耗时**: 25 分钟
**依赖**: 2.5
**验收标准**:
- [x] onmessage 处理器解析 JSON 数据
- [x] 更新 status 和 summary 响应式状态
- [x] onerror 处理器设置 connected 为 false
- [x] 实现 3 秒自动重连逻辑
- [x] 重连后调用 getSummary() 获取最新状态
- [x] 使用 onMounted 和 onUnmounted 管理生命周期
**完成时间**: 2026-04-05
**备注**: 重连采用两层策略 - 先获取最新状态再重建 SSE 连接

---

## Phase 3: UI 组件开发 (预计 3-4 小时)

### [x] 3.1 创建控制面板组件 - 基础结构
**描述**: 创建控制面板的模板和基础逻辑
**文件**: `web/src/components/ControlPanel.vue`
**预计耗时**: 20 分钟
**依赖**: Phase 2 完成
**验收标准**:
- [x] 定义 props: status (当前检测状态)
- [x] 定义 emits: start, pause, stop
- [x] 创建三个按钮元素
- [x] 添加基本的 CSS 样式
**完成时间**: 2026-04-05
**备注**: 代码已实现，此前 TASKS 未标记

---

### [x] 3.2 实现控制面板按钮状态逻辑
**描述**: 根据状态禁用/启用不同按钮
**文件**: `web/src/components/ControlPanel.vue` (完善)
**预计耗时**: 20 分钟
**依赖**: 3.1
**验收标准**:
- [x] idle 状态：仅开始按钮启用
- [x] running 状态：暂停、停止按钮启用
- [x] paused 状态：继续、停止按钮启用
- [x] 使用计算属性实现按钮禁用逻辑
- [x] 按钮点击触发对应的 emit
**完成时间**: 2026-04-05
**备注**: 代码已实现，此前 TASKS 未标记

---

### [x] 3.3 创建统计概览组件
**描述**: 展示总流量数和异常流量数
**文件**: `web/src/components/StatsOverview.vue`
**预计耗时**: 25 分钟
**依赖**: 2.1
**验收标准**:
- [x] 定义 props: total, anomaly
- [x] 使用大字号展示两个数字
- [x] 计算并展示异常比例百分比
- [x] 添加图标或颜色区分正常/异常
- [x] 响应式布局
**完成时间**: 2026-04-05
**备注**: 代码已实现，此前 TASKS 未标记

---

### [x] 3.4 创建最近记录列表组件
**描述**: 展示最近 5 条异常记录的详细信息
**文件**: `web/src/components/RecentRecordList.vue`
**预计耗时**: 30 分钟
**依赖**: 2.1
**验收标准**:
- [x] 定义 props: records (InferResult 数组)
- [x] 使用表格或列表展示记录
- [x] 显示字段: 时间、源IP、目标IP、分数、攻击类型
- [x] 时间格式化为本地时间
- [x] 分数用颜色标识风险等级（高/中/低）
- [x] 空状态提示
**完成时间**: 2026-04-05
**备注**: 代码已实现，此前 TASKS 未标记

---

### [x] 3.5 创建异常类型卡片组件
**描述**: 单个异常类型的展示卡片
**文件**: `web/src/components/AttackTypeCard.vue`
**预计耗时**: 25 分钟
**依赖**: 3.4
**验收标准**:
- [x] 定义 props: attackType (类型名称), bucket (SummaryBucket)
- [x] 展示攻击类型名称作为标题
- [x] 展示该类型总计数
- [x] 嵌入 RecentRecordList 组件展示最近记录
- [x] 卡片样式美观，有边框和阴影
- [x] 悬停效果
**完成时间**: 2026-04-05
**备注**: 代码已实现，此前 TASKS 未标记

---

### [x] 3.6 创建根组件 - 基础结构
**描述**: 创建 App.vue 的基础结构
**文件**: `web/src/App.vue`
**预计耗时**: 15 分钟
**依赖**: 3.2, 3.3, 3.5
**验收标准**:
- [x] 导入所有子组件
- [x] 调用 useDetectStream() 获取状态
- [x] 布局分为：顶部标题、控制面板、统计概览、异常类型卡片网格
**完成时间**: 2026-04-05
**备注**: 与 3.7 合并实现

---

### [x] 3.7 实现根组件数据流
**描述**: 连接 SSE 数据和子组件
**文件**: `web/src/App.vue` (完善)
**预计耗时**: 25 分钟
**依赖**: 3.6
**验收标准**:
- [x] 将 status 传递给 ControlPanel
- [x] 将 total, anomaly 传递给 StatsOverview
- [x] 使用 v-for 遍历 byType，渲染多个 AttackTypeCard
- [x] 实现控制面板的事件处理函数（调用 API 客户端）
- [x] 操作后刷新状态（SSE 自动推送更新）
**完成时间**: 2026-04-05
**备注**: 与 3.6 合并实现，包含连接状态指示器、错误提示、响应式布局

---

## Phase 4: 样式与完善 (预计 1.5-2 小时)

### [x] 4.1 创建全局样式文件
**描述**: 定义 CSS 变量和全局样式
**文件**: `web/src/style.css`
**预计耗时**: 25 分钟
**依赖**: Phase 3 完成
**完成时间**: 2026-04-05
**备注**: 文件已存在且满足所有验收标准。额外定义了圆角、阴影、过渡动画、容器最大宽度、脉冲动画等变量。
**验收标准**:
- [x] 定义颜色变量（主色、成功色、警告色、危险色）
- [x] 定义字体变量（字体族、字号）
- [x] 定义间距变量
- [x] 全局重置样式
- [x] body 样式：字体、背景色

---

### [x] 4.2 添加响应式布局样式
**描述**: 实现移动端适配
**文件**: `web/src/style.css` (追加), 各组件 scoped 样式
**预计耗时**: 20 分钟
**依赖**: 4.1
**完成时间**: 2026-04-05
**备注**: 响应式布局已在各组件的 scoped 样式中实现。App.vue 使用 CSS Grid 实现 3→2→1 列响应式布局，StatsOverview.vue 实现 4→2→1 列。无需在 style.css 中追加额外样式。
**验收标准**:
- [x] 桌面端：异常类型卡片 3 列网格布局
- [x] 平板端：2 列布局
- [x] 移动端：单列布局
- [x] 使用 CSS Grid 或 Flexbox

---

### [x] 4.3 创建应用入口文件
**描述**: 创建 main.ts 挂载 Vue 应用
**文件**: `web/src/main.ts`
**预计耗时**: 10 分钟
**依赖**: 4.1, 3.7
**完成时间**: 2026-04-06
**备注**: TDD 验证通过，文件已存在且满足全部验收标准。
**验收标准**:
- [x] 导入 createApp
- [x] 导入 App 组件
- [x] 导入全局样式
- [x] 创建应用实例并挂载到 #app

---

### [x] 4.4 安装依赖并测试开发环境
**描述**: 运行 npm install 并启动开发服务器
**命令**:
```bash
cd web
npm install
npm run dev
```
**预计耗时**: 15 分钟
**依赖**: 4.3
**完成时间**: 2026-04-06
**备注**: npm install 安装 46 个包，有 2 个中等级别漏洞（非阻塞）。Vite v5.4.21 在 687ms 内启动，curl 验证页面正常响应，HTML 结构正确（包含 div#app 和 main.ts 入口）。
**验收标准**:
- [x] 依赖安装成功无错误
- [x] 开发服务器启动在 http://localhost:5173
- [x] 浏览器访问能看到页面（即使无数据）
- [x] 控制台无报错

---

### [ ] 4.5 测试完整功能流程
**描述**: 启动后端服务，测试前端完整交互
**预计耗时**: 30 分钟
**依赖**: 4.4
**验收标准**:
- [ ] 启动 Go 后端服务 (sudo -E go run cmd/server/main.go)
- [ ] 访问前端页面 http://localhost:5173
- [ ] SSE 连接成功，显示初始状态
- [ ] 点击开始按钮，状态变为 running
- [ ] 统计数据实时更新
- [ ] 异常类型卡片动态出现
- [ ] 点击暂停按钮，状态变为 paused
- [ ] 点击停止按钮，状态变为 idle
- [ ] 检查 result/result.log 文件已生成

---

### [ ] 4.6 优化与错误处理
**描述**: 添加错误提示和边界情况处理
**文件**: 各组件文件
**预计耗时**: 25 分钟
**依赖**: 4.5
**验收标准**:
- [ ] API 调用失败时显示错误提示
- [ ] SSE 断开时显示连接状态
- [ ] 空数据状态友好提示
- [ ] 按钮 loading 状态
- [ ] 网络错误重试机制

---

## 可选任务 (非必需)

### [ ] 5.1 添加状态持久化
**描述**: 使用 localStorage 保存用户偏好
**预计耗时**: 20 分钟
**验收标准**:
- [ ] 刷新页面后保持上次的检测状态
- [ ] 保存用户设置（如是否显示异常比例）

---

### [ ] 5.2 添加图表可视化
**描述**: 使用 Chart.js 展示流量趋势
**预计耗时**: 45 分钟
**验收标准**:
- [ ] 安装 chart.js 和 vue-chartjs
- [ ] 创建折线图展示流量趋势
- [ ] 创建饼图展示异常类型分布

---

### [ ] 5.3 构建生产版本
**描述**: 构建并部署到 Go 静态文件服务
**预计耗时**: 20 分钟
**验收标准**:
- [ ] 运行 npm run build
- [ ] 检查 dist/ 目录生成正确
- [ ] 配置 Go 服务器提供静态文件
- [ ] 测试生产环境访问

---

## 任务依赖关系图

```
Phase 1 (项目初始化)
├─ 1.1 package.json
├─ 1.2 vite.config.ts (依赖 1.1)
├─ 1.3 tsconfig.json (依赖 1.1)
└─ 1.4 index.html (依赖 1.1)

Phase 2 (核心类型与 API)
├─ 2.1 类型定义 (依赖 Phase 1)
├─ 2.2 API 客户端基础 (依赖 2.1)
├─ 2.3 控制 API (依赖 2.2)
├─ 2.4 查询 API (依赖 2.2)
├─ 2.5 SSE 基础 (依赖 2.1)
└─ 2.6 SSE 完整实现 (依赖 2.5)

Phase 3 (UI 组件)
├─ 3.1 控制面板基础 (依赖 Phase 2)
├─ 3.2 控制面板逻辑 (依赖 3.1)
├─ 3.3 统计概览 (依赖 2.1)
├─ 3.4 最近记录列表 (依赖 2.1)
├─ 3.5 异常类型卡片 (依赖 3.4)
├─ 3.6 根组件基础 (依赖 3.2, 3.3, 3.5)
└─ 3.7 根组件数据流 (依赖 3.6)

Phase 4 (样式与完善)
├─ 4.1 全局样式 (依赖 Phase 3)
├─ 4.2 响应式布局 (依赖 4.1)
├─ 4.3 应用入口 (依赖 4.1, 3.7)
├─ 4.4 测试开发环境 (依赖 4.3)
├─ 4.5 功能测试 (依赖 4.4)
└─ 4.6 优化错误处理 (依赖 4.5)
```

---

## 备注

- 建议按照 Phase 顺序执行
- 同一 Phase 内的某些任务可以并行执行（如 1.2、1.3、1.4）
- 每完成一个任务，请告知我任务 ID，我会为你执行该任务
- 如遇问题可在备注栏记录

**任务执行记录**:
- [在此记录已完成的任务ID和遇到的问题]