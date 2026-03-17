package state

import (
	"errors"
	"testing"

	"github.com/GreatstarWorker/GuardFlow/internal/model"
)

func TestManagerInitialStatus(t *testing.T) {
	manager := NewManager()

	if manager.Status() != model.StatusIdle {
		t.Fatalf("expected initial status %q, got %q", model.StatusIdle, manager.Status())
	}
}

func TestManagerValidTransitions(t *testing.T) {
	tests := []struct {
		name      string
		setup     []model.DetectStatus
		next      model.DetectStatus
		expected  model.DetectStatus
	}{
		{
			name:     "idle to running",
			setup:    nil,
			next:     model.StatusRunning,
			expected: model.StatusRunning,
		},
		{
			name:     "running to paused",
			setup:    []model.DetectStatus{model.StatusRunning},
			next:     model.StatusPaused,
			expected: model.StatusPaused,
		},
		{
			name:     "running to idle",
			setup:    []model.DetectStatus{model.StatusRunning},
			next:     model.StatusIdle,
			expected: model.StatusIdle,
		},
		{
			name:     "paused to running",
			setup:    []model.DetectStatus{model.StatusRunning, model.StatusPaused},
			next:     model.StatusRunning,
			expected: model.StatusRunning,
		},
		{
			name:     "paused to idle",
			setup:    []model.DetectStatus{model.StatusRunning, model.StatusPaused},
			next:     model.StatusIdle,
			expected: model.StatusIdle,
		},
	}

	for _, test := range tests {
		test := test
		t.Run(test.name, func(t *testing.T) {
			manager := NewManager()
			for _, status := range test.setup {
				if err := manager.SetStatus(status); err != nil {
					t.Fatalf("setup failed: %v", err)
				}
			}

			if err := manager.SetStatus(test.next); err != nil {
				t.Fatalf("expected valid transition, got error: %v", err)
			}

			if manager.Status() != test.expected {
				t.Fatalf("expected status %q, got %q", test.expected, manager.Status())
			}
		})
	}
}

func TestManagerInvalidTransitions(t *testing.T) {
	tests := []struct {
		name     string
		setup    []model.DetectStatus
		next     model.DetectStatus
		current  model.DetectStatus
	}{
		{
			name:    "idle to paused",
			setup:   nil,
			next:    model.StatusPaused,
			current: model.StatusIdle,
		},
		{
			name:    "running to running",
			setup:   []model.DetectStatus{model.StatusRunning},
			next:    model.StatusRunning,
			current: model.StatusRunning,
		},
		{
			name:    "paused to paused",
			setup:   []model.DetectStatus{model.StatusRunning, model.StatusPaused},
			next:    model.StatusPaused,
			current: model.StatusPaused,
		},
	}

	for _, test := range tests {
		test := test
		t.Run(test.name, func(t *testing.T) {
			manager := NewManager()
			for _, status := range test.setup {
				if err := manager.SetStatus(status); err != nil {
					t.Fatalf("setup failed: %v", err)
				}
			}

			err := manager.SetStatus(test.next)
			if !errors.Is(err, ErrInvalidTransition) {
				t.Fatalf("expected ErrInvalidTransition, got %v", err)
			}

			if manager.Status() != test.current {
				t.Fatalf("expected status %q, got %q", test.current, manager.Status())
			}
		})
	}
}
