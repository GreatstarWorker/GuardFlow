package main

import (
	"context"
	"encoding/json"
	"errors"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"sync"
	"testing"
	"time"

	"github.com/google/gopacket"
	"github.com/google/gopacket/layers"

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

type recordingPublisher struct {
	mu          sync.Mutex
	rawCount    int
	parsedCount int
}

func (r *recordingPublisher) PublishRaw(model.RawPacket) error {
	r.mu.Lock()
	r.rawCount++
	r.mu.Unlock()
	return nil
}

func (r *recordingPublisher) PublishParsed(model.FlowRecord) error {
	r.mu.Lock()
	r.parsedCount++
	r.mu.Unlock()
	return nil
}

type preloadedHandle struct {
	once    sync.Once
	packets chan gopacket.Packet
}

func (s *preloadedHandle) Packets() <-chan gopacket.Packet { return s.packets }
func (s *preloadedHandle) Close() error {
	s.once.Do(func() { close(s.packets) })
	return nil
}

type preloadedCapture struct {
	handle *preloadedHandle
}

func (p *preloadedCapture) OpenLive(string, int32, bool, time.Duration) (capture.PacketHandle, error) {
	return p.handle, nil
}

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

func TestStopThenStartRestartsCollector(t *testing.T) {
	stateMgr := state.NewManager()
	summaryTracker := summary.NewTracker()
	hub := stream.NewHub(10 * time.Millisecond)
	control := capture.NewController()
	control.Pause()

	var runCancel context.CancelFunc
	var runWg sync.WaitGroup

	captureStub := &stubCapture{called: make(chan struct{})}
	collector := capture.NewCollector("test0", stubPublisher{}, control, captureStub)

	// Track when the collector goroutine exits.
	collectorDone := make(chan struct{})

	server := api.NewServer(stateMgr, summaryTracker, hub)
	server.RegisterStart(func() error {
		if runCancel != nil {
			return errors.New("already running")
		}
		runCtx, rc := context.WithCancel(context.Background())
		control.Resume()
		runWg.Add(1)
		go func() {
			defer runWg.Done()
			_ = collector.Run(runCtx)
			close(collectorDone)
		}()
		runCancel = rc
		return nil
	})
	server.RegisterStop(func() error {
		control.Pause()
		if runCancel == nil {
			return errors.New("not running")
		}
		runCancel()
		runWg.Wait()
		runCancel = nil
		return nil
	})

	// --- First cycle: collector goroutine should stay alive ---
	req := httptest.NewRequest(http.MethodPost, "/api/detect/start", nil)
	rec := httptest.NewRecorder()
	server.Routes().ServeHTTP(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("1st start: expected 200, got %d", rec.Code)
	}

	select {
	case <-captureStub.called:
	case <-time.After(500 * time.Millisecond):
		t.Fatal("1st start: expected collector to open capture device")
	}

	// Goroutine must still be running (blocked in select loop on Packets/ticker).
	select {
	case <-collectorDone:
		t.Fatal("1st start: collector goroutine exited unexpectedly while context was still alive")
	default:
	}

	// --- Stop: cancel runCtx → goroutine should exit after flush ---
	req = httptest.NewRequest(http.MethodPost, "/api/detect/stop", nil)
	rec = httptest.NewRecorder()
	server.Routes().ServeHTTP(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("stop: expected 200, got %d", rec.Code)
	}

	select {
	case <-collectorDone:
	case <-time.After(500 * time.Millisecond):
		t.Fatal("stop: expected collector goroutine to exit after ctx cancel")
	}

	// --- Second cycle: verify collector restarts and stays alive ---
	// A fresh per-run context is created, so the goroutine must block in the
	// select loop. With the old buggy code, a cancelled ctx was reused and
	// the goroutine exited immediately.
	captureStub2 := &stubCapture{called: make(chan struct{})}
	collector2 := capture.NewCollector("test0", stubPublisher{}, control, captureStub2)
	collector2Done := make(chan struct{})

	server.RegisterStart(func() error {
		if runCancel != nil {
			return errors.New("already running")
		}
		runCtx, rc := context.WithCancel(context.Background())
		control.Resume()
		runWg.Add(1)
		go func() {
			defer runWg.Done()
			_ = collector2.Run(runCtx)
			close(collector2Done)
		}()
		runCancel = rc
		return nil
	})

	req = httptest.NewRequest(http.MethodPost, "/api/detect/start", nil)
	rec = httptest.NewRecorder()
	server.Routes().ServeHTTP(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("2nd start: expected 200, got %d", rec.Code)
	}

	// OpenLive must be called for the second start.
	select {
	case <-captureStub2.called:
	case <-time.After(500 * time.Millisecond):
		t.Fatal("2nd start: expected OpenLive to be called")
	}

	// The goroutine must stay alive to process packets. With the bug, the
	// cancelled ctx causes Run() to return immediately after opening the
	// device. After the fix, a fresh per-run context keeps the goroutine
	// blocked in the select loop.
	select {
	case <-collector2Done:
		t.Fatal("2nd start: collector goroutine exited immediately — cancelled ctx was reused")
	case <-time.After(200 * time.Millisecond):
		// Goroutine is still running — this is the expected behavior after the fix.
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

func TestStopTriggersCollectorFlush(t *testing.T) {
	// Build a TCP SYN packet — no FIN/RST, so upsertSession does not complete
	// the flow. Only flushAll (triggered by ctx.Done on stop) publishes it
	// via PublishParsed.
	ipLayer := &layers.IPv4{
		SrcIP:    net.IPv4(10, 0, 0, 1),
		DstIP:    net.IPv4(10, 0, 0, 2),
		Protocol: layers.IPProtocolTCP,
		Version:  4,
		IHL:      5,
		TTL:      64,
	}
	tcpLayer := &layers.TCP{
		SrcPort: layers.TCPPort(12345),
		DstPort: layers.TCPPort(80),
		SYN:     true,
		Seq:     1000,
		Window:  65535,
	}
	tcpLayer.SetNetworkLayerForChecksum(ipLayer)
	buf := gopacket.NewSerializeBuffer()
	opts := gopacket.SerializeOptions{FixLengths: true, ComputeChecksums: true}
	if err := gopacket.SerializeLayers(buf, opts, ipLayer, tcpLayer); err != nil {
		t.Fatalf("serialize layers: %v", err)
	}
	synPkt := gopacket.NewPacket(buf.Bytes(), layers.LayerTypeIPv4, gopacket.Default)

	// Buffered channel so the packet is ready before Run enters the select loop.
	packets := make(chan gopacket.Packet, 1)
	packets <- synPkt

	stateMgr := state.NewManager()
	summaryTracker := summary.NewTracker()
	hub := stream.NewHub(10 * time.Millisecond)
	control := capture.NewController()
	control.Pause()

	pub := &recordingPublisher{}
	captureSrc := &preloadedCapture{handle: &preloadedHandle{packets: packets}}
	collector := capture.NewCollector("test0", pub, control, captureSrc)

	collectorDone := make(chan struct{})
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	server := api.NewServer(stateMgr, summaryTracker, hub)
	server.RegisterStart(func() error {
		control.Resume()
		go func() {
			_ = collector.Run(ctx)
			close(collectorDone)
		}()
		return nil
	})
	server.RegisterStop(func() error {
		control.Pause()
		cancel()
		return nil
	})

	// Start: collector picks up the SYN packet, PublishRaw is called.
	req := httptest.NewRequest(http.MethodPost, "/api/detect/start", nil)
	rec := httptest.NewRecorder()
	server.Routes().ServeHTTP(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("start: expected 200, got %d", rec.Code)
	}

	// Wait briefly for the packet to be processed.
	time.Sleep(50 * time.Millisecond)

	pub.mu.Lock()
	rawBefore := pub.rawCount
	parsedBefore := pub.parsedCount
	pub.mu.Unlock()

	if rawBefore < 1 {
		t.Fatalf("expected PublishRaw to be called, got raw=%d", rawBefore)
	}
	if parsedBefore != 0 {
		t.Fatalf("expected no PublishParsed before stop (no FIN/RST), got parsed=%d", parsedBefore)
	}

	// Stop: ctx.Done triggers flushAll → PublishParsed.
	req = httptest.NewRequest(http.MethodPost, "/api/detect/stop", nil)
	rec = httptest.NewRecorder()
	server.Routes().ServeHTTP(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("stop: expected 200, got %d", rec.Code)
	}

	select {
	case <-collectorDone:
	case <-time.After(500 * time.Millisecond):
		t.Fatal("expected collector goroutine to exit after stop")
	}

	pub.mu.Lock()
	parsedAfter := pub.parsedCount
	pub.mu.Unlock()

	if parsedAfter < 1 {
		t.Fatalf("expected PublishParsed to be called by flushAll on stop, got parsed=%d", parsedAfter)
	}
}
