package stream

import (
	"encoding/json"
	"fmt"
	"net/http"
	"sync"
	"time"

	"github.com/GreatstarWorker/GuardFlow/internal/model"
)

type Hub struct {
	mu                sync.RWMutex
	clients           map[chan model.Summary]struct{}
	status            model.DetectStatus
	summary           model.Summary
	heartbeatInterval time.Duration
}

func NewHub(heartbeatInterval time.Duration) *Hub {
	if heartbeatInterval <= 0 {
		heartbeatInterval = 10 * time.Second
	}
	return &Hub{
		clients:           map[chan model.Summary]struct{}{},
		status:            model.StatusIdle,
		summary:           model.Summary{ByType: map[string]model.SummaryBucket{}},
		heartbeatInterval: heartbeatInterval,
	}
}

func (h *Hub) Status() model.DetectStatus {
	h.mu.RLock()
	status := h.status
	h.mu.RUnlock()
	return status
}

func (h *Hub) UpdateStatus(status model.DetectStatus) {
	h.mu.Lock()
	h.status = status
	summary := cloneSummary(h.summary)
	clients := make([]chan model.Summary, 0, len(h.clients))
	for ch := range h.clients {
		clients = append(clients, ch)
	}
	h.mu.Unlock()

	for _, ch := range clients {
		statusSummary := cloneSummary(summary)
		select {
		case ch <- statusSummary:
		default:
		}
	}
}

func (h *Hub) Summary() model.Summary {
	h.mu.RLock()
	summary := cloneSummary(h.summary)
	h.mu.RUnlock()
	return summary
}

func (h *Hub) Broadcast(summary model.Summary) {
	copySummary := cloneSummary(summary)
	h.mu.Lock()
	h.summary = copySummary
	clients := make([]chan model.Summary, 0, len(h.clients))
	for ch := range h.clients {
		clients = append(clients, ch)
	}
	h.mu.Unlock()

	for _, ch := range clients {
		broadcastSummary := cloneSummary(copySummary)
		select {
		case ch <- broadcastSummary:
		default:
		}
	}
}

func cloneSummary(summary model.Summary) model.Summary {
	byType := make(map[string]model.SummaryBucket, len(summary.ByType))
	for key, bucket := range summary.ByType {
		recent := make([]model.InferResult, len(bucket.Recent))
		copy(recent, bucket.Recent)
		byType[key] = model.SummaryBucket{Count: bucket.Count, Recent: recent}
	}
	return model.Summary{
		Total:   summary.Total,
		Anomaly: summary.Anomaly,
		ByType:  byType,
	}
}

func (h *Hub) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		w.WriteHeader(http.StatusMethodNotAllowed)
		return
	}

	flusher, ok := w.(http.Flusher)
	if !ok {
		w.WriteHeader(http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("Connection", "keep-alive")

	ch := make(chan model.Summary, 5)
	h.mu.Lock()
	h.clients[ch] = struct{}{}
	h.mu.Unlock()

	defer func() {
		h.mu.Lock()
		delete(h.clients, ch)
		h.mu.Unlock()
		close(ch)
	}()

	ticker := time.NewTicker(h.heartbeatInterval)
	defer ticker.Stop()

	initial := h.Status()
	initialPayload := map[string]any{
		"status":  initial,
		"summary": h.Summary(),
	}
	if err := writeSSEData(w, flusher, initialPayload); err != nil {
		return
	}

	for {
		select {
		case <-r.Context().Done():
			return
		case <-ticker.C:
			if err := writeSSEComment(w, flusher, "ping"); err != nil {
				return
			}
		case summary := <-ch:
			status := h.Status()
			payload := map[string]any{
				"status":  status,
				"summary": summary,
			}
			if err := writeSSEData(w, flusher, payload); err != nil {
				return
			}
		}
	}
}

func writeSSEData(w http.ResponseWriter, flusher http.Flusher, payload map[string]any) error {
	data, err := json.Marshal(payload)
	if err != nil {
		return fmt.Errorf("marshal sse payload: %w", err)
	}
	if _, err := w.Write([]byte("data: ")); err != nil {
		return fmt.Errorf("write sse data prefix: %w", err)
	}
	if _, err := w.Write(data); err != nil {
		return fmt.Errorf("write sse data body: %w", err)
	}
	if _, err := w.Write([]byte("\n\n")); err != nil {
		return fmt.Errorf("write sse data terminator: %w", err)
	}
	flusher.Flush()
	return nil
}

func writeSSEComment(w http.ResponseWriter, flusher http.Flusher, comment string) error {
	if _, err := w.Write([]byte(": ")); err != nil {
		return fmt.Errorf("write sse comment prefix: %w", err)
	}
	if _, err := w.Write([]byte(comment)); err != nil {
		return fmt.Errorf("write sse comment body: %w", err)
	}
	if _, err := w.Write([]byte("\n\n")); err != nil {
		return fmt.Errorf("write sse comment terminator: %w", err)
	}
	flusher.Flush()
	return nil
}
