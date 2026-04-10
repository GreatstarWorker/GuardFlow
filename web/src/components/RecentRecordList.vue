<script setup lang="ts">
import { computed } from 'vue'
import type { RecentRecordListProps } from '@/types'

const props = defineProps<RecentRecordListProps>()

const displayRecords = computed(() => props.records.slice(0, 5))

const scoreClass = (score: number): string => {
  if (score >= 0.8) return 'score--high'
  if (score >= 0.5) return 'score--medium'
  return 'score--low'
}

function formatTime(ts: string): string {
  try {
    const date = new Date(ts)
    return date.toLocaleTimeString('zh-CN', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit'
    })
  } catch {
    return ts
  }
}
</script>

<template>
  <div class="record-list">
    <h3 class="record-list__title">最近异常记录</h3>
    <table v-if="displayRecords.length > 0" class="record-table">
      <thead>
        <tr>
          <th>时间</th>
          <th>源 IP</th>
          <th>目标 IP</th>
          <th>分数</th>
          <th>攻击类型</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="record in displayRecords" :key="record.id">
          <td class="time">{{ formatTime(record.ts) }}</td>
          <td class="ip">{{ record.src_ip }}</td>
          <td class="ip">{{ record.dst_ip }}</td>
          <td>
            <span class="score" :class="scoreClass(record.score)">
              {{ (record.score * 100).toFixed(1) }}
            </span>
          </td>
          <td class="attack-type">{{ record.attack_type }}</td>
        </tr>
      </tbody>
    </table>
    <p v-else class="record-list__empty">暂无异常记录</p>
  </div>
</template>

<style scoped>
.record-list {
  background: #fff;
  border-radius: 8px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  overflow: hidden;
}

.record-list__title {
  margin: 0;
  padding: 12px 16px;
  font-size: 14px;
  font-weight: 600;
  color: #475569;
  border-bottom: 1px solid #f1f5f9;
}

.record-table {
  width: 100%;
  border-collapse: collapse;
}

.record-table th {
  padding: 8px 12px;
  font-size: 12px;
  font-weight: 500;
  color: #94a3b8;
  text-align: left;
  background: #f8fafc;
}

.record-table td {
  padding: 8px 12px;
  font-size: 13px;
  color: #334155;
  border-bottom: 1px solid #f1f5f9;
}

.record-table tr:last-child td {
  border-bottom: none;
}

.time {
  font-family: 'SF Mono', 'Fira Code', monospace;
  font-size: 12px;
  color: #64748b;
}

.ip {
  font-family: 'SF Mono', 'Fira Code', monospace;
  font-size: 12px;
}

.score {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 600;
}

.score--high {
  background: #fef2f2;
  color: #ef4444;
}

.score--medium {
  background: #fffbeb;
  color: #f59e0b;
}

.score--low {
  background: #f0fdf4;
  color: #22c55e;
}

.attack-type {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 12px;
  background: #f1f5f9;
  color: #475569;
}

.record-list__empty {
  padding: 24px 16px;
  text-align: center;
  color: #94a3b8;
  font-size: 13px;
}
</style>
