/**
 * GuardFlow REST API 客户端
 *
 * 提供与后端 Go API 的通信功能
 */

import type { ApiResponse, StatusResponse, SummaryResponse } from '@/types'

/**
 * API 基础路径
 */
const API_BASE = '/api/detect'

/**
 * 默认请求超时时间（毫秒）
 */
const DEFAULT_TIMEOUT = 10000

/**
 * API 错误类
 */
export class APIError extends Error {
  constructor(
    message: string,
    public statusCode: number,
    public endpoint: string
  ) {
    super(message)
    this.name = 'APIError'
  }
}

/**
 * 处理 API 响应
 *
 * @description
 * 统一处理 HTTP 响应，包括：
 * - 成功响应的 JSON 解析
 * - HTTP 错误状态码处理
 * - 网络错误处理
 *
 * @param response - fetch Response 对象
 * @returns 解析后的响应数据
 * @throws APIError 当 HTTP 状态码表示错误时
 *
 * @example
 * const response = await fetch('/api/detect/start', { method: 'POST' })
 * const data = await handleResponse<StatusResponse>(response)
 */
async function handleResponse<T>(response: Response): Promise<T> {
  // 检查 HTTP 状态码
  if (!response.ok) {
    // 尝试解析错误消息
    let errorMessage = `HTTP ${response.status}: ${response.statusText}`

    try {
      const errorData = await response.json()
      if (errorData.error) {
        errorMessage = errorData.error
      }
    } catch {
      // 无法解析错误响应，使用默认消息
    }

    throw new APIError(errorMessage, response.status, response.url)
  }

  // 解析成功响应
  try {
    const payload = await response.json() as ApiResponse<T>
    if (!payload.success) {
      throw new APIError(
        payload.error || 'Unknown API error',
        response.status,
        response.url
      )
    }
    if (payload.data === undefined) {
      throw new APIError(
        'Response envelope missing data field',
        response.status,
        response.url
      )
    }
    return payload.data
  } catch (error) {
    if (error instanceof APIError) {
      throw error
    }
    throw new APIError(
      `Failed to parse JSON response: ${error instanceof Error ? error.message : 'Unknown error'}`,
      response.status,
      response.url
    )
  }
}

/**
 * 创建带超时的 fetch 请求
 *
 * @param url - 请求 URL
 * @param options - fetch 选项
 * @param timeout - 超时时间（毫秒）
 * @returns fetch Response
 */
async function fetchWithTimeout(
  url: string,
  options: RequestInit = {},
  timeout: number = DEFAULT_TIMEOUT
): Promise<Response> {
  const controller = new AbortController()
  const timeoutId = setTimeout(() => controller.abort(), timeout)

  try {
    const response = await fetch(url, {
      ...options,
      signal: controller.signal
    })
    return response
  } finally {
    clearTimeout(timeoutId)
  }
}

/**
 * 构建完整的 API URL
 *
 * @param endpoint - API 端点路径
 * @returns 完整的 API URL
 */
function buildURL(endpoint: string): string {
  return `${API_BASE}${endpoint}`
}

// 导出常量和工具函数供其他模块使用
export { API_BASE, DEFAULT_TIMEOUT, handleResponse, fetchWithTimeout, buildURL }

/**
 * 控制类 API 函数
 */

/**
 * 开始检测
 *
 * @description
 * 发送 POST 请求到 `/api/detect/start`，启动流量检测
 *
 * @returns 检测状态响应
 * @throws APIError 当请求失败时
 *
 * @example
 * try {
 *   const result = await start()
 *   console.log('检测已启动，当前状态:', result.status)
 * } catch (error) {
 *   if (error instanceof APIError) {
 *     console.error('启动失败:', error.message)
 *   }
 * }
 *
 * 后端对应接口: POST /api/detect/start
 * 后端处理函数: internal/api/server.go - handleStart
 * 状态转换: idle | paused → running
 */
export async function start(): Promise<StatusResponse> {
  const url = buildURL('/start')
  const response = await fetchWithTimeout(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    }
  })
  return handleResponse<StatusResponse>(response)
}

