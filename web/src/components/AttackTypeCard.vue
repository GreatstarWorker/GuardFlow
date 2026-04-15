<script setup lang="ts">
/**
 * GuardFlow 异常类型卡片组件
 *
 * 展示单个攻击类型的统计信息和最近异常记录
 * 嵌入 RecentRecordList 组件以复用记录展示逻辑
 */

import { computed } from 'vue'
import type { AttackTypeCardProps } from '@/types'
import { getAttackTypeColorClass, getAttackTypeFamily, getAttackTypeLabel } from '@/utils/taxonomy'
import RecentRecordList from './RecentRecordList.vue'

const props = defineProps<AttackTypeCardProps>()

/**
 * 格式化数字为千分位格式
 */
function formatNumber(n: number): string {
  return n.toLocaleString('zh-CN')
}

/**
 * 根据 count 返回不同的严重等级样式
 */
const severityClass = computed<string>(() => {
  if (props.bucket.count >= 50) return 'attack-type-card--severity-high'
  if (props.bucket.count >= 20) return 'attack-type-card--severity-medium'
  return 'attack-type-card--severity-low'
})

const colorClass = computed<string>(() => props.colorClass ?? getAttackTypeColorClass(props.attackType))
const attackTypeLabel = computed<string>(() => props.family ?? getAttackTypeLabel(props.attackType))
const familyLabel = computed<string>(() => props.family ?? getAttackTypeFamily(props.attackType))
</script>

<template>
  <div class="attack-type-card" :class="[severityClass, colorClass]">
    <div class="attack-type-card__header">
      <div class="attack-type-card__title">
        <h3 class="attack-type-card__name">{{ attackTypeLabel }}</h3>
        <span class="attack-type-card__family">{{ familyLabel }}</span>
      </div>
      <span class="attack-type-card__count">{{ formatNumber(bucket.count) }}</span>
    </div>
    <div class="attack-type-card__body">
      <RecentRecordList :records="bucket.recent" />
    </div>
  </div>
</template>

<style scoped>
.attack-type-card {
  display: flex;
  flex-direction: column;
  background: #1a1a2e;
  border-radius: 8px;
  border: 1px solid #2a2a4a;
  overflow: hidden;
  transition: border-color 0.2s, box-shadow 0.2s;
}

.attack-type-card:hover {
  border-color: #3a3a5a;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.3);
}

/* 高严重等级 - 左侧红色指示条 */
.attack-type-card--severity-high {
  border-left: 3px solid #f44336;
}

/* 中严重等级 - 左侧橙色指示条 */
.attack-type-card--severity-medium {
  border-left: 3px solid #ff9800;
}

/* 低严重等级 - 左侧黄色指示条 */
.attack-type-card--severity-low {
  border-left: 3px solid #ffc107;
}

.attack-type-card__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px 12px;
}

.attack-type-card__title {
  min-width: 0;
}

.attack-type-card__name {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: #e0e0e0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.attack-type-card__family {
  display: block;
  margin-top: 2px;
  font-size: 11px;
  color: #888;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.attack-type-card__count {
  flex-shrink: 0;
  font-size: 20px;
  font-weight: 700;
  color: #f44336;
  font-variant-numeric: tabular-nums;
  margin-left: 12px;
}

.attack-type-card--severity-medium .attack-type-card__count {
  color: #ff9800;
}

.attack-type-card--severity-low .attack-type-card__count {
  color: #ffc107;
}

.attack-type-card__body {
  padding: 0 4px 4px;
}

.attack-type-card.color-dos {
  border-left-color: #f44336;
}

.attack-type-card.color-bot {
  border-left-color: #8b5cf6;
}

.attack-type-card.color-infilteration {
  border-left-color: #42a5f5;
}

.attack-type-card.color-brute {
  border-left-color: #ec4899;
}

.attack-type-card.color-warning {
  border-left-color: #ff9800;
}

.attack-type-card.color-unknown {
  border-left-color: #64748b;
}
</style>
