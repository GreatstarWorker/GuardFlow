package summary

import (
	"sync"

	"github.com/GreatstarWorker/GuardFlow/internal/model"
)

type Tracker struct {
	mu      sync.RWMutex
	summary model.Summary
	results []model.InferResult
}

func NewTracker() *Tracker {
	return &Tracker{summary: model.Summary{ByType: map[string]model.SummaryBucket{}}}
}

func (t *Tracker) Snapshot() model.Summary {
	t.mu.RLock()
	snapshot := copySummary(t.summary)
	t.mu.RUnlock()
	return snapshot
}

func (t *Tracker) Results() []model.InferResult {
	t.mu.RLock()
	results := make([]model.InferResult, len(t.results))
	copy(results, t.results)
	t.mu.RUnlock()
	return results
}

func (t *Tracker) Update(result model.InferResult) model.Summary {
	t.mu.Lock()
	updated := copySummary(t.summary)
	updated.Total++
	if result.IsAlerting() {
		updated.Anomaly++
		bucketKey := result.BucketKey()
		bucket := updated.ByType[bucketKey]
		recent := append([]model.InferResult{result}, bucket.Recent...)
		if len(recent) > 5 {
			recent = recent[:5]
		}
		updated.ByType[bucketKey] = model.SummaryBucket{
			Count:  bucket.Count + 1,
			Recent: recent,
		}
	}
	results := append([]model.InferResult{}, t.results...)
	results = append(results, result)
	t.results = results
	t.summary = updated
	t.mu.Unlock()
	return updated
}

func copySummary(input model.Summary) model.Summary {
	copyByType := make(map[string]model.SummaryBucket, len(input.ByType))
	for key, bucket := range input.ByType {
		recent := make([]model.InferResult, len(bucket.Recent))
		copy(recent, bucket.Recent)
		copyByType[key] = model.SummaryBucket{
			Count:  bucket.Count,
			Recent: recent,
		}
	}
	return model.Summary{
		Total:   input.Total,
		Anomaly: input.Anomaly,
		ByType:  copyByType,
	}
}
