package api

import (
	"encoding/json"
	"net/http"
)

type StatusResponse struct {
	Status string `json:"status"`
}

type SummaryResponse struct {
	Total   int                              `json:"total"`
	Anomaly int                              `json:"anomaly"`
	ByType  map[string]SummaryBucketResponse `json:"byType"`
}

type SummaryBucketResponse struct {
	Count  int                 `json:"count"`
	Recent []InferResultRecord `json:"recent"`
}

type InferResultRecord struct {
	ID            string   `json:"id"`
	Timestamp     string   `json:"ts"`
	SrcIP         string   `json:"src_ip"`
	DstIP         string   `json:"dst_ip"`
	SrcPort       uint16   `json:"src_port"`
	DstPort       uint16   `json:"dst_port"`
	Protocol      string   `json:"protocol"`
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

type ResponseEnvelope struct {
	Success bool        `json:"success"`
	Data    interface{} `json:"data"`
	Error   string      `json:"error"`
}

func handleMethodNotAllowed(w http.ResponseWriter) {
	w.WriteHeader(http.StatusMethodNotAllowed)
}

func writeJSON(w http.ResponseWriter, status int, errMsg string, data any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	payload := ResponseEnvelope{
		Success: errMsg == "",
		Data:    data,
		Error:   errMsg,
	}
	_ = json.NewEncoder(w).Encode(payload)
}
