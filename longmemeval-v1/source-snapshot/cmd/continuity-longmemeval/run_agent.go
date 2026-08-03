package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"os"
	"os/signal"
	"path/filepath"
	"strings"
	"sync"
	"syscall"
	"time"

	"github.com/Lokee86/continuity-memory/internal/benchmarkagent"
	"github.com/Lokee86/continuity-memory/internal/config"
)

func runAgentCommand(args []string) {
	flags := flag.NewFlagSet("run", flag.ExitOnError)
	settings := agentSettings{}
	flags.StringVar(&settings.Prepared, "prepared", "", "prepared LongMemEval root")
	flags.StringVar(&settings.Ingested, "ingested", "", "ingested CVA root")
	flags.StringVar(&settings.Output, "output", "", "agent result root")
	flags.StringVar(&settings.EnvFile, "env", ".env", "dotenv file containing provider credentials")
	flags.StringVar(&settings.Case, "case", "", "single ordinal or question ID")
	flags.StringVar(&settings.ReaderBaseURL, "reader-base-url", "", "OpenAI-compatible reader endpoint")
	flags.StringVar(&settings.ReaderModel, "reader-model", "", "reader model identifier")
	flags.StringVar(&settings.ContinuityRevision, "continuity-revision", "", "explicit Continuity revision; auto-detected when omitted")
	flags.IntVar(&settings.Workers, "workers", 5, "parallel CVA containers; use 1 for sequential")
	flags.IntVar(&settings.Limit, "limit", 0, "maximum selected cases; zero means all")
	flags.IntVar(&settings.MaxToolCalls, "max-tool-calls", 50, "maximum Continuity calls per case")
	flags.IntVar(&settings.MaxOutputTokens, "max-output-tokens", 2048, "reader output-token limit")
	flags.DurationVar(&settings.CaseTimeout, "case-timeout", 15*time.Minute, "total timeout per case")
	flags.DurationVar(&settings.ReaderTimeout, "reader-timeout", 10*time.Minute, "timeout per reader request")
	flags.IntVar(&settings.ReaderRetries, "reader-retries", 4, "transient reader retries")
	flags.DurationVar(&settings.ReaderRetryDelay, "reader-retry-delay", time.Second, "initial reader retry delay")
	flags.BoolVar(&settings.Force, "force", false, "replace existing selected case results")
	_ = flags.Parse(args)
	if err := runAgentBenchmark(settings); err != nil {
		fatalf("run: %v", err)
	}
}

