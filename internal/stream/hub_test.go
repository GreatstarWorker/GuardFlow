package stream

import (
	"bytes"
	"context"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/GreatstarWorker/GuardFlow/internal/model"
)

type flushRecorder struct {
	header  http.Header
	buffer  bytes.Buffer
	mu      sync.Mutex
	flushed int
	status  int
}

func newFlushRecorder() *flushRecorder {
	return &flushRecorder{header: http.Header{}, status: http.StatusOK}
}

func (f *flushRecorder) Header() http.Header {
	return f.header
}

func (f *flushRecorder) Write(data []byte) (int, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.buffer.Write(data)
}

func (f *flushRecorder) WriteHeader(status int) {
	f.status = status
}

func (f *flushRecorder) Flush() {
	f.flushed++
}

func (f *flushRecorder) String() string {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.buffer.String()
}

type errorWriter struct{}

type noFlusherWriter struct {
	header http.Header
	status int
}

func (errorWriter) Header() http.Header {
	return http.Header{}
}

func (errorWriter) Write([]byte) (int, error) {
	return 0, io.ErrUnexpectedEOF
}

func (errorWriter) WriteHeader(int) {}

func (w *noFlusherWriter) Header() http.Header {
	if w.header == nil {
		w.header = http.Header{}
	}
	return w.header
}

func (w *noFlusherWriter) Write(data []byte) (int, error) {
	return len(data), nil
}

func (w *noFlusherWriter) WriteHeader(status int) {
	w.status = status
}

func TestNewHubDefaults(t *testing.T) {
	hub := NewHub(0)
	if hub.heartbeatInterval != 10*time.Second {
		t.Fatalf("expected default heartbeat 10s, got %s", hub.heartbeatInterval)
	}
	if hub.Status() != model.StatusIdle {
		t.Fatalf("expected default status idle, got %q", hub.Status())
	}
	if len(hub.clients) != 0 {
		t.Fatalf("expected no clients, got %d", len(hub.clients))
	}
	if hub.Summary().Total != 0 {
		t.Fatalf("expected empty summary, got total=%d", hub.Summary().Total)
	}
}

func TestHubStatusUpdate(t *testing.T) {
	hub := NewHub(time.Second)
	hub.UpdateStatus(model.StatusRunning)
	if hub.Status() != model.StatusRunning {
		t.Fatalf("expected status running, got %q", hub.Status())
	}
}

func TestHubBroadcastCopiesSummary(t *testing.T) {
	hub := NewHub(time.Second)
	ch := make(chan model.Summary, 1)
	hub.clients[ch] = struct{}{}

	summary := model.Summary{
		Total:   1,
		Anomaly: 1,
		ByType: map[string]model.SummaryBucket{
			"scan": {
				Count: 1,
				Recent: []model.InferResult{
					{ID: "r1"},
				},
			},
		},
	}

	hub.Broadcast(summary)
	select {
	case got := <-ch:
		if got.ByType["scan"].Recent[0].ID != "r1" {
			t.Fatalf("expected id r1, got %q", got.ByType["scan"].Recent[0].ID)
		}
		got.ByType["scan"].Recent[0].ID = "changed"
	case <-time.After(100 * time.Millisecond):
		t.Fatal("expected summary to be broadcast")
	}

	select {
	case got := <-ch:
		if got.ByType["scan"].Recent[0].ID != "r1" {
			t.Fatalf("expected deep copy id r1, got %q", got.ByType["scan"].Recent[0].ID)
		}
	default:
	}

	stored := hub.Summary()
	if stored.ByType["scan"].Recent[0].ID != "r1" {
		t.Fatalf("expected stored summary to keep original id, got %q", stored.ByType["scan"].Recent[0].ID)
	}
}

