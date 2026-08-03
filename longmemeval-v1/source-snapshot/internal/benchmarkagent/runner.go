package benchmarkagent

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"time"
)

const DefaultSystemPrompt = "Answer the user's question. The question may depend on previous conversations stored in Continuity. Use the available Continuity tools when recall is needed. Do not invent unavailable details."

type Runner struct {
	Model        Model
	Backend      MemoryBackend
	SystemPrompt string
	MaxToolCalls int
}

func (runner Runner) Run(ctx context.Context, questionDate, question string) (Answer, error) {
	if runner.Model == nil || runner.Backend == nil {
		return Answer{}, errors.New("benchmarkagent: model and memory backend are required")
	}
	if runner.SystemPrompt == "" {
		runner.SystemPrompt = DefaultSystemPrompt
	}
	if runner.MaxToolCalls <= 0 {
		runner.MaxToolCalls = 12
	}
	userPrompt := fmt.Sprintf("Question date: %s\n\nQuestion: %s", questionDate, question)
	messages := []Message{textMessage("system", runner.SystemPrompt), textMessage("user", userPrompt)}
	answer := Answer{ToolCalls: []ToolTrace{}}
	tools := ReadOnlyTools()
	for {
		completion, err := runner.Model.Complete(ctx, CompletionRequest{Messages: messages, Tools: tools})
		if err != nil {
			return answer, err
		}
		answer.Usage.PromptTokens += completion.Usage.PromptTokens
		answer.Usage.CompletionTokens += completion.Usage.CompletionTokens
		answer.Usage.TotalTokens += completion.Usage.TotalTokens
		if len(completion.ToolCalls) == 0 {
			if strings.TrimSpace(completion.Content) == "" {
				return answer, errors.New("benchmarkagent: reader returned neither an answer nor a tool call")
			}
			answer.CandidateAnswer = completion.Content
			return answer, nil
		}
		if len(answer.ToolCalls)+len(completion.ToolCalls) > runner.MaxToolCalls {
			return answer, fmt.Errorf("benchmarkagent: reader exceeded %d tool calls", runner.MaxToolCalls)
		}
		assistant := Message{Role: "assistant", ToolCalls: completion.ToolCalls,
			ReasoningDetails: append(json.RawMessage(nil), completion.ReasoningDetails...)}
		if completion.Content != "" {
			content := completion.Content
			assistant.Content = &content
		}
		messages = append(messages, assistant)
		for _, call := range completion.ToolCalls {
			trace, content := runner.execute(ctx, len(answer.ToolCalls)+1, call)
			answer.ToolCalls = append(answer.ToolCalls, trace)
			messages = append(messages, Message{Role: "tool", Content: &content, ToolCallID: call.ID})
		}
	}
}

func (runner Runner) execute(ctx context.Context, index int, call ToolCall) (ToolTrace, string) {
	started := time.Now()
	arguments := []byte(call.Function.Arguments)
	result, err := CallTool(ctx, runner.Backend, call.Function.Name, arguments)
	var payload []byte
	if err != nil {
		payload, _ = json.Marshal(map[string]string{"error": err.Error()})
	} else {
		payload, err = json.Marshal(result)
		if err != nil {
			payload, _ = json.Marshal(map[string]string{"error": err.Error()})
		}
	}
	trace := ToolTrace{Index: index, ID: call.ID, Name: call.Function.Name,
		Arguments: safeRaw(arguments), Result: append(json.RawMessage(nil), payload...),
		ElapsedMS: time.Since(started).Milliseconds()}
	if err != nil {
		trace.Error = err.Error()
	}
	return trace, string(payload)
}

func safeRaw(value []byte) json.RawMessage {
	if json.Valid(value) {
		return append(json.RawMessage(nil), value...)
	}
	encoded, _ := json.Marshal(string(value))
	return encoded
}