func runAgentBenchmark(settings agentSettings) error {
	if err := validateAgentSettings(settings); err != nil {
		return err
	}
	if err := loadDotEnv(settings.EnvFile); err != nil {
		return err
	}
	base := config.Load()
	var prepared datasetManifest
	if err := readStrictJSON(filepath.Join(settings.Prepared, "private", "manifest.json"), &prepared); err != nil {
		return err
	}
	var ingested ingestionRunManifest
	if err := readStrictJSON(filepath.Join(settings.Ingested, "run.json"), &ingested); err != nil {
		return err
	}
	if prepared.DatasetRevision != ingested.DatasetRevision || prepared.DatasetSHA256 != ingested.DatasetSHA256 || prepared.ReaderSHA256 != ingested.ReaderSHA256 {
		return errors.New("prepared and ingested dataset manifests do not match")
	}
	settings.ReaderModel = firstValue(settings.ReaderModel, os.Getenv("LONGMEMEVAL_READER_MODEL"))
	settings.ReaderBaseURL = firstValue(settings.ReaderBaseURL, os.Getenv("LONGMEMEVAL_READER_BASE_URL"), base.OpenAIBaseURL)
	settings.ContinuityRevision = firstValue(settings.ContinuityRevision, os.Getenv("LONGMEMEVAL_CONTINUITY_REVISION"), continuityRevision())
	if settings.ContinuityRevision == "" || settings.ContinuityRevision == "unknown" {
		return errors.New("Continuity revision could not be detected; set -continuity-revision or LONGMEMEVAL_CONTINUITY_REVISION")
	}
	readerKey := firstValue(os.Getenv("LONGMEMEVAL_READER_API_KEY"), os.Getenv("OPENROUTER_API_KEY"), base.OpenAIAPIKey)
	model, err := benchmarkagent.NewHTTPClient(benchmarkagent.HTTPClientConfig{
		BaseURL: settings.ReaderBaseURL, APIKey: readerKey, Model: settings.ReaderModel,
		Timeout: settings.ReaderTimeout, Retries: settings.ReaderRetries,
		RetryDelay: settings.ReaderRetryDelay, MaxOutputTokens: settings.MaxOutputTokens,
	})
	if err != nil {
		return err
	}
	cases, err := selectAgentCases(prepared.Cases, settings.Case, settings.Limit)
	if err != nil {
		return err
	}
	if settings.Case != "" {
		settings.Workers = 1
	}
	if settings.Workers > len(cases) {
		settings.Workers = len(cases)
	}
	if err := os.MkdirAll(filepath.Join(settings.Output, "results"), 0o755); err != nil {
		return err
	}
	manifest, err := openAgentRun(settings, prepared, ingested, cases)
	if err != nil {
		return err
	}
	ctx, cancel := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer cancel()
	started := time.Now()
	jobs := make(chan caseManifest)
	results := make(chan agentCaseResult, settings.Workers)
	var workers sync.WaitGroup
	for range settings.Workers {
		workers.Add(1)
		go func() {
			defer workers.Done()
			for item := range jobs {
				results <- runAgentCase(ctx, base, settings, ingested, manifest, item, model)
			}
		}()
	}
	go func() {
		defer close(jobs)
		for _, item := range cases {
			select {
			case <-ctx.Done():
				return
			case jobs <- item:
			}
		}
	}()
	go func() { workers.Wait(); close(results) }()

	summary := agentRunSummary{RunID: manifest.RunID, Output: settings.Output, Cases: len(cases)}
	for result := range results {
		if err := writeAgentCaseResult(settings.Output, result); err != nil {
			return err
		}
		if result.Reused {
			summary.Reused++
		}
		if result.Status == "completed" {
			summary.Completed++
		} else {
			summary.Failed++
		}
		summary.ToolCalls += result.ToolCallCount
		fmt.Fprintf(os.Stderr, "agent %d/%d case %06d status=%s tools=%d reused=%t\n",
			summary.Completed+summary.Failed, len(cases), result.Ordinal, result.Status, result.ToolCallCount, result.Reused)
	}
	if ctx.Err() != nil {
		return ctx.Err()
	}
	summary.Elapsed = time.Since(started).String()
	manifest.CompletedAt = time.Now().UTC()
	manifest.Completed, manifest.Failed = summary.Completed, summary.Failed
	if err := writeJSONAtomic(filepath.Join(settings.Output, "run.json"), manifest); err != nil {
		return err
	}
	if err := rebuildAnswerProjection(settings.Output, manifest.RunID, prepared.Cases); err != nil {
		return err
	}
	writeJSON(os.Stdout, summary)
	if summary.Failed > 0 {
		return fmt.Errorf("%d agent cases failed", summary.Failed)
	}
	return nil
}

func validateAgentSettings(settings agentSettings) error {
	if settings.Prepared == "" || settings.Ingested == "" || settings.Output == "" || settings.EnvFile == "" {
		return errors.New("-prepared, -ingested, -output, and -env are required")
	}
	if settings.Workers < 1 || settings.Workers > 32 || settings.Limit < 0 || settings.MaxToolCalls < 1 || settings.MaxOutputTokens < 1 {
		return errors.New("invalid worker, limit, tool-call, or token setting")
	}
	if settings.CaseTimeout <= 0 || settings.ReaderTimeout <= 0 || settings.ReaderRetries < 0 || settings.ReaderRetryDelay <= 0 {
		return errors.New("invalid timeout or retry setting")
	}
	return nil
}

func firstValue(values ...string) string {
	for _, value := range values {
		if strings.TrimSpace(value) != "" {
			return strings.TrimSpace(value)
		}
	}
	return ""
}