/**
 * 暂停检测
 *
 * @description
 * 发送 POST 请求到 `/api/detect/pause`，暂停当前检测
 *
 * @returns 检测状态响应
 * @throws APIError 当请求失败时
 *
 * @example
 * try {
 *   const result = await pause()
 *   console.log('检测已暂停，当前状态:', result.status)
 * } catch (error) {
 *   if (error instanceof APIError) {
 *     console.error('暂停失败:', error.message)
 *   }
 * }
 *
 * 后端对应接口: POST /api/detect/pause
 * 后端处理函数: internal/api/server.go - handlePause
 * 状态转换: running → paused
 */
export async function pause(): Promise<StatusResponse> {
  const url = buildURL('/pause')
  const response = await fetchWithTimeout(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    }
  })
  return handleResponse<StatusResponse>(response)
}

/**
 * 停止检测
 *
 * @description
 * 发送 POST 请求到 `/api/detect/stop`，停止检测并写入结果日志
 *
 * @returns 检测状态响应
 * @throws APIError 当请求失败时
 *
 * @example
 * try {
 *   const result = await stop()
 *   console.log('检测已停止，当前状态:', result.status)
 *   console.log('结果已保存到 result/result.log')
 * } catch (error) {
 *   if (error instanceof APIError) {
 *     console.error('停止失败:', error.message)
 *   }
 * }
 *
 * 后端对应接口: POST /api/detect/stop
 * 后端处理函数: internal/api/server.go - handleStop
 * 状态转换: running | paused → idle
 * 副作用: 调用 result_writer.go 写入 result.log
 */
export async function stop(): Promise<StatusResponse> {
  const url = buildURL('/stop')
  const response = await fetchWithTimeout(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    }
  })
  return handleResponse<StatusResponse>(response)
}

/**
 * 查询类 API 函数
 */

/**
 * 获取当前检测状态
 *
 * @description
 * 发送 GET 请求到 `/api/detect/status`，获取当前检测状态
 *
 * @returns 检测状态响应
 * @throws APIError 当请求失败时
 *
 * @example
 * try {
 *   const result = await getStatus()
 *   console.log('当前状态:', result.status) // 'idle' | 'running' | 'paused'
 * } catch (error) {
 *   if (error instanceof APIError) {
 *     console.error('获取状态失败:', error.message)
 *   }
 * }
 *
 * 后端对应接口: GET /api/detect/status
 * 后端处理函数: internal/api/server.go - handleStatus
 */
export async function getStatus(): Promise<StatusResponse> {
  const url = buildURL('/status')
  const response = await fetchWithTimeout(url, {
    method: 'GET',
    headers: {
      'Content-Type': 'application/json'
    }
  })
  return handleResponse<StatusResponse>(response)
}

/**
 * 获取统计摘要
 *
 * @description
 * 发送 GET 请求到 `/api/detect/summary`，获取实时统计数据
 *
 * @returns 统计摘要响应
 * @throws APIError 当请求失败时
 *
 * @example
 * try {
 *   const result = await getSummary()
 *   console.log('总流量:', result.total)
 *   console.log('异常流量:', result.anomaly)
 *
 *   // 遍历每种异常类型
 *   for (const [attackType, bucket] of Object.entries(result.byType)) {
 *     console.log(`${attackType}: ${bucket.count} 条`)
 *     console.log('最近记录:', bucket.recent)
 *   }
 * } catch (error) {
 *   if (error instanceof APIError) {
 *     console.error('获取统计失败:', error.message)
 *   }
 * }
 *
 * 后端对应接口: GET /api/detect/summary
 * 后端处理函数: internal/api/server.go - handleSummary
 * 响应类型: SummaryResponse (internal/api/types.go)
 */
export async function getSummary(): Promise<SummaryResponse> {
  const url = buildURL('/summary')
  const response = await fetchWithTimeout(url, {
    method: 'GET',
    headers: {
      'Content-Type': 'application/json'
    }
  })
  return handleResponse<SummaryResponse>(response)
}
