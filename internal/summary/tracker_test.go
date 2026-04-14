package summary

import (
	"testing"
	"time"

	"github.com/GreatstarWorker/GuardFlow/internal/model"
)

func TestTrackerInitialSnapshot(t *testing.T) {
	tracker := NewTracker()

	snapshot := tracker.Snapshot()
	if snapshot.Total != 0 || snapshot.Anomaly != 0 {
		t.Fatalf("expected zero summary, got total=%d anomaly=%d", snapshot.Total, snapshot.Anomaly)
	}
	if len(snapshot.ByType) != 0 {
		t.Fatalf("expected empty ByType, got %d entries", len(snapshot.ByType))
	}

	results := tracker.Results()
	if len(results) != 0 {
		t.Fatalf("expected empty results, got %d", len(results))
	}
}

func TestTrackerUpdateNonAttack(t *testing.T) {
	tracker := NewTracker()
	result := model.InferResult{
		ID:            "flow-1",
		Timestamp:     time.Unix(100, 0),
		SrcIP:         "10.0.0.1",
		DstIP:         "10.0.0.2",
		AttackType:    "normal",
		FinalDecision: "benign",
		Action:        "pass",
		IsAttack:      false,
		Score:         0.1,
	}

	summary := tracker.Update(result)
	if summary.Total != 1 || summary.Anomaly != 0 {
		t.Fatalf("expected total=1 anomaly=0, got total=%d anomaly=%d", summary.Total, summary.Anomaly)
	}
	if len(summary.ByType) != 0 {
		t.Fatalf("expected empty ByType, got %d entries", len(summary.ByType))
	}

	results := tracker.Results()
	if len(results) != 1 || results[0].ID != result.ID {
		t.Fatalf("expected results to include update")
	}
}

func TestTrackerUpdateAttackAndRecentTruncation(t *testing.T) {
	tracker := NewTracker()
	attackType := "dos"
	for i := 0; i < 6; i++ {
		tracker.Update(model.InferResult{
			ID:            "flow-" + string(rune('a'+i)),
			Timestamp:     time.Unix(int64(100+i), 0),
			SrcIP:         "10.0.0.1",
			DstIP:         "10.0.0.2",
			AttackType:    attackType,
			FinalDecision: "known_attack",
			Action:        "block",
			IsAttack:      true,
			Score:         0.9,
		})
	}

	summary := tracker.Snapshot()
	bucket, ok := summary.ByType[attackType]
	if !ok {
		t.Fatalf("expected bucket for %s", attackType)
	}
	if summary.Total != 6 || summary.Anomaly != 6 {
		t.Fatalf("expected total=6 anomaly=6, got total=%d anomaly=%d", summary.Total, summary.Anomaly)
	}
	if bucket.Count != 6 {
		t.Fatalf("expected bucket count=6, got %d", bucket.Count)
	}
	if len(bucket.Recent) != 5 {
		t.Fatalf("expected recent length 5, got %d", len(bucket.Recent))
	}
	if bucket.Recent[0].ID != "flow-f" {
		t.Fatalf("expected most recent flow-f, got %s", bucket.Recent[0].ID)
	}
}

func TestTrackerSnapshotAndResultsAreCopies(t *testing.T) {
	tracker := NewTracker()
	attackType := "scan"
	result := model.InferResult{
		ID:            "flow-1",
		Timestamp:     time.Unix(200, 0),
		SrcIP:         "10.0.0.3",
		DstIP:         "10.0.0.4",
		AttackType:    attackType,
		FinalDecision: "known_attack",
		Action:        "block",
		IsAttack:      true,
		Score:         0.8,
	}
	tracker.Update(result)

	snapshot := tracker.Snapshot()
	bucket := snapshot.ByType[attackType]
	bucket.Recent[0].ID = "mutated"
	snapshot.ByType[attackType] = bucket
	snapshot.Total = 999

	results := tracker.Results()
	results[0].ID = "mutated-result"

	fresh := tracker.Snapshot()
	freshResults := tracker.Results()
	if fresh.Total != 1 {
		t.Fatalf("expected total=1, got %d", fresh.Total)
	}
	if fresh.ByType[attackType].Recent[0].ID != "flow-1" {
		t.Fatalf("expected recent to remain flow-1, got %s", fresh.ByType[attackType].Recent[0].ID)
	}
	if freshResults[0].ID != "flow-1" {
		t.Fatalf("expected results to remain flow-1, got %s", freshResults[0].ID)
	}
}

func TestTrackerCountsAlertAsAnomaly(t *testing.T) {
	tracker := NewTracker()
	result := model.InferResult{
		ID:            "flow-alert",
		Timestamp:     time.Unix(300, 0),
		SrcIP:         "10.0.0.5",
		DstIP:         "10.0.0.6",
		AttackType:    "Unknown",
		FinalDecision: "unknown_suspect",
		Action:        "alert",
		ReasonCode:    "E2_ANOMALY_DETECTED",
		Score:         0.92,
	}

	summary := tracker.Update(result)
	if summary.Total != 1 || summary.Anomaly != 1 {
		t.Fatalf("expected alert to count as anomaly, got total=%d anomaly=%d", summary.Total, summary.Anomaly)
	}
	bucket, ok := summary.ByType["Unknown"]
	if !ok {
		t.Fatal("expected Unknown bucket")
	}
	if bucket.Count != 1 || len(bucket.Recent) != 1 {
		t.Fatalf("expected alert bucket with one record, got count=%d len=%d", bucket.Count, len(bucket.Recent))
	}
}

func TestTrackerFallsBackToFinalDecisionBucketForSuspectAttack(t *testing.T) {
	tracker := NewTracker()
	result := model.InferResult{
		ID:            "flow-suspect",
		Timestamp:     time.Unix(400, 0),
		SrcIP:         "10.0.0.7",
		DstIP:         "10.0.0.8",
		AttackType:    "normal",
		FinalDecision: "suspect_attack",
		Action:        "alert",
		ReasonCode:    "E1_LOW_CONFIDENCE_SUSPECT",
		Score:         0.61,
	}

	summary := tracker.Update(result)
	if summary.Total != 1 || summary.Anomaly != 1 {
		t.Fatalf("expected suspect alert to count as anomaly, got total=%d anomaly=%d", summary.Total, summary.Anomaly)
	}
	bucket, ok := summary.ByType["suspect_attack"]
	if !ok {
		t.Fatal("expected suspect_attack bucket")
	}
	if bucket.Count != 1 || len(bucket.Recent) != 1 {
		t.Fatalf("expected suspect bucket with one record, got count=%d len=%d", bucket.Count, len(bucket.Recent))
	}
	if bucket.Recent[0].ReasonCode != "E1_LOW_CONFIDENCE_SUSPECT" {
		t.Fatalf("expected recent record to retain reason code, got %s", bucket.Recent[0].ReasonCode)
	}
}
