package main

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"sync"
	"testing"
	"time"

	"github.com/google/gopacket"

	"github.com/GreatstarWorker/GuardFlow/internal/api"
	"github.com/GreatstarWorker/GuardFlow/internal/capture"
	"github.com/GreatstarWorker/GuardFlow/internal/model"
	"github.com/GreatstarWorker/GuardFlow/internal/state"
	"github.com/GreatstarWorker/GuardFlow/internal/stream"
	"github.com/GreatstarWorker/GuardFlow/internal/summary"
)

type stubPublisher struct{}

func (stubPublisher) PublishRaw(model.RawPacket) error     { return nil }
func (stubPublisher) PublishParsed(model.FlowRecord) error { return nil }

type stubCapture struct {
	called chan struct{}
}

func (s *stubCapture) OpenLive(string, int32, bool, time.Duration) (capture.PacketHandle, error) {
	select {
	case <-s.called:
	default:
		close(s.called)
	}
	return &stubHandle{packets: make(chan gopacket.Packet)}, nil
}

type stubHandle struct {
	once    sync.Once
	packets chan gopacket.Packet
}

func (s *stubHandle) Packets() <-chan gopacket.Packet {
	return s.packets
}

func (s *stubHandle) Close() error {
	s.once.Do(func() {
		close(s.packets)
	})
	return nil
}

func TestStartEndpointStartsCollectorAfterStateTransitionsToRunning(t *testing.T) {
	stateMgr := state.NewManager()
	summaryTracker := summary.NewTracker()
	hub := stream.NewHub(10 * time.Millisecond)
	control := capture.NewController()
	control.Pause()

	captureStub := &stubCapture{called: make(chan struct{})}
	collector := capture.NewCollector("test0", stubPublisher{}, control, captureStub)

	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	server := api.NewServer(stateMgr, summaryTracker, hub)
	server.RegisterStart(func() error {
		control.Resume()
		go func() {
			_ = collector.Run(ctx)
		}()
		return nil
	})

	req := httptest.NewRequest(http.MethodPost, "/api/detect/start", nil)
	rec := httptest.NewRecorder()
	server.Routes().ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("expected 200 response, got %d", rec.Code)
	}
	if stateMgr.Status() != model.StatusRunning {
		t.Fatalf("expected status %q, got %q", model.StatusRunning, stateMgr.Status())
	}

	select {
	case <-captureStub.called:
	case <-time.After(500 * time.Millisecond):
		t.Fatal("expected collector to open capture device after start request")
	}

	if control.IsPaused() {
		t.Fatal("expected controller to be resumed")
	}
}

func TestLoadSeedResultsNormalizesBeforeAlertLogAndSummary(t *testing.T) {
	dir := t.TempDir()
	seedPath := filepath.Join(dir, "seed.jsonl")
	alertPath := filepath.Join(dir, "alerts.jsonl")

	seed := model.InferResult{
		ID:            "flow-seed",
		Timestamp:     time.Unix(500, 0),
		SrcIP:         "10.0.0.9",
		DstIP:         "10.0.0.10",
		AttackType:    "Unknown",
		FinalDecision: "unknown_suspect",
		Action:        "alert",
		ReasonCode:    "E2_ANOMALY_DETECTED",
		Score:         0.91,
	}
	line, err := json.Marshal(seed)
	if err != nil {
		t.Fatalf("marshal seed: %v", err)
	}
	if err := os.WriteFile(seedPath, append(line, '\n'), 0o644); err != nil {
		t.Fatalf("write seed: %v", err)
	}

	tracker := summary.NewTracker()
	hub := stream.NewHub(10 * time.Millisecond)
	alertWriter := summary.NewAlertWriter()
	if err := loadSeedResults(tracker, hub, seedPath, alertWriter, alertPath); err != nil {
		t.Fatalf("load seed: %v", err)
	}

	snapshot := tracker.Snapshot()
	bucket, ok := snapshot.ByType[model.AttackTypeUnknown]
	if !ok {
		t.Fatalf("expected normalized unknown anomaly bucket, got %#v", snapshot.ByType)
	}
	if bucket.Count != 1 || bucket.Recent[0].AttackType != model.AttackTypeUnknown {
		t.Fatalf("expected normalized recent record, got %#v", bucket)
	}

	alertData, err := os.ReadFile(alertPath)
	if err != nil {
		t.Fatalf("read alert log: %v", err)
	}
	var logged model.InferResult
	if err := json.Unmarshal(alertData, &logged); err != nil {
		t.Fatalf("unmarshal alert log: %v", err)
	}
	if logged.AttackType != model.AttackTypeUnknown {
		t.Fatalf("expected alert log attack_type %q, got %q", model.AttackTypeUnknown, logged.AttackType)
	}
}
