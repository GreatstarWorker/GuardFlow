<script setup lang="ts">
/**
 * GuardFlow 统计概览组件
 *
 * 展示总流量数和异常流量数，以及异常比例百分比
 * 使用大字号和颜色区分正常/异常数据
 */

import { computed } from 'vue'

interface StatsOverviewProps {
  /** 总流量数 */
  total: number
  /** 异常流量数 */
  anomaly: number
}

const props = defineProps<StatsOverviewProps>()

/**
 * 异常比例百分比（保留 1 位小数）
 */
const anomalyRate = computed<string>(() => {
  if (props.total === 0) return '0.0'
  return ((props.anomaly / props.total) * 100).toFixed(1)
})

/**
 * 正常流量数
 */
const normalCount = computed<number>(() => props.total - props.anomaly)

/**
 * 格式化数字为千分位格式
 */
function formatNumber(n: number): string {
  return n.toLocaleString('zh-CN')
}
</script>

<template>
  <div class="stats-overview">
    <div class="stats-overview__card stats-overview__card--total">
      <span class="stats-overview__label">总流量</span>
      <span class="stats-overview__value">{{ formatNumber(total) }}</span>
    </div>
    <div class="stats-overview__card stats-overview__card--normal">
      <span class="stats-overview__label">正常流量</span>
      <span class="stats-overview__value stats-overview__value--normal">
        {{ formatNumber(normalCount) }}
      </span>
    </div>
    <div class="stats-overview__card stats-overview__card--anomaly">
      <span class="stats-overview__label">异常流量</span>
      <span class="stats-overview__value stats-overview__value--anomaly">
        {{ formatNumber(anomaly) }}
      </span>
    </div>
    <div class="stats-overview__card stats-overview__card--rate">
      <span class="stats-overview__label">异常比例</span>
      <span
        class="stats-overview__value stats-overview__value--rate"
        :class="{
          'stats-overview__value--low': Number(anomalyRate) < 5,
          'stats-overview__value--medium': Number(anomalyRate) >= 5 && Number(anomalyRate) < 20,
          'stats-overview__value--high': Number(anomalyRate) >= 20
        }"
      >
        {{ anomalyRate }}%
      </span>
    </div>
  </div>
</template>

<style scoped>
.stats-overview {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
}

.stats-overview__card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 20px 16px;
  background: #1a1a2e;
  border-radius: 8px;
  border: 1px solid #2a2a4a;
}

.stats-overview__label {
  font-size: 13px;
  color: #888;
  font-weight: 500;
}

.stats-overview__value {
  font-size: 32px;
  font-weight: 700;
  color: #e0e0e0;
  font-variant-numeric: tabular-nums;
}

.stats-overview__value--normal {
  color: #4caf50;
}

.stats-overview__value--anomaly {
  color: #f44336;
}

.stats-overview__value--rate {
  color: #ff9800;
}

.stats-overview__value--low {
  color: #4caf50;
}

.stats-overview__value--medium {
  color: #ff9800;
}

.stats-overview__value--high {
  color: #f44336;
}

/* 平板端 2 列布局 */
@media (max-width: 768px) {
  .stats-overview {
    grid-template-columns: repeat(2, 1fr);
  }
}

/* 移动端单列布局 */
@media (max-width: 480px) {
  .stats-overview {
    grid-template-columns: 1fr;
  }

  .stats-overview__value {
    font-size: 28px;
  }
}
</style>
