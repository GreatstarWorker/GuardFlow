/**
 * GuardFlow 前端类型定义
 *
 * 这些类型对应后端 Go 结构体，确保前后端数据格式一致
 */

/**
 * 检测状态枚举
 * 对应后端: internal/model/types.go - DetectStatus
 */
export type DetectStatus = 'idle' | 'running' | 'paused'

/**
 * 检测状态常量
 */
export const DetectStatus = {
  IDLE: 'idle' as DetectStatus,
  RUNNING: 'running' as DetectStatus,
  PAUSED: 'paused' as DetectStatus
}

/**
 * 推理结果
 * 对应后端: internal/model/types.go - InferResult
 */
export type FinalDecision = 'known_attack' | 'suspect_attack' | 'unknown_suspect' | 'benign'

export type InferAction = 'block' | 'alert' | 'pass'

export type ReasonCode =
  | 'E1_HIGH_CONFIDENCE'
  | 'E1_LOW_CONFIDENCE_SUSPECT'
  | 'E1_BELOW_LOW_THRESHOLD'
  | 'E2_ANOMALY_DETECTED'
  | 'E2_BELOW_ANOMALY_THRESHOLD'

export interface InferResult {
  /** 唯一标识符 */
  id: string
  /** 时间戳 (ISO 8601 格式) */
  ts: string
  /** 源 IP 地址 */
  src_ip: string
  /** 目标 IP 地址 */
  dst_ip: string
  /** 源端口 */
  src_port: number
  /** 目标端口 */
  dst_port: number
  /** 协议 */
  protocol: string
  /** 攻击类型 */
  attack_type: string
  /** 引擎 1 分类标签 */
  engine1_label: string
  /** 引擎 1 分数 */
  engine1_score: number
  /** 引擎 2 分数 */
  engine2_score: number | null
  /** 最终判定 */
  final_decision: FinalDecision
  /** 处理动作 */
  action: InferAction
  /** 原因码 */
  reason_code: ReasonCode
  /** 是否为攻击流量 */
  is_attack: boolean
  /** 异常分数 (0-1) */
  score: number
}

/**
 * 统计桶 - 单种异常类型的统计数据
 * 对应后端: internal/model/types.go - SummaryBucket
 */
export interface SummaryBucket {
  /** 该类型总数 */
  count: number
  /** 最近 5 条记录 */
  recent: InferResult[]
}

/**
 * 统计摘要
 * 对应后端: internal/model/types.go - Summary
 *
 * 注意：后端 API 实际返回的是 SummaryResponse (internal/api/types.go)
 * 但 JSON 字段名完全一致，所以前端可以直接使用此类型
 */
export interface Summary {
  /** 总流量数 */
  total: number
  /** 异常流量数 */
  anomaly: number
  /** 按异常类型分组的统计 */
  byType: Record<string, SummaryBucket>
}

/**
 * SummaryResponse 类型别名
 * 对应后端: internal/api/types.go - SummaryResponse
 *
 * 后端实际返回此类型，但与 Summary 结构完全一致
 */
export type SummaryResponse = Summary

/**
 * 状态响应
 * 对应后端: internal/api/server.go - StatusResponse
 */
export interface StatusResponse {
  status: DetectStatus
}

/**
 * API 响应包装器
 * 对应后端: internal/api/server.go - writeJSON 的响应格式
 */
export interface ApiResponse<T = unknown> {
  /** 是否成功 */
  success: boolean
  /** 响应数据 */
  data?: T
  /** 错误消息 */
  error?: string
}

/**
 * SSE 消息格式
 * 对应后端: internal/stream/hub.go - SSE payload
 */
export interface SSEMessage {
  /** 检测状态 */
  status: DetectStatus
  /** 统计摘要 */
  summary: Summary
}

/**
 * 前端组件 Props 类型定义
 */

/** 控制面板 Props */
export interface ControlPanelProps {
  status: DetectStatus
}

/** 统计概览 Props */
export interface StatsOverviewProps {
  total: number
  anomaly: number
}

/** 最近记录列表 Props */
export interface RecentRecordListProps {
  records: InferResult[]
}

/** 异常类型卡片 Props */
export interface AttackTypeCardProps {
  attackType: string
  bucket: SummaryBucket
  family?: string
  colorClass?: string
}