func TestWriteSSEDataSuccess(t *testing.T) {
	recorder := newFlushRecorder()
	payload := map[string]any{
		"status":  model.StatusRunning,
		"summary": model.Summary{ByType: map[string]model.SummaryBucket{}},
	}

	if err := writeSSEData(recorder, recorder, payload); err != nil {
		t.Fatalf("expected no error, got %v", err)
	}

	data := recorder.String()
	if !strings.HasPrefix(data, "data: ") {
		t.Fatalf("expected data prefix, got %q", data)
	}
	if !strings.HasSuffix(data, "\n\n") {
		t.Fatalf("expected data terminator, got %q", data)
	}

	jsonPart := strings.TrimSuffix(strings.TrimPrefix(data, "data: "), "\n\n")
	var decoded map[string]any
	if err := json.Unmarshal([]byte(jsonPart), &decoded); err != nil {
		t.Fatalf("unmarshal payload: %v", err)
	}
	if decoded["status"] != string(model.StatusRunning) {
		t.Fatalf("expected status running, got %v", decoded["status"])
	}
}

func TestWriteSSEDataError(t *testing.T) {
	err := writeSSEData(errorWriter{}, httptest.NewRecorder(), map[string]any{})
	if err == nil {
		t.Fatalf("expected error, got nil")
	}
	if !strings.HasPrefix(err.Error(), "write sse data prefix:") {
		t.Fatalf("unexpected error: %v", err)
	}
}

func TestWriteSSECommentSuccess(t *testing.T) {
	recorder := newFlushRecorder()
	if err := writeSSEComment(recorder, recorder, "ping"); err != nil {
		t.Fatalf("expected no error, got %v", err)
	}
	data := recorder.String()
	if data != ": ping\n\n" {
		t.Fatalf("expected comment format, got %q", data)
	}
}

func TestWriteSSECommentError(t *testing.T) {
	err := writeSSEComment(errorWriter{}, httptest.NewRecorder(), "ping")
	if err == nil {
		t.Fatalf("expected error, got nil")
	}
	if !strings.HasPrefix(err.Error(), "write sse comment prefix:") {
		t.Fatalf("unexpected error: %v", err)
	}
}

func TestHubServeHTTPRequiresFlusher(t *testing.T) {
	hub := NewHub(time.Second)
	request := httptest.NewRequest(http.MethodGet, "/stream", nil)
	response := &noFlusherWriter{}

	hub.ServeHTTP(response, request)

	if response.status != http.StatusInternalServerError {
		t.Fatalf("expected status 500, got %d", response.status)
	}
}

func TestHubServeHTTPMethodNotAllowed(t *testing.T) {
	hub := NewHub(time.Second)
	request := httptest.NewRequest(http.MethodPost, "/stream", nil)
	response := httptest.NewRecorder()

	hub.ServeHTTP(response, request)

	if response.Code != http.StatusMethodNotAllowed {
		t.Fatalf("expected status 405, got %d", response.Code)
	}
	if body := response.Body.String(); body != "" {
		t.Fatalf("expected empty body, got %q", body)
	}
}

func TestHubServeHTTPInitialEvent(t *testing.T) {
	hub := NewHub(50 * time.Millisecond)
	hub.Broadcast(model.Summary{
		Total:   2,
		Anomaly: 1,
		ByType: map[string]model.SummaryBucket{
			"Attack": {Count: 1, Recent: []model.InferResult{{ID: "seed-1"}}},
		},
	})
	ctx, cancel := context.WithCancel(context.Background())
	request := httptest.NewRequest(http.MethodGet, "/stream", nil).WithContext(ctx)
	recorder := newFlushRecorder()

	done := make(chan struct{})
	go func() {
		hub.ServeHTTP(recorder, request)
		close(done)
	}()

	waitForPrefix(t, recorder, "data: ")
	cancel()

	select {
	case <-done:
	case <-time.After(time.Second):
		t.Fatal("expected handler to exit")
	}

	data := recorder.String()
	lines := strings.Split(strings.TrimSpace(data), "\n")
	if len(lines) == 0 {
		t.Fatal("expected at least one line")
	}
	if !strings.HasPrefix(lines[0], "data: ") {
		t.Fatalf("expected data prefix, got %q", lines[0])
	}
	var payload map[string]any
	if err := json.Unmarshal([]byte(strings.TrimPrefix(lines[0], "data: ")), &payload); err != nil {
		t.Fatalf("unmarshal initial payload: %v", err)
	}
	summary, ok := payload["summary"].(map[string]any)
	if !ok {
		t.Fatalf("expected summary object, got %#v", payload["summary"])
	}
	if summary["total"] != float64(2) {
		t.Fatalf("expected initial summary total=2, got %v", summary["total"])
	}
}

