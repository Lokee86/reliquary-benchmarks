package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"time"

	"github.com/Lokee86/continuity-memory/internal/bootstrap"
	"github.com/Lokee86/continuity-memory/internal/config"
	"github.com/Lokee86/continuity-memory/internal/store/cva"
)

type ingestCaseResult struct {
	Ordinal            int       `json:"ordinal"`
	QuestionID         string    `json:"question_id"`
	Model              string    `json:"model"`
	Dimensions         int       `json:"dimensions"`
	Turns              int       `json:"turns"`
	Conversations      int       `json:"conversations"`
	Fragments          int       `json:"fragments"`
	Embeddings         int       `json:"embeddings"`
	EmbeddingProcessed int       `json:"embedding_processed"`
	Bytes              int64     `json:"bytes"`
	Checks             int       `json:"checks"`
	CompletedAt        time.Time `json:"completed_at"`
	ElapsedMS          int64     `json:"elapsed_ms"`
	Reused             bool      `json:"reused"`
}

func ingestPreparedCase(ctx context.Context, base config.Config, settings ingestSettings, prepared datasetManifest, item caseManifest) (ingestCaseResult, error) {
	ordinal := fmt.Sprintf("%06d", item.Ordinal)
	archivePath := filepath.Join(settings.Output, "archives", ordinal+".cva")
	statusPath := filepath.Join(settings.Output, "status", ordinal+".json")
	if result, ok, err := reusableIngestedCase(ctx, archivePath, statusPath, settings.Model, item); err != nil {
		return ingestCaseResult{}, err
	} else if ok {
		return result, nil
	}

	partialPath := archivePath + ".partial"
	if err := os.RemoveAll(partialPath); err != nil {
		return ingestCaseResult{}, fmt.Errorf("remove stale partial CVA: %w", err)
	}
	caseConfig := base
	caseConfig.StorePath = partialPath
	caseConfig.EntitlementStatePath = ""
	caseConfig.LicensePath = ""
	caseConfig.ManagedEmbedding = false
	caseConfig.EmbeddingModel = settings.Model
	caseConfig.EmbeddingDimensions = settings.Dimensions
	caseConfig.EmbeddingBatchSize = settings.RequestBatch
	caseConfig.EmbeddingFragmentBatchSize = settings.RequestBatch
	caseConfig.EmbeddingConcurrency = settings.EmbeddingConcurrency
	caseConfig.InferenceTimeout = settings.Timeout
	caseConfig.InferenceRetries = settings.Retries
	caseConfig.InferenceRetryDelay = settings.RetryDelay
	caseConfig.SummarizerModel = ""
	caseConfig.RerankerModel = ""
	caseConfig.ClassifierModel = ""

	started := time.Now()
	runtime, err := bootstrap.Open(caseConfig)
	if err != nil {
		return ingestCaseResult{}, fmt.Errorf("open CVA runtime: %w", err)
	}
	closed := false
	defer func() {
		if !closed {
			_ = shutdownBenchmarkRuntime(runtime)
		}
	}()
	turnsPath := filepath.Join(settings.Prepared, "reader", ordinal, "turns.jsonl")
	file, err := os.Open(turnsPath)
	if err != nil {
		return ingestCaseResult{}, fmt.Errorf("open prepared turns: %w", err)
	}
	diagnostics, importErr := runtime.App.ImportJSONLWithDiagnostics(ctx, file)
	closeErr := file.Close()
	if importErr != nil {
		return ingestCaseResult{}, fmt.Errorf("import turns: %w", importErr)
	}
	if closeErr != nil {
		return ingestCaseResult{}, fmt.Errorf("close prepared turns: %w", closeErr)
	}
	if diagnostics.Inserted != item.Turns || diagnostics.SkippedIdentical != 0 || diagnostics.Conversations != item.Sessions {
		return ingestCaseResult{}, fmt.Errorf("import counts inserted=%d skipped=%d conversations=%d; expected turns=%d conversations=%d",
			diagnostics.Inserted, diagnostics.SkippedIdentical, diagnostics.Conversations, item.Turns, item.Sessions)
	}

	processed := 0
	var statsErr error
	for attempt := 0; attempt < 4; attempt++ {
		count, err := runtime.App.ProcessEmbeddingJobs(ctx)
		processed += count
		if err != nil {
			return ingestCaseResult{}, fmt.Errorf("process embeddings: %w", err)
		}
		stats, err := runtime.App.Stats(ctx)
		if err != nil {
			return ingestCaseResult{}, fmt.Errorf("read embedding stats: %w", err)
		}
		job := stats.Jobs["embedding"]
		if job.Pending == 0 && job.Processing == 0 && job.Failed == 0 && stats.Embeddings == stats.Fragments {
			statsErr = nil
			break
		}
		statsErr = fmt.Errorf("embedding jobs pending=%d processing=%d failed=%d embeddings=%d fragments=%d",
			job.Pending, job.Processing, job.Failed, stats.Embeddings, stats.Fragments)
		if job.Failed == 0 || attempt == 3 {
			break
		}
		if _, err := runtime.App.Retry(ctx, "embedding"); err != nil {
			return ingestCaseResult{}, fmt.Errorf("retry failed embeddings: %w", err)
		}
	}
	if statsErr != nil {
		return ingestCaseResult{}, statsErr
	}
	stats, err := runtime.App.Stats(ctx)
	if err != nil {
		return ingestCaseResult{}, err
	}
	verification, err := runtime.Archive.Verify(ctx)
	if err != nil {
		return ingestCaseResult{}, fmt.Errorf("verify CVA: %w", err)
	}
	result := ingestCaseResult{
		Ordinal: item.Ordinal, QuestionID: item.QuestionID, Model: settings.Model,
		Dimensions: settings.Dimensions, Turns: stats.Turns, Conversations: diagnostics.Conversations,
		Fragments: stats.Fragments, Embeddings: stats.Embeddings, EmbeddingProcessed: processed,
		Checks: verification.Checks, CompletedAt: time.Now().UTC(), ElapsedMS: time.Since(started).Milliseconds(),
	}
	if err := shutdownBenchmarkRuntime(runtime); err != nil {
		return ingestCaseResult{}, fmt.Errorf("close CVA runtime: %w", err)
	}
	closed = true
	if err := os.Remove(archivePath); err != nil && !errors.Is(err, os.ErrNotExist) {
		return ingestCaseResult{}, fmt.Errorf("remove prior CVA: %w", err)
	}
	if err := renameWithRetry(ctx, partialPath, archivePath, 10*time.Second); err != nil {
		return ingestCaseResult{}, fmt.Errorf("publish CVA: %w", err)
	}
	info, err := os.Stat(archivePath)
	if err != nil {
		return ingestCaseResult{}, fmt.Errorf("stat CVA: %w", err)
	}
	result.Bytes = info.Size()
	if err := writeJSONAtomic(statusPath, result); err != nil {
		return ingestCaseResult{}, err
	}
	return result, nil
}

