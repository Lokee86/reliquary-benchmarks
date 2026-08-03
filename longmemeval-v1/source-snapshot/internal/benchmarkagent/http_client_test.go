package benchmarkagent

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func TestHTTPClientSendsOpenAICompatibleToolRequest(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(writer http.ResponseWriter, request *http.Request) {
		if request.URL.Path != "/chat/completions" || request.Header.Get("Authorization") != "Bearer secret" {
			t.Fatalf("unexpected request: %s %s", request.URL.Path, request.Header.Get("Authorization"))
		}
		var body chatRequest
		if err := json.NewDecoder(request.Body).Decode(&body); err != nil {
			t.Fatal(err)
		}
		if body.Model != "reader-model" || len(body.Tools) != 3 || body.ToolChoice != "auto" {
			t.Fatalf("unexpected body: %+v", body)
		}
		_ = json.NewEncoder(writer).Encode(map[string]any{
			"choices": []any{map[string]any{"message": map[string]any{
				"content": nil, "reasoning_details": []any{map[string]any{"type": "reasoning.text", "text": "search first"}},
				"tool_calls": []any{map[string]any{
					"id": "call-1", "type": "function", "function": map[string]any{
						"name": "memory_search", "arguments": `{"query":"x"}`}}}}}},
			"usage": map[string]int{"prompt_tokens": 4, "completion_tokens": 2, "total_tokens": 6},
		})
	}))
	defer server.Close()
	client, err := NewHTTPClient(HTTPClientConfig{BaseURL: server.URL, APIKey: "secret",
		Model: "reader-model", Timeout: time.Second})
	if err != nil {
		t.Fatal(err)
	}
	completion, err := client.Complete(context.Background(), CompletionRequest{
		Messages: []Message{textMessage("user", "question")}, Tools: ReadOnlyTools()})
	if err != nil {
		t.Fatal(err)
	}
	if len(completion.ToolCalls) != 1 || completion.ToolCalls[0].Function.Name != "memory_search" || completion.Usage.TotalTokens != 6 {
		t.Fatalf("unexpected completion: %+v", completion)
	}
	if string(completion.ReasoningDetails) == "" || !json.Valid(completion.ReasoningDetails) {
		t.Fatalf("reasoning details were not preserved: %s", completion.ReasoningDetails)
	}
}
