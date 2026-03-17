package stream

import "testing"

func TestStatusStoreInitialValue(t *testing.T) {
	store := NewStatusStore("idle")
	if got := store.Get(); got != "idle" {
		t.Fatalf("expected initial status %q, got %q", "idle", got)
	}
}

func TestStatusStoreSetAndGet(t *testing.T) {
	store := NewStatusStore("idle")
	store.Set("running")
	if got := store.Get(); got != "running" {
		t.Fatalf("expected status %q, got %q", "running", got)
	}
}
