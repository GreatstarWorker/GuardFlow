package main

import (
	"bufio"
	"context"
	"encoding/json"
	"errors"
	"log"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"sync"
	"syscall"
	"time"

	"github.com/GreatstarWorker/GuardFlow/internal/api"
	"github.com/GreatstarWorker/GuardFlow/internal/capture"
	"github.com/GreatstarWorker/GuardFlow/internal/kafka"
	"github.com/GreatstarWorker/GuardFlow/internal/model"
	"github.com/GreatstarWorker/GuardFlow/internal/state"
	"github.com/GreatstarWorker/GuardFlow/internal/stream"
	"github.com/GreatstarWorker/GuardFlow/internal/summary"
)

const (
	defaultKafkaAddr         = "localhost:9092"
	defaultRawTopic          = "guardflow.raw.packets"
	defaultParsedTopic       = "guardflow.parsed.flows"
	defaultResultTopic       = "guardflow.infer.results"
	defaultGroupID           = "guardflow-go"
	defaultDevice            = "en0"
	defaultResultLogPath     = "result/result.log"
	defaultAlertLogPath      = "result/alerts.jsonl"
	defaultSummarySeedPath   = ""
	defaultHeartbeatInterval = 10 * time.Second
	defaultConfigPath        = "config.json"
)

func main() {
	configPath := getEnv("CONFIG_PATH", defaultConfigPath)
	config, configErr := loadConfig(configPath)

	kafkaAddr := getEnv("KAFKA_ADDR", configValue(config, configErr, "kafka_addr", defaultKafkaAddr))
	rawTopic := getEnv("KAFKA_RAW_TOPIC", configValue(config, configErr, "raw_topic", defaultRawTopic))
	parsedTopic := getEnv("KAFKA_PARSED_TOPIC", configValue(config, configErr, "parsed_topic", defaultParsedTopic))
	resultTopic := getEnv("KAFKA_RESULT_TOPIC", configValue(config, configErr, "result_topic", defaultResultTopic))
	groupID := getEnv("KAFKA_GROUP_ID", defaultGroupID)
	device := getEnv("CAPTURE_DEVICE", defaultDevice)
	resultLogPath := getEnv("RESULT_LOG_PATH", configValue(config, configErr, "result_log_path", defaultResultLogPath))
	alertLogPath := getEnv("ALERT_LOG_PATH", configValue(config, configErr, "alert_log_path", defaultAlertLogPath))
	summarySeedPath := getEnv("SUMMARY_SEED_PATH", configValue(config, configErr, "summary_seed_path", defaultSummarySeedPath))
	heartbeatInterval := parseDurationEnv("SSE_HEARTBEAT_INTERVAL", configDurationValue(config, configErr, "sse_heartbeat_interval", defaultHeartbeatInterval))
	disableRuntimeServices := parseBoolEnv("DISABLE_RUNTIME_SERVICES", false)

	stateMgr := state.NewManager()
	summaryTracker := summary.NewTracker()
	resultWriter := summary.NewResultWriter()
	alertWriter := summary.NewAlertWriter()
	hub := stream.NewHub(heartbeatInterval)

	control := capture.NewController()
	control.Pause()

	var runCancel context.CancelFunc
	var runWg sync.WaitGroup

	var collector *capture.Collector
	var consumer *kafka.ResultConsumer
	if !disableRuntimeServices {
		producer, err := kafka.NewProducer([]string{kafkaAddr}, rawTopic, parsedTopic)
		if err != nil {
			log.Fatalf("create kafka producer: %v", err)
		}
		defer producer.Close()

		collector = capture.NewCollector(device, producer, control, nil)

		consumer, err = kafka.NewResultConsumer([]string{kafkaAddr}, groupID, resultTopic, func(result model.InferResult) {
			result = model.NormalizeInferResult(result)
			if result.Action == "alert" {
				if err := alertWriter.AppendJSONL(result, alertLogPath); err != nil {
					log.Printf("write alert log: %v", err)
				}
			}
			current := summaryTracker.Update(result)
			hub.Broadcast(current)
		})
		if err != nil {
			log.Fatalf("create kafka consumer: %v", err)
		}
		defer consumer.Close()
	} else {
		log.Println("runtime services disabled; skipping kafka producer, consumer, and collector")
	}

	if summarySeedPath != "" {
		if err := loadSeedResults(summaryTracker, hub, summarySeedPath, alertWriter, alertLogPath); err != nil {
			log.Fatalf("load summary seed: %v", err)
		}
	}

	server := api.NewServer(stateMgr, summaryTracker, hub)
	server.RegisterStart(func() error {
		if runCancel != nil {
			return errors.New("already running")
		}
		runCtx, rc := context.WithCancel(context.Background())
		control.Resume()
		if collector != nil {
			runWg.Add(1)
			go func() {
				defer runWg.Done()
				if err := collector.Run(runCtx); err != nil {
					log.Println("collector stopped:", err)
				}
			}()
		}
		if consumer != nil {
			runWg.Add(1)
			go func() {
				defer runWg.Done()
				if err := consumer.Start(runCtx); err != nil {
					log.Println("consumer stopped:", err)
				}
			}()
		}
		runCancel = rc
		return nil
	})
	server.RegisterPause(func() error {
		control.Pause()
		return nil
	})
	server.RegisterStop(func() error {
		control.Pause()
		if runCancel == nil {
			return errors.New("not running")
		}
		runCancel()
		runWg.Wait()
		runCancel = nil
		if err := resultWriter.WriteJSONL(summaryTracker.Results(), resultLogPath); err != nil {
			return err
		}
		return nil
	})

	hub.UpdateStatus(stateMgr.Status())

	httpServer := &http.Server{Addr: ":8080", Handler: server.Routes()}

	go func() {
		log.Println("server listening on :8080")
		if err := httpServer.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			log.Fatalf("server error: %v", err)
		}
	}()

	signalCh := make(chan os.Signal, 1)
	signal.Notify(signalCh, syscall.SIGINT, syscall.SIGTERM)
	<-signalCh
	if runCancel != nil {
		runCancel()
		runWg.Wait()
	}
	_ = httpServer.Shutdown(context.Background())
}

