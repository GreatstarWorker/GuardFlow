<script setup lang="ts">
import { computed } from 'vue'
import type { FinalDecision, ReasonCode, RecentRecordListProps } from '@/types'
import { getAttackTypeColorClass, getAttackTypeFamily, getAttackTypeLabel } from '@/utils/taxonomy'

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

const decisionLabelMap: Record<FinalDecision, string> = {
  known_attack: '已拦截',
  suspect_attack: '待复核',
  unknown_suspect: '未知可疑',
  benign: '放行'
}

const reasonCodeLabelMap: Record<ReasonCode, string> = {
  E1_HIGH_CONFIDENCE: '引擎1高置信命中',
  E1_LOW_CONFIDENCE_SUSPECT: '引擎1低置信可疑',
  E1_BELOW_LOW_THRESHOLD: '引擎1低于低阈值',
  E2_ANOMALY_DETECTED: '引擎2识别为异常',
  E2_BELOW_ANOMALY_THRESHOLD: '引擎2低于异常阈值'
}

function decisionLabel(decision: FinalDecision): string {
  return decisionLabelMap[decision]
}

function decisionClass(decision: FinalDecision): string {
  if (decision === 'known_attack') return 'decision--block'
  if (decision === 'suspect_attack' || decision === 'unknown_suspect') return 'decision--alert'
  return 'decision--pass'
}

function reasonCodeLabel(reasonCode: ReasonCode): string {
  return reasonCodeLabelMap[reasonCode]
}

function attackTypeLabel(attackType: string): string {
  return getAttackTypeLabel(attackType)
}

function attackTypeFamily(attackType: string): string {
  return getAttackTypeFamily(attackType)
}

function attackTypeClass(attackType: string): string {
  return getAttackTypeColorClass(attackType)
}
</script>

<template>
  <div class="record-list">
    <h3 class="record-list__title">最近异常记录</h3>
    <table v-if="displayRecords.length > 0" class="record-table">
      <thead>
        <tr>
          <th>时间</th>
          <th>链路</th>
          <th>决策</th>
          <th>分数</th>
          <th>类型</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="record in displayRecords" :key="record.id">
          <td class="time">{{ formatTime(record.ts) }}</td>
          <td class="endpoint">
            <div class="endpoint__line">{{ record.src_ip }}:{{ record.src_port }}</div>
            <div class="endpoint__line endpoint__line--muted">
              {{ record.dst_ip }}:{{ record.dst_port }} · {{ record.protocol }}
            </div>
          </td>
          <td>
            <span class="decision" :class="decisionClass(record.final_decision)">
              {{ decisionLabel(record.final_decision) }}
            </span>
          </td>
          <td>
            <span class="score" :class="scoreClass(record.score)">
              {{ (record.score * 100).toFixed(1) }}
            </span>
          </td>
          <td class="attack-type">
            <span class="attack-type__label" :class="attackTypeClass(record.attack_type)">
              {{ attackTypeLabel(record.attack_type) }}
            </span>
            <div class="attack-type__reason">
              {{ attackTypeFamily(record.attack_type) }} · {{ reasonCodeLabel(record.reason_code) }}
            </div>
          </td>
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

.endpoint {
  min-width: 220px;
}

.endpoint__line {
  font-family: 'SF Mono', 'Fira Code', monospace;
  font-size: 12px;
}

.endpoint__line--muted {
  color: #64748b;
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

.decision {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
}

.decision--block {
  background: #fee2e2;
  color: #b91c1c;
}

.decision--alert {
  background: #fef3c7;
  color: #b45309;
}

.decision--pass {
  background: #dcfce7;
  color: #15803d;
}

.attack-type {
  font-size: 12px;
  color: #475569;
}

.attack-type__label {
  display: inline-block;
  max-width: 180px;
  padding: 2px 8px;
  border-radius: 4px;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  vertical-align: middle;
  white-space: nowrap;
}

.attack-type__reason {
  margin-top: 2px;
  color: #94a3b8;
  font-size: 11px;
}

.attack-type__label.color-dos {
  background: #fee2e2;
  color: #b91c1c;
}

.attack-type__label.color-bot {
  background: #ede9fe;
  color: #6d28d9;
}

.attack-type__label.color-infilteration {
  background: #dbeafe;
  color: #1d4ed8;
}

.attack-type__label.color-brute {
  background: #fce7f3;
  color: #be185d;
}

.attack-type__label.color-warning {
  background: #fef3c7;
  color: #b45309;
}

.attack-type__label.color-unknown {
  background: #e2e8f0;
  color: #475569;
}

.attack-type__label.color-normal {
  background: #dcfce7;
  color: #15803d;
}

.record-list__empty {
  padding: 24px 16px;
  text-align: center;
  color: #94a3b8;
  font-size: 13px;
}
</style>
