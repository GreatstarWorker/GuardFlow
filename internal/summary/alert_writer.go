package summary

import (
	"bufio"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"sync"

	"github.com/GreatstarWorker/GuardFlow/internal/model"
)

type AlertWriter struct {
	mu sync.Mutex
}

func NewAlertWriter() *AlertWriter {
	return &AlertWriter{}
}

func (w *AlertWriter) AppendJSONL(result model.InferResult, path string) error {
	if path == "" {
		return nil
	}
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return fmt.Errorf("create alert directory: %w", err)
	}

	w.mu.Lock()
	defer w.mu.Unlock()

	file, err := os.OpenFile(path, os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644)
	if err != nil {
		return fmt.Errorf("open alert log: %w", err)
	}
	defer file.Close()

	line, err := json.Marshal(result)
	if err != nil {
		return fmt.Errorf("marshal alert: %w", err)
	}

	writer := bufio.NewWriter(file)
	if _, err := writer.Write(append(line, '\n')); err != nil {
		return fmt.Errorf("write alert: %w", err)
	}
	if err := writer.Flush(); err != nil {
		return fmt.Errorf("flush alert: %w", err)
	}
	return nil
}
