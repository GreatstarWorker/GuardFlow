package model

import "time"

type DetectStatus string

const (
	StatusIdle    DetectStatus = "idle"
	StatusRunning DetectStatus = "running"
	StatusPaused  DetectStatus = "paused"
)

type RawPacket struct {
	Timestamp time.Time          `json:"ts"`
	SrcIP     string             `json:"src_ip"`
	DstIP     string             `json:"dst_ip"`
	SrcPort   uint16             `json:"src_port"`
	DstPort   uint16             `json:"dst_port"`
	Protocol  string             `json:"protocol"`
	Size      int                `json:"size"`
	Features  map[string]float64 `json:"features"`
}

type FlowRecord struct {
	ID          string             `json:"id"`
	Timestamp   time.Time          `json:"ts"`
	StartTime   time.Time          `json:"start_time"`
	EndTime     time.Time          `json:"end_time"`
	SrcIP       string             `json:"src_ip"`
	DstIP       string             `json:"dst_ip"`
	SrcPort     uint16             `json:"src_port"`
	DstPort     uint16             `json:"dst_port"`
	Protocol    string             `json:"protocol"`
	PacketCount int                `json:"packet_count"`
	ByteCount   int                `json:"byte_count"`
	Size        int                `json:"size"`
	Features    map[string]float64 `json:"features"`
}

type InferResult struct {
	ID        string    `json:"id"`
	Timestamp time.Time `json:"ts"`
	SrcIP     string    `json:"src_ip"`
	DstIP     string    `json:"dst_ip"`
	SrcPort   uint16    `json:"src_port"`
	DstPort   uint16    `json:"dst_port"`
	Protocol  string    `json:"protocol"`
	// AttackType is a taxonomy canonical key after ingress normalization.
	AttackType    string   `json:"attack_type"`
	Engine1Label  string   `json:"engine1_label"`
	Engine1Score  float64  `json:"engine1_score"`
	Engine2Score  *float64 `json:"engine2_score"`
	FinalDecision string   `json:"final_decision"`
	Action        string   `json:"action"`
	ReasonCode    string   `json:"reason_code"`
	IsAttack      bool     `json:"is_attack"`
	Score         float64  `json:"score"`
}

func (r InferResult) IsAlerting() bool {
	switch r.Action {
	case "block", "alert":
		return true
	case "pass":
		return false
	default:
		return r.IsAttack
	}
}

func (r InferResult) BucketKey() string {
	if !r.IsAlerting() {
		return ""
	}
	if r.AttackType != "" && r.AttackType != AttackTypeNormal {
		return r.AttackType
	}
	if r.FinalDecision != "" && r.FinalDecision != "benign" {
		return r.FinalDecision
	}
	return "Unknown"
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
