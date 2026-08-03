package main

import (
	"time"

	"github.com/Lokee86/continuity-memory/internal/benchmarkagent"
)

type agentSettings struct {
	Prepared           string
	Ingested           string
	Output             string
	EnvFile            string
	Case               string
	ReaderBaseURL      string
	ReaderModel        string
	ContinuityRevision string
	Workers            int
	Limit              int
	MaxToolCalls       int
	MaxOutputTokens    int
	CaseTimeout        time.Duration
	ReaderTimeout      time.Duration
	ReaderRetries      int
	ReaderRetryDelay   time.Duration
	Force              bool
}

type agentCaseSelection struct {
	Ordinal    int    `json:"ordinal"`
	QuestionID string `json:"question_id"`
}

type agentRunManifest struct {
	SchemaVersion      int                             `json:"schema_version"`
	RunID              string                          `json:"run_id"`
	DatasetRevision    string                          `json:"dataset_revision"`
	DatasetSHA256      string                          `json:"dataset_sha256"`
	ReaderSHA256       string                          `json:"reader_sha256"`
	ContinuityRevision string                          `json:"continuity_revision"`
	ReaderModel        string                          `json:"reader_model"`
	ReaderBaseURL      string                          `json:"reader_base_url"`
	EmbeddingModel     string                          `json:"embedding_model"`
	EmbeddingBaseURL   string                          `json:"embedding_base_url"`
	Workers            int                             `json:"workers"`
	MaxToolCalls       int                             `json:"max_tool_calls"`
	MaxOutputTokens    int                             `json:"max_output_tokens"`
	CaseTimeout        string                          `json:"case_timeout"`
	ReaderTimeout      string                          `json:"reader_timeout"`
	ReaderRetries      int                             `json:"reader_retries"`
	ReaderRetryDelay   string                          `json:"reader_retry_delay"`
	SystemPrompt       string                          `json:"system_prompt"`
	Tools              []benchmarkagent.ToolDefinition `json:"tools"`
	StartedAt          time.Time                       `json:"started_at"`
	CompletedAt        time.Time                       `json:"completed_at,omitempty"`
	Cases              int                             `json:"cases"`
	SelectedCases      []agentCaseSelection            `json:"selected_cases"`
	Completed          int                             `json:"completed"`
	Failed             int                             `json:"failed"`
}

type agentCaseResult struct {
	SchemaVersion      int                        `json:"schema_version"`
	RunID              string                     `json:"run_id"`
	Ordinal            int                        `json:"ordinal"`
	QuestionID         string                     `json:"question_id"`
	QuestionType       string                     `json:"question_type"`
	QuestionDate       string                     `json:"question_date"`
	CandidateAnswer    string                     `json:"candidate_answer,omitempty"`
	ReaderModel        string                     `json:"reader_model"`
	ContinuityRevision string                     `json:"continuity_revision"`
	Archive            string                     `json:"archive"`
	ToolCalls          []benchmarkagent.ToolTrace `json:"tool_calls"`
	ToolCallCount      int                        `json:"tool_call_count"`
	Usage              benchmarkagent.Usage       `json:"usage"`
	StartedAt          time.Time                  `json:"started_at"`
	CompletedAt        time.Time                  `json:"completed_at"`
	ElapsedMS          int64                      `json:"elapsed_ms"`
	Status             string                     `json:"status"`
	Error              string                     `json:"error,omitempty"`
	Reused             bool                       `json:"-"`
}

type agentRunSummary struct {
	RunID     string `json:"run_id"`
	Output    string `json:"output"`
	Cases     int    `json:"cases"`
	Completed int    `json:"completed"`
	Failed    int    `json:"failed"`
	Reused    int    `json:"reused"`
	ToolCalls int    `json:"tool_calls"`
	Elapsed   string `json:"elapsed"`
}
