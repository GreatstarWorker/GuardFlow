package capture

import (
	"sync"
	"testing"
)

func TestControllerInitialState(t *testing.T) {
	controller := NewController()
	if controller.IsPaused() {
		t.Fatal("expected controller to start unpaused")
	}
}

func TestControllerPauseResume(t *testing.T) {
	controller := NewController()
	controller.Pause()
	if !controller.IsPaused() {
		t.Fatal("expected controller to be paused")
	}
	controller.Resume()
	if controller.IsPaused() {
		t.Fatal("expected controller to be resumed")
	}
}

func TestControllerConcurrentAccess(t *testing.T) {
	controller := NewController()
	var wg sync.WaitGroup

	for i := 0; i < 50; i++ {
		wg.Add(3)
		go func() {
			defer wg.Done()
			controller.Pause()
		}()
		go func() {
			defer wg.Done()
			controller.Resume()
		}()
		go func() {
			defer wg.Done()
			_ = controller.IsPaused()
		}()
	}

	wg.Wait()
}
