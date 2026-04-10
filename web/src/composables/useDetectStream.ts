/**
 * GuardFlow 检测流 SSE 组合式函数
 *
 * 提供与后端 SSE 端点的实时连接和状态管理
 */

import { ref, onMounted, onUnmounted, type Ref } from 'vue'
import type { DetectStatus, Summary } from '@/types'
import { getSummary } from '@/api/client'

/**
 * SSE 连接返回接口
 */
interface UseDetectStreamReturn {
  /** 检测状态 */
  status: Ref<DetectStatus>
  /** 统计摘要 */
  summary: Ref<Summary>
  /** 错误信息 */
  error: Ref<string | null>
  /** 连接状态 */
  connected: Ref<boolean>
  /** 手动连接 */
  connect: () => void
  /** 手动断开 */
  disconnect: () => void
}

/**
 * SSE 端点 URL
 */
const SSE_URL = '/api/detect/stream'

/**
 * 重连延迟时间（毫秒）
 */
const RECONNECT_DELAY = 3000

/**
 * 检测流 SSE 组合式函数
 *
 * @description
 * 连接到后端 `/api/detect/stream` SSE 端点，提供：
 * - 实时状态更新
 * - 断线自动重连（3秒延迟）
 * - 重连后自动获取最新状态
 * - 生命周期管理
 *
 * @returns 响应式状态和控制函数
 *
 * @example
 * ```vue
 * <script setup lang="ts">
 * import { useDetectStream } from '@/composables/useDetectStream'
 *
 * const { status, summary, connected, error } = useDetectStream()
 *
 * // 监听状态变化
 * watch(status, (newStatus) => {
 *   console.log('状态变为:', newStatus)
 * })
 *
 * // 检查连接状态
 * if (!connected.value) {
 *   console.warn('SSE 断开')
 * }
 * </script>
 *
 * <template>
 *   <div>
 *     <p>状态: {{ status }}</p>
 *     <p>总流量: {{ summary.total }}</p>
 *     <p>异常流量: {{ summary.anomaly }}</p>
 *     <p v-if="error">错误: {{ error }}</p>
 *   </div>
 * </template>
 * ```
 */
export function useDetectStream(): UseDetectStreamReturn {
  // 响应式状态
  const status = ref<DetectStatus>('idle')
  const summary = ref<Summary>({
    total: 0,
    anomaly: 0,
    byType: {}
  })
  const error = ref<string | null>(null)
  const connected = ref<boolean>(false)

  // EventSource 实例（非响应式）
  let eventSource: EventSource | null = null
  let reconnectTimer: ReturnType<typeof setTimeout> | null = null

  /**
   * 清理重连定时器
   */
  function clearReconnectTimer(): void {
    if (reconnectTimer) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
  }

  /**
   * 连接到 SSE 端点
   *
   * @description
   * 创建 EventSource 连接到 `/api/detect/stream`
   * 设置消息处理器和错误处理器
   */
  function connect(): void {
    // 如果已连接，先断开
    if (eventSource) {
      disconnect()
    }

    // 清除之前的错误
    error.value = null

    try {
      // 创建 EventSource
      eventSource = new EventSource(SSE_URL)

      // 连接成功
      eventSource.onopen = () => {
        connected.value = true
        error.value = null
      }

      // 接收消息
      eventSource.onmessage = (event: MessageEvent) => {
        try {
          // 解析 JSON 数据
          const data = JSON.parse(event.data)

          // 更新状态
          if (data.status) {
            status.value = data.status
          }

          // 更新统计摘要
          if (data.summary) {
            summary.value = data.summary
          }
        } catch (err) {
          // JSON 解析错误
          error.value = `解析消息失败: ${err instanceof Error ? err.message : 'Unknown error'}`
        }
      }

      // 连接错误
      eventSource.onerror = () => {
        connected.value = false
        error.value = 'SSE 连接断开'

        // 关闭当前连接
        if (eventSource) {
          eventSource.close()
          eventSource = null
        }

        // 清理之前的定时器
        clearReconnectTimer()

        // 3 秒后重连
        reconnectTimer = setTimeout(async () => {
          try {
            // 重连前获取最新状态
            const statusResponse = await getSummary()
            summary.value = statusResponse

            // 重新连接 SSE
            connect()
          } catch (err) {
            error.value = `重连失败: ${err instanceof Error ? err.message : 'Unknown error'}`
            // 继续尝试重连
            reconnectTimer = setTimeout(connect, RECONNECT_DELAY)
          }
        }, RECONNECT_DELAY)
      }
    } catch (err) {
      error.value = `创建连接失败: ${err instanceof Error ? err.message : 'Unknown error'}`
      connected.value = false
    }
  }

  /**
   * 断开 SSE 连接
   *
   * @description
   * 关闭 EventSource 连接，清理定时器
   */
  function disconnect(): void {
    // 清理重连定时器
    clearReconnectTimer()

    // 关闭 EventSource
    if (eventSource) {
      eventSource.close()
      eventSource = null
    }

    // 重置状态
    connected.value = false
    error.value = null
  }

  // 组件挂载时自动连接
  onMounted(() => {
    connect()
  })

  // 组件卸载时断开连接
  onUnmounted(() => {
    disconnect()
  })

  // 返回响应式状态和控制函数
  return {
    status,
    summary,
    error,
    connected,
    connect,
    disconnect
  }
}