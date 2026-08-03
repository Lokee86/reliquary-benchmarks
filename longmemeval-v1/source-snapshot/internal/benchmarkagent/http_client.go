package benchmarkagent

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"strings"
	"time"
)

type HTTPClientConfig struct {
	BaseURL         string
	APIKey          string
	Model           string
	Timeout         time.Duration
	Retries         int
	RetryDelay      time.Duration
	MaxOutputTokens int
}

type HTTPClient struct {
	config HTTPClientConfig
	client *http.Client
}

func NewHTTPClient(config HTTPClientConfig) (*HTTPClient, error) {
	config.BaseURL = strings.TrimRight(strings.TrimSpace(config.BaseURL), "/")
	if config.BaseURL == "" || config.APIKey == "" || config.Model == "" {
		return nil, errors.New("benchmarkagent: reader base URL, API key, and model are required")
	}
	if config.Timeout <= 0 {
		config.Timeout = 10 * time.Minute
	}
	if config.Retries < 0 {
		config.Retries = 0
	}
	if config.RetryDelay <= 0 {
		config.RetryDelay = time.Second
	}
	return &HTTPClient{config: config, client: &http.Client{}}, nil
}

type chatRequest struct {
	Model      string           `json:"model"`
	Messages   []Message        `json:"messages"`
	Tools      []ToolDefinition `json:"tools,omitempty"`
	ToolChoice string           `json:"tool_choice,omitempty"`
	MaxTokens  int              `json:"max_tokens,omitempty"`
}

type chatResponse struct {
	Choices []struct {
		Message struct {
			Content          string          `json:"content"`
			ToolCalls        []ToolCall      `json:"tool_calls"`
			ReasoningDetails json.RawMessage `json:"reasoning_details"`
		} `json:"message"`
	} `json:"choices"`
	Usage Usage `json:"usage"`
}

func (client *HTTPClient) Complete(ctx context.Context, input CompletionRequest) (Completion, error) {
	requestBody := chatRequest{Model: client.config.Model, Messages: input.Messages,
		Tools: input.Tools, ToolChoice: "auto", MaxTokens: client.config.MaxOutputTokens}
	payload, err := json.Marshal(requestBody)
	if err != nil {
		return Completion{}, fmt.Errorf("benchmarkagent: encode reader request: %w", err)
	}
	for attempt := 0; ; attempt++ {
		completion, retry, err := client.do(ctx, payload)
		if err == nil {
			return completion, nil
		}
		if !retry || attempt >= client.config.Retries {
			return Completion{}, err
		}
		delay := client.config.RetryDelay << attempt
		if delay > 30*time.Second {
			delay = 30 * time.Second
		}
		timer := time.NewTimer(delay)
		select {
		case <-ctx.Done():
			timer.Stop()
			return Completion{}, ctx.Err()
		case <-timer.C:
		}
	}
}

func (client *HTTPClient) do(ctx context.Context, payload []byte) (Completion, bool, error) {
	requestCtx, cancel := context.WithTimeout(ctx, client.config.Timeout)
	defer cancel()
	request, err := http.NewRequestWithContext(requestCtx, http.MethodPost,
		client.config.BaseURL+"/chat/completions", bytes.NewReader(payload))
	if err != nil {
		return Completion{}, false, err
	}
	request.Header.Set("Authorization", "Bearer "+client.config.APIKey)
	request.Header.Set("Accept", "application/json")
	request.Header.Set("Content-Type", "application/json")
	response, err := client.client.Do(request)
	if err != nil {
		return Completion{}, true, fmt.Errorf("benchmarkagent: reader request: %w", err)
	}
	defer response.Body.Close()
	body, err := io.ReadAll(io.LimitReader(response.Body, 16<<20))
	if err != nil {
		return Completion{}, false, fmt.Errorf("benchmarkagent: read reader response: %w", err)
	}
	if response.StatusCode < 200 || response.StatusCode >= 300 {
		message := strings.TrimSpace(string(body))
		if len(message) > 2000 {
			message = message[:2000] + "..."
		}
		retry := response.StatusCode == 408 || response.StatusCode == 429 || response.StatusCode >= 500
		return Completion{}, retry, fmt.Errorf("benchmarkagent: reader HTTP %d: %s", response.StatusCode, message)
	}
	var decoded chatResponse
	if err := json.Unmarshal(body, &decoded); err != nil {
		return Completion{}, false, fmt.Errorf("benchmarkagent: decode reader response: %w", err)
	}
	if len(decoded.Choices) == 0 {
		return Completion{}, false, errors.New("benchmarkagent: reader response has no choices")
	}
	message := decoded.Choices[0].Message
	return Completion{Content: strings.TrimSpace(message.Content), ToolCalls: message.ToolCalls,
		ReasoningDetails: append(json.RawMessage(nil), message.ReasoningDetails...), Usage: decoded.Usage}, false, nil
}
