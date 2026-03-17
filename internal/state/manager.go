package state

import (
	"errors"
	"sync"

	"github.com/GreatstarWorker/GuardFlow/internal/model"
)

var ErrInvalidTransition = errors.New("invalid state transition")

type Manager struct {
	mu     sync.RWMutex
	status model.DetectStatus
}

func NewManager() *Manager {
	return &Manager{status: model.StatusIdle}
}

func (m *Manager) Status() model.DetectStatus {
	m.mu.RLock()
	defer m.mu.RUnlock()
	return m.status
}

func (m *Manager) SetStatus(next model.DetectStatus) error {
	m.mu.Lock()
	defer m.mu.Unlock()

	current := m.status
	allowed := map[model.DetectStatus][]model.DetectStatus{
		model.StatusIdle:    {model.StatusRunning},
		model.StatusRunning: {model.StatusPaused, model.StatusIdle},
		model.StatusPaused:  {model.StatusRunning, model.StatusIdle},
	}

	for _, candidate := range allowed[current] {
		if candidate == next {
			m.status = next
			return nil
		}
	}
	return ErrInvalidTransition
}
