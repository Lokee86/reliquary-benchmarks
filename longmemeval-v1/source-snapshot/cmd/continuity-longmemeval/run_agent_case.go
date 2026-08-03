package main

import (
	"context"
	"fmt"
	"os"
	"path/filepath"
	"time"

	"github.com/Lokee86/continuity-memory/internal/benchmarkagent"
	"github.com/Lokee86/continuity-memory/internal/bootstrap"
	"github.com/Lokee86/continuity-memory/internal/config"
	"github.com/Lokee86/continuity-memory/internal/longmemeval"
)

func runAgentCase(parent context.Context, base config.Config, settings agentSettings,
	ingested ingestionRunManifest, run agentRunManifest, item caseManifest, model benchmarkagent.Model) agentCaseResult {
	ordinal := fmt.Sprintf("%06d", item.Ordinal)
	resultPath := filepath.Join(settings.Output, "results", ordinal+".json")
	if !settings.Force {
		var existing agentCaseResult
		if err := readStrictJSON(resultPath, &existing); err == nil && existing.RunID == run.RunID && existing.Status == "completed" {
			existing.Reused = true
			return existing
		}
	}
	started := time.Now()
	result := agentCaseResult{SchemaVersion: 1, RunID: run.RunID, Ordinal: item.Ordinal,
		QuestionID: item.QuestionID, QuestionType: item.QuestionType, ReaderModel: run.ReaderModel,
		ContinuityRevision: run.ContinuityRevision, Archive: filepath.ToSlash(filepath.Join("archives", ordinal+".cva")),
		ToolCalls: []benchmarkagent.ToolTrace{}, StartedAt: time.Now().UTC(), Status: "failed"}
	ctx, cancel := context.WithTimeout(parent, settings.CaseTimeout)
	defer cancel()
	var question longmemeval.ReaderCase
	if err := readStrictJSON(filepath.Join(settings.Prepared, "reader", ordinal, "question.json"), &question); err != nil {
		return finishAgentCase(result, started, err)
	}
	result.QuestionDate = question.QuestionDate
	archivePath := filepath.Join(settings.Ingested, "archives", ordinal+".cva")
	if err := verifyAgentArchive(settings.Ingested, archivePath, ordinal, item, ingested); err != nil {
		return finishAgentCase(result, started, err)
	}
	caseConfig := base
	caseConfig.StorePath = archivePath
	caseConfig.EntitlementStatePath = ""
	caseConfig.LicensePath = ""
	caseConfig.ManagedEmbedding = false
	caseConfig.EmbeddingModel = ingested.Model
	caseConfig.EmbeddingDimensions = ingested.Dimensions
	caseConfig.EmbeddingBatchSize = ingested.RequestBatch
	caseConfig.EmbeddingFragmentBatchSize = 1
	caseConfig.EmbeddingConcurrency = 1
	caseConfig.SummarizerModel = ""
	caseConfig.RerankerModel = ""
	caseConfig.ClassifierModel = ""
	runtime, err := bootstrap.Open(caseConfig)
	if err != nil {
		return finishAgentCase(result, started, fmt.Errorf("open case CVA: %w", err))
	}
	closed := false
	defer func() {
		if !closed {
			_ = shutdownBenchmarkRuntime(runtime)
		}
	}()
	stats, err := runtime.App.Stats(ctx)
	if err != nil {
		return finishAgentCase(result, started, fmt.Errorf("read case CVA stats: %w", err))
	}
	if stats.Turns != item.Turns || stats.Fragments == 0 || stats.Embeddings != stats.Fragments {
		return finishAgentCase(result, started, fmt.Errorf("case CVA counts do not match: turns=%d fragments=%d embeddings=%d",
			stats.Turns, stats.Fragments, stats.Embeddings))
	}
	runner := benchmarkagent.Runner{Model: model, Backend: runtime.App,
		SystemPrompt: run.SystemPrompt, MaxToolCalls: run.MaxToolCalls}
	answer, runErr := runner.Run(ctx, question.QuestionDate, question.Question)
	result.CandidateAnswer = answer.CandidateAnswer
	result.ToolCalls = answer.ToolCalls
	result.ToolCallCount = len(answer.ToolCalls)
	result.Usage = answer.Usage
	closeErr := shutdownBenchmarkRuntime(runtime)
	closed = true
	if runErr != nil {
		return finishAgentCase(result, started, runErr)
	}
	if closeErr != nil {
		return finishAgentCase(result, started, fmt.Errorf("close case CVA: %w", closeErr))
	}
	result.Status = "completed"
	return finishAgentCase(result, started, nil)
}

func verifyAgentArchive(ingestedRoot, archivePath, ordinal string, item caseManifest, run ingestionRunManifest) error {
	if _, err := os.Stat(archivePath); err != nil {
		return fmt.Errorf("case CVA unavailable: %w", err)
	}
	var status ingestCaseResult
	if err := readStrictJSON(filepath.Join(ingestedRoot, "status", ordinal+".json"), &status); err != nil {
		return fmt.Errorf("read case CVA status: %w", err)
	}
	if status.Ordinal != item.Ordinal || status.QuestionID != item.QuestionID || status.Model != run.Model || status.Turns != item.Turns {
		return fmt.Errorf("case CVA status does not match selected history")
	}
	return nil
}

func finishAgentCase(result agentCaseResult, started time.Time, err error) agentCaseResult {
	result.CompletedAt = time.Now().UTC()
	result.ElapsedMS = time.Since(started).Milliseconds()
	if err != nil {
		result.Error = err.Error()
		result.Status = "failed"
	}
	return result
}
