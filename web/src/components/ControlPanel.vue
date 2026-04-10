<script setup lang="ts">
/**
 * GuardFlow 控制面板组件
 *
 * 提供检测流程的控制按钮：开始、暂停、停止
 * 按钮状态根据当前检测状态自动切换
 */

import { computed } from 'vue'
import type { DetectStatus } from '@/types'

interface ControlPanelProps {
  status: DetectStatus
}

interface ControlPanelEmits {
  (e: 'start'): void
  (e: 'pause'): void
  (e: 'stop'): void
}

const props = defineProps<ControlPanelProps>()
const emit = defineEmits<ControlPanelEmits>()

/**
 * 是否为空闲状态
 */
const isIdle = computed<boolean>(() => props.status === 'idle')

/**
 * 是否为运行状态
 */
const isRunning = computed<boolean>(() => props.status === 'running')

/**
 * 是否为暂停状态
 */
const isPaused = computed<boolean>(() => props.status === 'paused')

/**
 * 开始按钮是否禁用
 * 仅在 idle 和 paused 状态下可用
 */
const startDisabled = computed<boolean>(() => isRunning.value)

/**
 * 暂停按钮是否禁用
 * 仅在 running 状态下可用
 */
const pauseDisabled = computed<boolean>(() => !isRunning.value)

/**
 * 停止按钮是否禁用
 * 仅在 running 和 paused 状态下可用
 */
const stopDisabled = computed<boolean>(() => isIdle.value)

/**
 * 开始/继续按钮显示文字
 */
const startLabel = computed<string>(() =>
  isPaused.value ? '继续' : '开始'
)

/**
 * 开始按钮图标
 */
const startIcon = computed<string>(() =>
  isPaused.value ? '▶' : '●'
)

function handleStart(): void {
  emit('start')
}

function handlePause(): void {
  emit('pause')
}

function handleStop(): void {
  emit('stop')
}
</script>

<template>
  <div class="control-panel">
    <h2 class="control-panel__title">检测控制</h2>
    <div class="control-panel__status">
      <span class="control-panel__status-dot" :class="`control-panel__status-dot--${status}`" />
      <span class="control-panel__status-text">
        {{ status === 'idle' ? '空闲' : status === 'running' ? '运行中' : '已暂停' }}
      </span>
    </div>
    <div class="control-panel__buttons">
      <button
        class="control-panel__btn control-panel__btn--start"
        :disabled="startDisabled"
        @click="handleStart"
      >
        <span class="control-panel__btn-icon">{{ startIcon }}</span>
        {{ startLabel }}
      </button>
      <button
        class="control-panel__btn control-panel__btn--pause"
        :disabled="pauseDisabled"
        @click="handlePause"
      >
        <span class="control-panel__btn-icon">⏸</span>
        暂停
      </button>
      <button
        class="control-panel__btn control-panel__btn--stop"
        :disabled="stopDisabled"
        @click="handleStop"
      >
        <span class="control-panel__btn-icon">■</span>
        停止
      </button>
    </div>
  </div>
</template>

<style scoped>
.control-panel {
  padding: 20px;
  background: #1a1a2e;
  border-radius: 8px;
  border: 1px solid #2a2a4a;
}

.control-panel__title {
  margin: 0 0 16px 0;
  font-size: 18px;
  font-weight: 600;
  color: #e0e0e0;
}

.control-panel__status {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 16px;
}

.control-panel__status-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  flex-shrink: 0;
}

.control-panel__status-dot--idle {
  background-color: #666;
}

.control-panel__status-dot--running {
  background-color: #4caf50;
  animation: pulse 1.5s ease-in-out infinite;
}

.control-panel__status-dot--paused {
  background-color: #ff9800;
}

.control-panel__status-text {
  font-size: 14px;
  color: #aaa;
}

.control-panel__buttons {
  display: flex;
  gap: 12px;
}

.control-panel__btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 20px;
  border: none;
  border-radius: 6px;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: opacity 0.2s, transform 0.1s;
}

.control-panel__btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.control-panel__btn:not(:disabled):active {
  transform: scale(0.97);
}

.control-panel__btn-icon {
  font-size: 12px;
}

.control-panel__btn--start {
  background: #4caf50;
  color: #fff;
}

.control-panel__btn--start:not(:disabled):hover {
  background: #43a047;
}

.control-panel__btn--pause {
  background: #ff9800;
  color: #fff;
}

.control-panel__btn--pause:not(:disabled):hover {
  background: #fb8c00;
}

.control-panel__btn--stop {
  background: #f44336;
  color: #fff;
}

.control-panel__btn--stop:not(:disabled):hover {
  background: #e53935;
}

@keyframes pulse {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.4;
  }
}
</style>
