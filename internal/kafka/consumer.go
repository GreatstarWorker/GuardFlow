package kafka

import (
	"context"
	"encoding/json"
	"fmt"

	"github.com/IBM/sarama"
	"github.com/GreatstarWorker/GuardFlow/internal/model"
)

type ResultConsumer struct {
	group   sarama.ConsumerGroup
	topic   string
	handler func(model.InferResult)
}

func NewResultConsumer(brokers []string, groupID string, topic string, handler func(model.InferResult)) (*ResultConsumer, error) {
	config := sarama.NewConfig()
	config.Version = sarama.V2_1_0_0
	config.Consumer.Offsets.Initial = sarama.OffsetNewest
	group, err := sarama.NewConsumerGroup(brokers, groupID, config)
	if err != nil {
		return nil, fmt.Errorf("create consumer group: %w", err)
	}
	return &ResultConsumer{group: group, topic: topic, handler: handler}, nil
}

func (c *ResultConsumer) Close() error {
	return c.group.Close()
}

func (c *ResultConsumer) Start(ctx context.Context) error {
	consumer := &resultHandler{handler: c.handler}
	for {
		if err := c.group.Consume(ctx, []string{c.topic}, consumer); err != nil {
			return fmt.Errorf("consume results: %w", err)
		}
		if ctx.Err() != nil {
			return ctx.Err()
		}
	}
}

type resultHandler struct {
	handler func(model.InferResult)
}

func (h *resultHandler) Setup(sarama.ConsumerGroupSession) error   { return nil }
func (h *resultHandler) Cleanup(sarama.ConsumerGroupSession) error { return nil }

func (h *resultHandler) ConsumeClaim(session sarama.ConsumerGroupSession, claim sarama.ConsumerGroupClaim) error {
	for message := range claim.Messages() {
		var result model.InferResult
		if err := json.Unmarshal(message.Value, &result); err != nil {
			session.MarkMessage(message, "")
			continue
		}
		h.handler(result)
		session.MarkMessage(message, "")
	}
	return nil
}
