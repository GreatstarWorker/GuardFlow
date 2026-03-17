package summary

import (
	"bufio"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"

	"github.com/GreatstarWorker/GuardFlow/internal/model"
)

type ResultWriter struct {}

func NewResultWriter() *ResultWriter {
	return &ResultWriter{}
}

func (w *ResultWriter) WriteJSONL(results []model.InferResult, path string) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return fmt.Errorf("create result directory: %w", err)
	}
	file, err := os.Create(path)
	if err != nil {
		return fmt.Errorf("create result log: %w", err)
	}
	defer file.Close()

	writer := bufio.NewWriter(file)
	for _, result := range results {
		line, err := json.Marshal(result)
		if err != nil {
			return fmt.Errorf("marshal result: %w", err)
		}
		if _, err := writer.Write(append(line, '\n')); err != nil {
			return fmt.Errorf("write result: %w", err)
		}
	}
	return writer.Flush()
}