func getEnv(key, fallback string) string {
	if value := os.Getenv(key); value != "" {
		return value
	}
	return fallback
}

type appConfig struct {
	RawTopic             string `json:"raw_topic"`
	ParsedTopic          string `json:"parsed_topic"`
	ResultTopic          string `json:"result_topic"`
	KafkaAddr            string `json:"kafka_addr"`
	SSEHeartbeatInterval string `json:"sse_heartbeat_interval"`
	ResultLogPath        string `json:"result_log_path"`
	AlertLogPath         string `json:"alert_log_path"`
	SummarySeedPath      string `json:"summary_seed_path"`
}

func loadConfig(path string) (appConfig, error) {
	if path == "" {
		return appConfig{}, nil
	}
	data, err := os.ReadFile(filepath.Clean(path))
	if err != nil {
		if os.IsNotExist(err) {
			return appConfig{}, nil
		}
		return appConfig{}, err
	}
	var cfg appConfig
	if err := json.Unmarshal(data, &cfg); err != nil {
		return appConfig{}, err
	}
	return cfg, nil
}

func configValue(cfg appConfig, cfgErr error, key string, fallback string) string {
	if cfgErr != nil {
		return fallback
	}
	switch key {
	case "raw_topic":
		if cfg.RawTopic != "" {
			return cfg.RawTopic
		}
	case "parsed_topic":
		if cfg.ParsedTopic != "" {
			return cfg.ParsedTopic
		}
	case "result_topic":
		if cfg.ResultTopic != "" {
			return cfg.ResultTopic
		}
	case "kafka_addr":
		if cfg.KafkaAddr != "" {
			return cfg.KafkaAddr
		}
	case "sse_heartbeat_interval":
		if cfg.SSEHeartbeatInterval != "" {
			return cfg.SSEHeartbeatInterval
		}
	case "result_log_path":
		if cfg.ResultLogPath != "" {
			return cfg.ResultLogPath
		}
	case "alert_log_path":
		if cfg.AlertLogPath != "" {
			return cfg.AlertLogPath
		}
	case "summary_seed_path":
		if cfg.SummarySeedPath != "" {
			return cfg.SummarySeedPath
		}
	}
	return fallback
}

func configDurationValue(cfg appConfig, cfgErr error, key string, fallback time.Duration) time.Duration {
	if cfgErr != nil {
		return fallback
	}
	value := configValue(cfg, cfgErr, key, "")
	if value == "" {
		return fallback
	}
	parsed, err := time.ParseDuration(value)
	if err != nil || parsed <= 0 {
		return fallback
	}
	return parsed
}

func parseDurationEnv(key string, fallback time.Duration) time.Duration {
	value := os.Getenv(key)
	if value == "" {
		return fallback
	}
	duration, err := time.ParseDuration(value)
	if err != nil {
		log.Printf("invalid %s=%q, using default %s", key, value, fallback)
		return fallback
	}
	if duration <= 0 {
		log.Printf("invalid %s=%q, using default %s", key, value, fallback)
		return fallback
	}
	return duration
}

func parseBoolEnv(key string, fallback bool) bool {
	value := os.Getenv(key)
	if value == "" {
		return fallback
	}
	switch value {
	case "1", "true", "TRUE", "True", "yes", "YES", "on", "ON":
		return true
	case "0", "false", "FALSE", "False", "no", "NO", "off", "OFF":
		return false
	default:
		log.Printf("invalid %s=%q, using default %t", key, value, fallback)
		return fallback
	}
}

func loadSeedResults(
	tracker *summary.Tracker,
	hub *stream.Hub,
	path string,
	alertWriter *summary.AlertWriter,
	alertLogPath string,
) error {
	file, err := os.Open(filepath.Clean(path))
	if err != nil {
		return err
	}
	defer file.Close()

	scanner := bufio.NewScanner(file)
	scanner.Buffer(make([]byte, 0, 64*1024), 1024*1024)
	for scanner.Scan() {
		line := scanner.Bytes()
		if len(line) == 0 {
			continue
		}
		var result model.InferResult
		if err := json.Unmarshal(line, &result); err != nil {
			return err
		}
		result = model.NormalizeInferResult(result)
		if result.Action == "alert" {
			if err := alertWriter.AppendJSONL(result, alertLogPath); err != nil {
				return err
			}
		}
		current := tracker.Update(result)
		hub.Broadcast(current)
	}
	if err := scanner.Err(); err != nil {
		return err
	}
	return nil
}