func reusableIngestedCase(ctx context.Context, archivePath, statusPath, model string, item caseManifest) (ingestCaseResult, bool, error) {
	if _, err := os.Stat(archivePath); err != nil {
		if errors.Is(err, os.ErrNotExist) {
			return ingestCaseResult{}, false, nil
		}
		return ingestCaseResult{}, false, err
	}
	var result ingestCaseResult
	if err := readStrictJSON(statusPath, &result); err != nil && !errors.Is(err, os.ErrNotExist) {
		return ingestCaseResult{}, false, err
	}
	store, err := cva.Open(cva.Config{Path: archivePath})
	if err != nil {
		return ingestCaseResult{}, false, fmt.Errorf("open existing CVA: %w", err)
	}
	stats, statsErr := store.Stats(ctx)
	verification, verifyErr := store.Verify(ctx)
	closeErr := store.Close()
	if err := errors.Join(statsErr, verifyErr, closeErr); err != nil {
		return ingestCaseResult{}, false, fmt.Errorf("verify existing CVA: %w", err)
	}
	if stats.Turns != item.Turns || stats.Embeddings != stats.Fragments || stats.Fragments == 0 {
		return ingestCaseResult{}, false, fmt.Errorf("existing CVA is incomplete: turns=%d fragments=%d embeddings=%d", stats.Turns, stats.Fragments, stats.Embeddings)
	}
	info, err := os.Stat(archivePath)
	if err != nil {
		return ingestCaseResult{}, false, err
	}
	if result.Ordinal == 0 {
		result = ingestCaseResult{Ordinal: item.Ordinal, QuestionID: item.QuestionID, Model: model,
			Turns: stats.Turns, Fragments: stats.Fragments, Embeddings: stats.Embeddings,
			Checks: verification.Checks, CompletedAt: time.Now().UTC()}
	}
	if result.Model != model || result.Ordinal != item.Ordinal || result.QuestionID != item.QuestionID {
		return ingestCaseResult{}, false, errors.New("existing CVA status does not match current case configuration")
	}
	result.Bytes = info.Size()
	result.Reused = true
	if err := writeJSONAtomic(statusPath, result); err != nil {
		return ingestCaseResult{}, false, err
	}
	return result, true, nil
}

func shutdownBenchmarkRuntime(runtime *bootstrap.Runtime) error {
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	return runtime.App.Shutdown(ctx)
}

func renameWithRetry(ctx context.Context, source, destination string, timeout time.Duration) error {
	deadline := time.Now().Add(timeout)
	var lastErr error
	for {
		if err := os.Rename(source, destination); err == nil {
			return nil
		} else {
			lastErr = err
		}
		if time.Now().After(deadline) {
			return lastErr
		}
		timer := time.NewTimer(100 * time.Millisecond)
		select {
		case <-ctx.Done():
			timer.Stop()
			return errors.Join(lastErr, ctx.Err())
		case <-timer.C:
		}
	}
}

func writeJSONAtomic(path string, value any) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	temporary := path + ".tmp"
	file, err := os.Create(temporary)
	if err != nil {
		return fmt.Errorf("create %s: %w", temporary, err)
	}
	encoder := json.NewEncoder(file)
	encoder.SetIndent("", "  ")
	encodeErr := encoder.Encode(value)
	syncErr := file.Sync()
	closeErr := file.Close()
	if err := errors.Join(encodeErr, syncErr, closeErr); err != nil {
		_ = os.Remove(temporary)
		return fmt.Errorf("write %s: %w", path, err)
	}
	if err := os.Remove(path); err != nil && !errors.Is(err, os.ErrNotExist) {
		_ = os.Remove(temporary)
		return err
	}
	if err := os.Rename(temporary, path); err != nil {
		_ = os.Remove(temporary)
		return fmt.Errorf("publish %s: %w", path, err)
	}
	return nil
}
