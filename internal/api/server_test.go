package api

import (
	"bytes"
	"context"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/GreatstarWorker/GuardFlow/internal/state"
	"github.com/GreatstarWorker/GuardFlow/internal/stream"
	"github.com/GreatstarWorker/GuardFlow/internal/summary"
)

type flushRecorder struct {
	header http.Header
	buffer bytes.Buffer
	mu     sync.Mutex
	status int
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

func (f *flushRecorder) Flush() {}

func (f *flushRecorder) String() string {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.buffer.String()
}

func TestStartEndpointPushesSSEStatusUpdate(t *testing.T) {
	server := NewServer(state.NewManager(), summary.NewTracker(), stream.NewHub(50*time.Millisecond))
	handler := server.Routes()

	ctx, cancel := context.WithCancel(context.Background())
	streamReq := httptest.NewRequest(http.MethodGet, "/api/detect/stream", nil).WithContext(ctx)
	streamRec := newFlushRecorder()

	done := make(chan struct{})
	go func() {
		handler.ServeHTTP(streamRec, streamReq)
		close(done)
	}()

	waitForPrefix(t, streamRec, "data: ")

	startReq := httptest.NewRequest(http.MethodPost, "/api/detect/start", nil)
	startRec := httptest.NewRecorder()
	handler.ServeHTTP(startRec, startReq)

	if startRec.Code != http.StatusOK {
		cancel()
		t.Fatalf("expected start status 200, got %d", startRec.Code)
	}

	waitForSubstring(t, streamRec, "\"status\":\"running\"")

	cancel()
	select {
	case <-done:
	case <-time.After(time.Second):
		t.Fatal("expected stream handler to exit")
	}
}

func waitForPrefix(t *testing.T, recorder *flushRecorder, prefix string) {
	deadline := time.Now().Add(2 * time.Second)
	for time.Now().Before(deadline) {
		if strings.HasPrefix(recorder.String(), prefix) {
			return
		}
		time.Sleep(5 * time.Millisecond)
	}
	t.Fatalf("expected prefix %q, got %q", prefix, recorder.String())
}

func waitForSubstring(t *testing.T, recorder *flushRecorder, substring string) {
	deadline := time.Now().Add(2 * time.Second)
	for time.Now().Before(deadline) {
		if strings.Contains(recorder.String(), substring) {
			return
		}
		time.Sleep(5 * time.Millisecond)
	}
	t.Fatalf("expected substring %q in %q", substring, recorder.String())
}
