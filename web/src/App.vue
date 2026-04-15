<script setup lang="ts">
/**
 * GuardFlow 根组件
 *
 * 组合所有子组件，实现数据流和事件处理：
 * - 连接 SSE 流获取实时状态和统计数据
 * - 将状态分发给控制面板和统计组件
 * - 处理控制面板事件，调用后端 API
 */

import { computed } from 'vue'
import { useDetectStream } from '@/composables/useDetectStream'
import { start, pause, stop } from '@/api/client'
import ControlPanel from '@/components/ControlPanel.vue'
import StatsOverview from '@/components/StatsOverview.vue'
import AttackTypeCard from '@/components/AttackTypeCard.vue'
import type { InferResult, SummaryBucket } from '@/types'
import {
  getAttackTypeColorClass,
  getAttackTypeFamily,
  normalizeAttackType
} from '@/utils/taxonomy'

const { status, summary, connected, error } = useDetectStream()

interface GroupedAttackBucket {
  key: string
  attackType: string
  family: string
  colorClass: string
  bucket: SummaryBucket
}

/**
 * 按 taxonomy family 聚合异常类型桶。
 */
function groupBucketsByFamily(byType: Record<string, SummaryBucket>): GroupedAttackBucket[] {
  const grouped = new Map<string, GroupedAttackBucket>()

  for (const [attackType, bucket] of Object.entries(byType)) {
    const canonicalType = normalizeAttackType(attackType)
    const family = getAttackTypeFamily(canonicalType)
    const existing = grouped.get(family)
    const recent = existing ? [...existing.bucket.recent, ...bucket.recent] : [...bucket.recent]
    recent.sort((a: InferResult, b: InferResult) => {
      const aTime = Date.parse(a.ts)
      const bTime = Date.parse(b.ts)
      return (Number.isNaN(bTime) ? 0 : bTime) - (Number.isNaN(aTime) ? 0 : aTime)
    })

    if (existing) {
      existing.bucket.count += bucket.count
      existing.bucket.recent = recent.slice(0, 5)
      continue
    }

    grouped.set(family, {
      key: family,
      attackType: canonicalType,
      family,
      colorClass: getAttackTypeColorClass(canonicalType),
      bucket: {
        count: bucket.count,
        recent: recent.slice(0, 5)
      }
    })
  }

  return [...grouped.values()].sort((a, b) => b.bucket.count - a.bucket.count)
}

const attackEntries = computed<GroupedAttackBucket[]>(() => groupBucketsByFamily(summary.value.byType))

/**
 * 获取 API 错误的可读消息
 */
function getErrorMessage(err: unknown): string {
  if (err instanceof Error) return err.message
  return '未知错误'
}

/**
 * 处理开始/继续检测
 */
async function handleStart(): Promise<void> {
  try {
    await start()
  } catch (err) {
    console.error('启动检测失败:', getErrorMessage(err))
  }
}

/**
 * 处理暂停检测
 */
async function handlePause(): Promise<void> {
  try {
    await pause()
  } catch (err) {
    console.error('暂停检测失败:', getErrorMessage(err))
  }
}

/**
 * 处理停止检测
 */
async function handleStop(): Promise<void> {
  try {
    await stop()
  } catch (err) {
    console.error('停止检测失败:', getErrorMessage(err))
  }
}

/**
 * 连接状态显示文字
 */
const connectionLabel = computed<string>(() =>
  connected.value ? '已连接' : '未连接'
)

/**
 * 连接状态指示器的 CSS 类
 */
const connectionClass = computed<string>(() =>
  connected.value ? 'app__connection-dot--connected' : 'app__connection-dot--disconnected'
)

/**
 * 是否有异常类型数据
 */
const hasAttacks = computed<boolean>(() => attackEntries.value.length > 0)
</script>

<template>
  <div class="app">
    <div class="app__container">
      <!-- 页面标题区域 -->
      <header class="app__header">
        <div class="app__title-group">
          <h1 class="app__title">GuardFlow</h1>
          <p class="app__subtitle">实时网络流量异常检测系统</p>
        </div>
        <div class="app__connection">
          <span class="app__connection-dot" :class="connectionClass" />
          <span class="app__connection-text">{{ connectionLabel }}</span>
        </div>
      </header>

      <!-- 错误提示 -->
      <div v-if="error" class="app__error">
        <span class="app__error-text">{{ error }}</span>
      </div>

      <!-- 控制面板 -->
      <section class="app__section">
        <ControlPanel :status="status" @start="handleStart" @pause="handlePause" @stop="handleStop" />
      </section>

      <!-- 统计概览 -->
      <section class="app__section">
        <StatsOverview :total="summary.total" :anomaly="summary.anomaly" />
      </section>

      <!-- 异常类型卡片网格 -->
      <section class="app__section">
        <h2 class="app__section-title">异常类型分布</h2>
        <div v-if="hasAttacks" class="app__attack-grid">
          <AttackTypeCard
            v-for="entry in attackEntries"
            :key="entry.key"
            :attack-type="entry.attackType"
            :family="entry.family"
            :color-class="entry.colorClass"
            :bucket="entry.bucket"
          />
        </div>
        <div v-else class="app__empty">
          <p class="app__empty-text">暂无异常流量数据</p>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.app {
  min-height: 100vh;
  background: #0f0f23;
  color: #e0e0e0;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

.app__container {
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px 20px 40px;
}

/* 页面标题区域 */
.app__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 24px;
  padding-bottom: 20px;
  border-bottom: 1px solid #2a2a4a;
}

.app__title-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.app__title {
  margin: 0;
  font-size: 28px;
  font-weight: 700;
  color: #fff;
  letter-spacing: -0.5px;
}

.app__subtitle {
  margin: 0;
  font-size: 14px;
  color: #888;
  font-weight: 400;
}

/* 连接状态指示器 */
.app__connection {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
  margin-top: 6px;
}

.app__connection-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.app__connection-dot--connected {
  background-color: #4caf50;
}

.app__connection-dot--disconnected {
  background-color: #666;
}

.app__connection-text {
  font-size: 12px;
  color: #888;
}

/* 错误提示 */
.app__error {
  padding: 10px 16px;
  margin-bottom: 20px;
  background: rgba(244, 67, 54, 0.1);
  border: 1px solid rgba(244, 67, 54, 0.3);
  border-radius: 6px;
}

.app__error-text {
  font-size: 13px;
  color: #f44336;
}

/* 内容区块 */
.app__section {
  margin-bottom: 20px;
}

.app__section-title {
  margin: 0 0 16px;
  font-size: 18px;
  font-weight: 600;
  color: #e0e0e0;
}

/* 异常类型卡片网格 */
.app__attack-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
}

/* 空状态 */
.app__empty {
  padding: 40px 20px;
  text-align: center;
  background: #1a1a2e;
  border-radius: 8px;
  border: 1px solid #2a2a4a;
}

.app__empty-text {
  margin: 0;
  font-size: 14px;
  color: #666;
}

/* 平板端：卡片网格 2 列 */
@media (max-width: 768px) {
  .app__attack-grid {
    grid-template-columns: repeat(2, 1fr);
  }

  .app__header {
    flex-direction: column;
    gap: 8px;
  }
}

/* 移动端：卡片网格单列 */
@media (max-width: 480px) {
  .app__container {
    padding: 16px 12px 32px;
  }

  .app__attack-grid {
    grid-template-columns: 1fr;
  }

  .app__title {
    font-size: 22px;
  }
}
</style>
