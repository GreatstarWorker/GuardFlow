package api

import (
	"net/http"
	"time"

	"github.com/GreatstarWorker/GuardFlow/internal/model"
	"github.com/GreatstarWorker/GuardFlow/internal/state"
	"github.com/GreatstarWorker/GuardFlow/internal/stream"
	"github.com/GreatstarWorker/GuardFlow/internal/summary"
)

type Server struct {
	state   *state.Manager
	summary *summary.Tracker
	hub     *stream.Hub
	stopFn  func() error
	startFn func() error
	pauseFn func() error
}

func NewServer(stateMgr *state.Manager, summaryTracker *summary.Tracker, hub *stream.Hub) *Server {
	return &Server{
		state:   stateMgr,
		summary: summaryTracker,
		hub:     hub,
	}
}

func (s *Server) RegisterStart(fn func() error) {
	s.startFn = fn
}

func (s *Server) RegisterPause(fn func() error) {
	s.pauseFn = fn
}

func (s *Server) RegisterStop(fn func() error) {
	s.stopFn = fn
}

func (s *Server) Routes() http.Handler {
	mux := http.NewServeMux()
	mux.Handle("/api/detect/stream", s.hub)
	mux.HandleFunc("/api/detect/start", s.handleStart)
	mux.HandleFunc("/api/detect/pause", s.handlePause)
	mux.HandleFunc("/api/detect/stop", s.handleStop)
	mux.HandleFunc("/api/detect/status", s.handleStatus)
	mux.HandleFunc("/api/detect/summary", s.handleSummary)
	return mux
}

func (s *Server) handleStart(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		handleMethodNotAllowed(w)
		return
	}
	if err := s.state.SetStatus(model.StatusRunning); err != nil {
		writeJSON(w, http.StatusConflict, err.Error(), nil)
		return
	}
	if s.startFn != nil {
		if err := s.startFn(); err != nil {
			writeJSON(w, http.StatusInternalServerError, err.Error(), nil)
			return
		}
	}
	s.hub.UpdateStatus(model.StatusRunning)
	writeJSON(w, http.StatusOK, "", StatusResponse{Status: string(s.state.Status())})
}

func (s *Server) handlePause(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		handleMethodNotAllowed(w)
		return
	}
	if err := s.state.SetStatus(model.StatusPaused); err != nil {
		writeJSON(w, http.StatusConflict, err.Error(), nil)
		return
	}
	if s.pauseFn != nil {
		if err := s.pauseFn(); err != nil {
			writeJSON(w, http.StatusInternalServerError, err.Error(), nil)
			return
		}
	}
	s.hub.UpdateStatus(model.StatusPaused)
	writeJSON(w, http.StatusOK, "", StatusResponse{Status: string(s.state.Status())})
}

func (s *Server) handleStop(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		handleMethodNotAllowed(w)
		return
	}
	if err := s.state.SetStatus(model.StatusIdle); err != nil {
		writeJSON(w, http.StatusConflict, err.Error(), nil)
		return
	}
	if s.stopFn != nil {
		if err := s.stopFn(); err != nil {
			writeJSON(w, http.StatusInternalServerError, err.Error(), nil)
			return
		}
	}
	s.hub.UpdateStatus(model.StatusIdle)
	writeJSON(w, http.StatusOK, "", StatusResponse{Status: string(s.state.Status())})
}

func (s *Server) handleStatus(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		handleMethodNotAllowed(w)
		return
	}
	writeJSON(w, http.StatusOK, "", StatusResponse{Status: string(s.state.Status())})
}

func (s *Server) handleSummary(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		handleMethodNotAllowed(w)
		return
	}
	snapshot := s.summary.Snapshot()
	response := SummaryResponse{
		Total:   snapshot.Total,
		Anomaly: snapshot.Anomaly,
		ByType:  map[string]SummaryBucketResponse{},
	}
	for key, bucket := range snapshot.ByType {
		recent := make([]InferResultRecord, 0, len(bucket.Recent))
		for _, item := range bucket.Recent {
			recent = append(recent, InferResultRecord{
				ID:            item.ID,
				Timestamp:     item.Timestamp.Format(time.RFC3339),
				SrcIP:         item.SrcIP,
				DstIP:         item.DstIP,
				SrcPort:       item.SrcPort,
				DstPort:       item.DstPort,
				Protocol:      item.Protocol,
				AttackType:    item.AttackType,
				Engine1Label:  item.Engine1Label,
				Engine1Score:  item.Engine1Score,
				Engine2Score:  item.Engine2Score,
				FinalDecision: item.FinalDecision,
				Action:        item.Action,
				ReasonCode:    item.ReasonCode,
				IsAttack:      item.IsAttack,
				Score:         item.Score,
			})
		}
		response.ByType[key] = SummaryBucketResponse{Count: bucket.Count, Recent: recent}
	}
	writeJSON(w, http.StatusOK, "", response)
}
