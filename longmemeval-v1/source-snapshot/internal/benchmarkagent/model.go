package benchmarkagent

import (
	"context"
	"encoding/json"
)

// Model is the reader-model boundary used by the benchmark runner.
type Model interface {
	Complete(context.Context, CompletionRequest) (Completion, error)
}

type CompletionRequest struct {
	Messages []Message
	Tools    []ToolDefinition
}

type Message struct {
	Role             string          `json:"role"`
	Content          *string         `json:"content,omitempty"`
	ToolCalls        []ToolCall      `json:"tool_calls,omitempty"`
	ToolCallID       string          `json:"tool_call_id,omitempty"`
	ReasoningDetails json.RawMessage `json:"reasoning_details,omitempty"`
}

type ToolCall struct {
	ID       string       `json:"id"`
	Type     string       `json:"type"`
	Function FunctionCall `json:"function"`
}

type FunctionCall struct {
	Name      string `json:"name"`
	Arguments string `json:"arguments"`
}

type Completion struct {
	Content          string
	ToolCalls        []ToolCall
	ReasoningDetails json.RawMessage
	Usage            Usage
}

type Usage struct {
	PromptTokens     int `json:"prompt_tokens"`
	CompletionTokens int `json:"completion_tokens"`
	TotalTokens      int `json:"total_tokens"`
}

type ToolDefinition struct {
	Type     string             `json:"type"`
	Function FunctionDefinition `json:"function"`
}

type FunctionDefinition struct {
	Name        string         `json:"name"`
	Description string         `json:"description"`
	Parameters  map[string]any `json:"parameters"`
}

type ToolTrace struct {
	Index     int             `json:"index"`
	ID        string          `json:"id"`
	Name      string          `json:"name"`
	Arguments json.RawMessage `json:"arguments"`
	Result    json.RawMessage `json:"result"`
	Error     string          `json:"error,omitempty"`
	ElapsedMS int64           `json:"elapsed_ms"`
}

type Answer struct {
	CandidateAnswer string      `json:"candidate_answer"`
	ToolCalls       []ToolTrace `json:"tool_calls"`
	Usage           Usage       `json:"usage"`
}

func textMessage(role, content string) Message {
	copy := content
	return Message{Role: role, Content: &copy}
}
