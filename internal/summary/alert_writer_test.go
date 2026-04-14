package summary

import (
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/GreatstarWorker/GuardFlow/internal/model"
)

func TestAlertWriterAppendJSONL(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "alerts", "alerts.jsonl")

	writer := NewAlertWriter()
	first := model.InferResult{
		ID:            "a1",
		Timestamp:     time.Date(2026, 4, 12, 8, 0, 0, 0, time.UTC),
		AttackType:    "Attack",
		FinalDecision: "suspect_attack",
		Action:        "alert",
		ReasonCode:    "E1_LOW_CONFIDENCE_SUSPECT",
	}
	second := model.InferResult{
		ID:            "a2",
		Timestamp:     first.Timestamp.Add(time.Minute),
		AttackType:    "Unknown",
		FinalDecision: "unknown_suspect",
		Action:        "alert",
		ReasonCode:    "E2_ANOMALY_DETECTED",
	}

	if err := writer.AppendJSONL(first, path); err != nil {
		t.Fatalf("append first alert: %v", err)
	}
	if err := writer.AppendJSONL(second, path); err != nil {
		t.Fatalf("append second alert: %v", err)
	}

	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatalf("read alert log: %v", err)
	}

	lines := strings.Split(strings.TrimSpace(string(data)), "\n")
	if len(lines) != 2 {
		t.Fatalf("expected 2 lines, got %d", len(lines))
	}
	if !strings.Contains(lines[0], "\"id\":\"a1\"") {
		t.Fatalf("expected first line to contain first id, got %q", lines[0])
	}
	if !strings.Contains(lines[1], "\"id\":\"a2\"") {
		t.Fatalf("expected second line to contain second id, got %q", lines[1])
	}

	var firstPayload map[string]any
	if err := json.Unmarshal([]byte(lines[0]), &firstPayload); err != nil {
		t.Fatalf("unmarshal first line: %v", err)
	}
	if firstPayload["final_decision"] != "suspect_attack" {
		t.Fatalf("expected final_decision field, got %#v", firstPayload["final_decision"])
	}
	if firstPayload["action"] != "alert" {
		t.Fatalf("expected action field, got %#v", firstPayload["action"])
	}
	if firstPayload["reason_code"] != "E1_LOW_CONFIDENCE_SUSPECT" {
		t.Fatalf("expected reason_code field, got %#v", firstPayload["reason_code"])
	}
}

func TestAlertWriterAppendJSONLErrorPath(t *testing.T) {
	writer := NewAlertWriter()
	err := writer.AppendJSONL(model.InferResult{ID: "bad"}, filepath.Join(string([]byte{0x00}), "alerts.jsonl"))
	if err == nil {
		t.Fatal("expected error, got nil")
	}
	if !strings.HasPrefix(err.Error(), "create alert directory:") {
		t.Fatalf("unexpected error: %v", err)
	}
}
