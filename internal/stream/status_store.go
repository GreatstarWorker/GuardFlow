package stream

import "sync"

type StatusStore struct {
	mu     sync.RWMutex
	status string
}

func NewStatusStore(initial string) *StatusStore {
	return &StatusStore{status: initial}
}

func (s *StatusStore) Set(status string) {
	s.mu.Lock()
	s.status = status
	s.mu.Unlock()
}

func (s *StatusStore) Get() string {
	s.mu.RLock()
	value := s.status
	s.mu.RUnlock()
	return value
}
