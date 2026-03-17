package capture

import "sync"

type Controller struct {
	mu     sync.RWMutex
	paused bool
}

func NewController() *Controller {
	return &Controller{}
}

func (c *Controller) Pause() {
	c.mu.Lock()
	c.paused = true
	c.mu.Unlock()
}

func (c *Controller) Resume() {
	c.mu.Lock()
	c.paused = false
	c.mu.Unlock()
}

func (c *Controller) IsPaused() bool {
	c.mu.RLock()
	value := c.paused
	c.mu.RUnlock()
	return value
}
