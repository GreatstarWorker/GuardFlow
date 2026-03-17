package kafka

import (
	"encoding/json"
	"errors"
	"fmt"

	"github.com/IBM/sarama"
	"github.com/GreatstarWorker/GuardFlow/internal/model"
)

type Producer struct {
	client      sarama.SyncProducer
	rawTopic    string
	parsedTopic string
}

func NewProducer(brokers []string, rawTopic string, parsedTopic string) (*Producer, error) {
	config := sarama.NewConfig()
	config.Producer.Return.Successes = true
	client, err := sarama.NewSyncProducer(brokers, config)
	if err != nil {
		return nil, fmt.Errorf("create kafka producer: %w", err)
	}
	return &Producer{client: client, rawTopic: rawTopic, parsedTopic: parsedTopic}, nil
}

func (p *Producer) Close() error {
	if p.client == nil {
		return nil
	}
	return p.client.Close()
}

func (p *Producer) PublishRaw(packet model.RawPacket) error {
	return p.publish(p.rawTopic, packet)
}

func (p *Producer) PublishParsed(flow model.FlowRecord) error {
	return p.publish(p.parsedTopic, flow)
}

func (p *Producer) publish(topic string, payload any) error {
	if p.client == nil {
		return errors.New("producer not initialized")
	}
	data, err := json.Marshal(payload)
	if err != nil {
		return fmt.Errorf("marshal payload: %w", err)
	}
	_, _, err = p.client.SendMessage(&sarama.ProducerMessage{
		Topic: topic,
		Value: sarama.ByteEncoder(data),
	})
	if err != nil {
		return fmt.Errorf("send message: %w", err)
	}
	return nil
}
