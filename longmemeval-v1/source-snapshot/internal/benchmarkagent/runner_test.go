package benchmarkagent

import (
	"context"
	"strings"
	"testing"
	"time"

	"github.com/Lokee86/continuity-memory/internal/domain"
)

type scriptedModel struct {
	calls int
}

func (model *scriptedModel) Complete(_ context.Context, request CompletionRequest) (Completion, error) {
	model.calls++
	switch model.calls {
	case 1:
		return Completion{ToolCalls: []ToolCall{{ID: "search-1", Type: "function",
			Function: FunctionCall{Name: "memory_search", Arguments: `{"query":"favorite color"}`}}},
			ReasoningDetails: []byte(`[{"type":"reasoning.text","text":"search first"}]`),
			Usage:            Usage{PromptTokens: 10, CompletionTokens: 2, TotalTokens: 12}}, nil
	case 2:
		if len(request.Messages) < 4 || len(request.Messages[len(request.Messages)-2].ReasoningDetails) == 0 {
			panic("reasoning details were not returned to the model")
		}
		if !strings.Contains(*request.Messages[len(request.Messages)-1].Content, "fragment-1") {
			panic("search result was not returned to the model")
		}
		return Completion{ToolCalls: []ToolCall{{ID: "read-1", Type: "function",
			Function: FunctionCall{Name: "memory_read", Arguments: `{"fragment_handle":"fragment-1"}`}}},
			Usage: Usage{PromptTokens: 20, CompletionTokens: 2, TotalTokens: 22}}, nil
	default:
		if !strings.Contains(*request.Messages[len(request.Messages)-1].Content, "blue") {
			panic("source turn was not returned to the model")
		}
		return Completion{Content: "Your favorite color is blue.",
			Usage: Usage{PromptTokens: 30, CompletionTokens: 6, TotalTokens: 36}}, nil
	}
}

type fakeMemory struct{}

func (fakeMemory) Search(_ context.Context, request domain.SearchRequest) ([]domain.Candidate, error) {
	return []domain.Candidate{{Fragment: domain.Fragment{ID: "fragment-1", ConversationID: "session-1",
		StartSequence: 0, EndSequence: 1, Text: request.Query, CreatedAt: time.Now()}, CombinedScore: 1}}, nil
}

func (fakeMemory) Overview(context.Context, domain.SearchRequest) ([]domain.Candidate, error) {
	return nil, nil
}

func (fakeMemory) Read(context.Context, string, int, int) (domain.SourceWindow, error) {
	return domain.SourceWindow{Fragment: domain.Fragment{ID: "fragment-1", ConversationID: "session-1"},
		Turns: []domain.Turn{{ID: "turn-1", ConversationID: "session-1", Role: domain.RoleUser,
			Content: "My favorite color is blue."}}}, nil
}

func TestRunnerExecutesSearchAndReadBeforeAnswer(t *testing.T) {
	model := &scriptedModel{}
	answer, err := (Runner{Model: model, Backend: fakeMemory{}, MaxToolCalls: 4}).Run(
		context.Background(), "2025/01/02", "What is my favorite color?")
	if err != nil {
		t.Fatal(err)
	}
	if answer.CandidateAnswer != "Your favorite color is blue." || len(answer.ToolCalls) != 2 {
		t.Fatalf("unexpected answer: %+v", answer)
	}
	if answer.ToolCalls[0].Name != "memory_search" || answer.ToolCalls[1].Name != "memory_read" {
		t.Fatalf("unexpected trace: %+v", answer.ToolCalls)
	}
	if answer.Usage.TotalTokens != 70 {
		t.Fatalf("unexpected accumulated usage: %+v", answer.Usage)
	}
}
