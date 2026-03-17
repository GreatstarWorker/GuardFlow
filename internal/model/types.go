package model

import "time"

type DetectStatus string

const (
	StatusIdle    DetectStatus = "idle"
	StatusRunning DetectStatus = "running"
	StatusPaused  DetectStatus = "paused"
)

type RawPacket struct {
	Timestamp time.Time         `json:"ts"`
	SrcIP     string            `json:"src_ip"`
	DstIP     string            `json:"dst_ip"`
	Protocol  string            `json:"protocol"`
	Size      int               `json:"size"`
	Features  map[string]float64 `json:"features"`
}

type FlowRecord struct {
	Timestamp time.Time         `json:"ts"`
	SrcIP     string            `json:"src_ip"`
	DstIP     string            `json:"dst_ip"`
	Protocol  string            `json:"protocol"`
	Size      int               `json:"size"`
	Features  map[string]float64 `json:"features"`
}

type InferResult struct {
	ID         string    `json:"id"`
	Timestamp  time.Time `json:"ts"`
	SrcIP      string    `json:"src_ip"`
	DstIP      string    `json:"dst_ip"`
	AttackType string    `json:"attack_type"`
	IsAttack   bool      `json:"is_attack"`
	Score      float64   `json:"score"`
}

type Summary struct {
	Total   int                      `json:"total"`
	Anomaly int                      `json:"anomaly"`
	ByType  map[string]SummaryBucket `json:"byType"`
}

type SummaryBucket struct {
	Count  int           `json:"count"`
	Recent []InferResult `json:"recent"`
}
