package benchmarkagent

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"time"

	"github.com/Lokee86/continuity-memory/internal/domain"
	"github.com/Lokee86/continuity-memory/internal/mcpserver"
)

type MemoryBackend interface {
	Search(context.Context, domain.SearchRequest) ([]domain.Candidate, error)
	Overview(context.Context, domain.SearchRequest) ([]domain.Candidate, error)
	Read(context.Context, string, int, int) (domain.SourceWindow, error)
}

func ReadOnlyTools() []ToolDefinition {
	searchProperties := map[string]any{
		"query":            map[string]any{"type": "string", "description": "query to retrieve"},
		"limit":            map[string]any{"type": "integer", "description": "maximum results"},
		"conversation_ids": map[string]any{"type": "array", "items": map[string]any{"type": "string"}},
		"after":            map[string]any{"type": "string", "description": "RFC3339 lower time bound"},
		"before":           map[string]any{"type": "string", "description": "RFC3339 upper time bound"},
		"metadata":         map[string]any{"type": "object", "additionalProperties": map[string]any{"type": "string"}},
	}
	searchSchema := map[string]any{"type": "object", "properties": searchProperties,
		"required": []string{"query"}, "additionalProperties": false}
	return []ToolDefinition{
		{Type: "function", Function: FunctionDefinition{Name: "memory_overview",
			Description: "Return a broad list of deterministic conversation summaries and fragment handles. Use this after a host memory hint, then call memory_read for exact evidence.",
			Parameters:  searchSchema}},
		{Type: "function", Function: FunctionDefinition{Name: "memory_search",
			Description: "Deliberate lower-level hybrid lexical/vector retrieval with conversation, time, and metadata filters. Returns navigational summaries and fragment handles; summaries are not evidence, so call memory_read before relying on details.",
			Parameters:  searchSchema}},
		{Type: "function", Function: FunctionDefinition{Name: "memory_read",
			Description: "Read the exact authoritative source window around a fragment handle. Use this to verify any detail suggested by a summary or recall hint.",
			Parameters: map[string]any{"type": "object", "properties": map[string]any{
				"fragment_handle": map[string]any{"type": "string"},
				"before":          map[string]any{"type": "integer"}, "after": map[string]any{"type": "integer"}},
				"required": []string{"fragment_handle"}, "additionalProperties": false}}},
	}
}

func CallTool(ctx context.Context, backend MemoryBackend, name string, arguments []byte) (any, error) {
	switch name {
	case "memory_overview":
		var input mcpserver.SearchInput
		if err := decodeArguments(arguments, &input); err != nil {
			return nil, err
		}
		request, err := searchRequest(input)
		if err != nil {
			return nil, err
		}
		candidates, err := backend.Overview(ctx, request)
		if err != nil {
			return nil, err
		}
		return overviewOutput(input.Query, candidates), nil
	case "memory_search":
		var input mcpserver.SearchInput
		if err := decodeArguments(arguments, &input); err != nil {
			return nil, err
		}
		request, err := searchRequest(input)
		if err != nil {
			return nil, err
		}
		candidates, err := backend.Search(ctx, request)
		if err != nil {
			return nil, err
		}
		return searchOutput(candidates), nil
	case "memory_read":
		var input mcpserver.ReadInput
		if err := decodeArguments(arguments, &input); err != nil {
			return nil, err
		}
		window, err := backend.Read(ctx, input.FragmentHandle, input.Before, input.After)
		if err != nil {
			return nil, err
		}
		return mcpserver.ReadOutput{Fragment: window.Fragment, Turns: window.Turns,
			Note: "These turns are the authoritative source for the fragment."}, nil
	default:
		return nil, fmt.Errorf("benchmarkagent: unsupported tool %q", name)
	}
}

func decodeArguments(arguments []byte, output any) error {
	decoder := json.NewDecoder(bytes.NewReader(arguments))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(output); err != nil {
		return fmt.Errorf("benchmarkagent: decode tool arguments: %w", err)
	}
	return nil
}

func searchRequest(input mcpserver.SearchInput) (domain.SearchRequest, error) {
	after, err := optionalTime(input.After)
	if err != nil {
		return domain.SearchRequest{}, err
	}
	before, err := optionalTime(input.Before)
	if err != nil {
		return domain.SearchRequest{}, err
	}
	return domain.SearchRequest{Query: input.Query, Limit: input.Limit, ConversationIDs: input.ConversationIDs,
		After: after, Before: before, Metadata: input.Metadata}, nil
}

func optionalTime(value string) (*time.Time, error) {
	if value == "" {
		return nil, nil
	}
	parsed, err := time.Parse(time.RFC3339Nano, value)
	if err != nil {
		return nil, err
	}
	return &parsed, nil
}