func TestHubServeHTTPHeartbeat(t *testing.T) {
	hub := NewHub(10 * time.Millisecond)
	ctx, cancel := context.WithCancel(context.Background())
	request := httptest.NewRequest(http.MethodGet, "/stream", nil).WithContext(ctx)
	recorder := newFlushRecorder()

	done := make(chan struct{})
	go func() {
		hub.ServeHTTP(recorder, request)
		close(done)
	}()

	waitForSubstring(t, recorder, ": ping\n\n")
	cancel()

	select {
	case <-done:
	case <-time.After(time.Second):
		t.Fatal("expected handler to exit")
	}
}

func TestHubServeHTTPBroadcastEvent(t *testing.T) {
	hub := NewHub(50 * time.Millisecond)
	ctx, cancel := context.WithCancel(context.Background())
	request := httptest.NewRequest(http.MethodGet, "/stream", nil).WithContext(ctx)
	recorder := newFlushRecorder()

	done := make(chan struct{})
	go func() {
		hub.ServeHTTP(recorder, request)
		close(done)
	}()

	waitForPrefix(t, recorder, "data: ")
	hub.UpdateStatus(model.StatusRunning)
	hub.Broadcast(model.Summary{
		Total: 1,
		ByType: map[string]model.SummaryBucket{
			"scan": {Count: 1, Recent: []model.InferResult{{ID: "r1"}}},
		},
	})

	waitForSubstring(t, recorder, "\"status\":\"running\"")
	waitForSubstring(t, recorder, "\"scan\"")

	cancel()

	select {
	case <-done:
	case <-time.After(time.Second):
		t.Fatal("expected handler to exit")
	}
}

func TestHubServeHTTPStatusUpdateEvent(t *testing.T) {
	hub := NewHub(50 * time.Millisecond)
	hub.Broadcast(model.Summary{
		Total:   2,
		Anomaly: 1,
		ByType: map[string]model.SummaryBucket{
			"unknown_anomaly": {Count: 1, Recent: []model.InferResult{{ID: "seed-1"}}},
		},
	})

	ctx, cancel := context.WithCancel(context.Background())
	request := httptest.NewRequest(http.MethodGet, "/stream", nil).WithContext(ctx)
	recorder := newFlushRecorder()

	done := make(chan struct{})
	go func() {
		hub.ServeHTTP(recorder, request)
		close(done)
	}()

	waitForPrefix(t, recorder, "data: ")

	initialData := recorder.String()
	hub.UpdateStatus(model.StatusRunning)

	deadline := time.Now().Add(2 * time.Second)
	for time.Now().Before(deadline) {
		data := recorder.String()
		if strings.Count(data, "data: ") >= 2 && strings.Contains(data, "\"status\":\"running\"") {
			cancel()
			select {
			case <-done:
			case <-time.After(time.Second):
				t.Fatal("expected handler to exit")
			}
			return
		}
		time.Sleep(5 * time.Millisecond)
	}

	cancel()
	select {
	case <-done:
	case <-time.After(time.Second):
		t.Fatal("expected handler to exit")
	}
	t.Fatalf("expected status update event after initial %q, got %q", initialData, recorder.String())
}

func waitForPrefix(t *testing.T, recorder *flushRecorder, prefix string) {
	deadline := time.Now().Add(2 * time.Second)
	for time.Now().Before(deadline) {
		if strings.HasPrefix(recorder.String(), prefix) {
			return
		}
		time.Sleep(5 * time.Millisecond)
	}
	if !strings.HasPrefix(recorder.String(), prefix) {
		t.Fatalf("expected prefix %q, got %q", prefix, recorder.String())
	}
}

func waitForSubstring(t *testing.T, recorder *flushRecorder, substring string) {
	deadline := time.Now().Add(2 * time.Second)
	for time.Now().Before(deadline) {
		if strings.Contains(recorder.String(), substring) {
			return
		}
		time.Sleep(5 * time.Millisecond)
	}
	if !strings.Contains(recorder.String(), substring) {
		t.Fatalf("expected substring %q in %q", substring, recorder.String())
	}
}
