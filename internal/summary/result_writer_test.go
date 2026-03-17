package summary

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/GreatstarWorker/GuardFlow/internal/model"
)

func TestResultWriterWriteJSONLEmpty(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "results", "empty.jsonl")

	writer := NewResultWriter()
	if err := writer.WriteJSONL(nil, path); err != nil {
		t.Fatalf("expected no error, got %v", err)
	}

	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatalf("read file: %v", err)
	}
	if len(data) != 0 {
		t.Fatalf("expected empty file, got %q", string(data))
	}
}

func TestResultWriterWriteJSONLMultiple(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "results", "multi.jsonl")

	timestamp := time.Date(2026, 3, 17, 10, 0, 0, 0, time.UTC)
	results := []model.InferResult{
		{
			ID:         "r1",
			Timestamp:  timestamp,
			SrcIP:      "10.0.0.1",
			DstIP:      "10.0.0.2",
			AttackType: "scan",
			IsAttack:   true,
			Score:      0.91,
		},
		{
			ID:         "r2",
			Timestamp:  timestamp.Add(time.Minute),
			SrcIP:      "10.0.0.3",
			DstIP:      "10.0.0.4",
			AttackType: "dos",
			IsAttack:   false,
			Score:      0.12,
		},
	}

	writer := NewResultWriter()
	if err := writer.WriteJSONL(results, path); err != nil {
		t.Fatalf("expected no error, got %v", err)
	}

	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatalf("read file: %v", err)
	}

	lines := strings.Split(strings.TrimSpace(string(data)), "\n")
	if len(lines) != len(results) {
		t.Fatalf("expected %d lines, got %d", len(results), len(lines))
	}

	for i, line := range lines {
		if !strings.Contains(line, results[i].ID) {
			t.Fatalf("expected line %d to contain id %q, got %q", i, results[i].ID, line)
		}
	}
}

func TestResultWriterWriteJSONLErrorPath(t *testing.T) {
	path := filepath.Join(string([]byte{0x00}), "results.jsonl")

	writer := NewResultWriter()
	err := writer.WriteJSONL([]model.InferResult{{ID: "bad"}}, path)
	if err == nil {
		t.Fatalf("expected error, got nil")
	}
	if !strings.HasPrefix(err.Error(), "create result directory:") {
		t.Fatalf("expected error prefix %q, got %q", "create result directory:", err.Error())
	}
}
