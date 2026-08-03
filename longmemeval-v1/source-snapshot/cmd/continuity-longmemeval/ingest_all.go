package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"os"
	"os/signal"
	"path/filepath"
	"sort"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"

	"github.com/Lokee86/continuity-memory/internal/config"
)

const defaultLongMemEvalEmbeddingModel = "qwen/qwen3-embedding-8b"

type ingestSettings struct {
	Prepared             string
	Output               string
	EnvFile              string
	Model                string
	Dimensions           int
	RequestBatch         int
	CaseConcurrency      int
	EmbeddingConcurrency int
	Retries              int
	RetryDelay           time.Duration
	Timeout              time.Duration
}

type ingestionRunManifest struct {
	SchemaVersion        int       `json:"schema_version"`
	DatasetRevision      string    `json:"dataset_revision"`
	DatasetSHA256        string    `json:"dataset_sha256"`
	ReaderSHA256         string    `json:"reader_sha256"`
	Model                string    `json:"model"`
	Dimensions           int       `json:"dimensions"`
	BaseURL              string    `json:"base_url"`
	RequestBatch         int       `json:"request_batch"`
	CaseConcurrency      int       `json:"case_concurrency"`
	EmbeddingConcurrency int       `json:"embedding_concurrency"`
	Retries              int       `json:"retries"`
	RetryDelay           string    `json:"retry_delay"`
	Timeout              string    `json:"timeout"`
	StartedAt            time.Time `json:"started_at"`
	CompletedAt          time.Time `json:"completed_at,omitempty"`
	Cases                int       `json:"cases"`
}

type ingestionSummary struct {
	Output     string `json:"output"`
	Model      string `json:"model"`
	Cases      int    `json:"cases"`
	Completed  int    `json:"completed"`
	Reused     int    `json:"reused"`
	Turns      int    `json:"turns"`
	Fragments  int    `json:"fragments"`
	Embeddings int    `json:"embeddings"`
	Bytes      int64  `json:"bytes"`
	Elapsed    string `json:"elapsed"`
}

func ingestAll(args []string) {
	flags := flag.NewFlagSet("ingest-all", flag.ExitOnError)
	settings := ingestSettings{}
	flags.StringVar(&settings.Prepared, "prepared", "", "prepared LongMemEval root")
	flags.StringVar(&settings.Output, "output", "", "ingested benchmark output root")
	flags.StringVar(&settings.EnvFile, "env", ".env", "dotenv file containing provider credentials")
	flags.StringVar(&settings.Model, "model", defaultLongMemEvalEmbeddingModel, "embedding model")
	flags.IntVar(&settings.Dimensions, "dimensions", 0, "embedding dimensions; zero keeps native dimensions")
	flags.IntVar(&settings.RequestBatch, "request-batch", 32, "texts per embeddings request")
	flags.IntVar(&settings.CaseConcurrency, "case-concurrency", 4, "isolated CVAs processed concurrently")
	flags.IntVar(&settings.EmbeddingConcurrency, "embedding-concurrency", 2, "concurrent request batches per CVA")
	flags.IntVar(&settings.Retries, "retries", 6, "transient HTTP retries per request")
	flags.DurationVar(&settings.RetryDelay, "retry-delay", 500*time.Millisecond, "initial retry delay")
	flags.DurationVar(&settings.Timeout, "timeout", 2*time.Minute, "timeout per embeddings request")
	_ = flags.Parse(args)
	if err := runIngestAll(settings); err != nil {
		fatalf("ingest-all: %v", err)
	}
}

func runIngestAll(settings ingestSettings) error {
	if err := validateIngestSettings(settings); err != nil {
		return err
	}
	if err := loadDotEnv(settings.EnvFile); err != nil {
		return err
	}
	cfg := config.Load()
	if strings.TrimSpace(cfg.OpenAIAPIKey) == "" {
		return errors.New("CONTINUITY_OPENAI_API_KEY is required")
	}
	if strings.TrimSpace(cfg.OpenAIBaseURL) == "" {
		return errors.New("CONTINUITY_OPENAI_BASE_URL is required")
	}
	var prepared datasetManifest
	if err := readStrictJSON(filepath.Join(settings.Prepared, "private", "manifest.json"), &prepared); err != nil {
		return err
	}
	if !prepared.AuditPassed || len(prepared.Cases) != prepared.Instances {
		return errors.New("prepared dataset has not passed its structural audit")
	}
	if err := os.MkdirAll(filepath.Join(settings.Output, "archives"), 0o755); err != nil {
		return fmt.Errorf("create archive output: %w", err)
	}
	if err := os.MkdirAll(filepath.Join(settings.Output, "status"), 0o755); err != nil {
		return fmt.Errorf("create status output: %w", err)
	}
	run := ingestionRunManifest{
		SchemaVersion: 1, DatasetRevision: prepared.DatasetRevision, DatasetSHA256: prepared.DatasetSHA256,
		ReaderSHA256: prepared.ReaderSHA256, Model: settings.Model, Dimensions: settings.Dimensions,
		BaseURL: cfg.OpenAIBaseURL, RequestBatch: settings.RequestBatch,
		CaseConcurrency: settings.CaseConcurrency, EmbeddingConcurrency: settings.EmbeddingConcurrency,
		Retries: settings.Retries, RetryDelay: settings.RetryDelay.String(), Timeout: settings.Timeout.String(),
		StartedAt: time.Now().UTC(), Cases: prepared.Instances,
	}
	if err := ensureRunManifest(settings.Output, &run); err != nil {
		return err
	}

	ctx, cancel := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer cancel()
	started := time.Now()
	jobs := make(chan caseManifest)
	results := make(chan ingestCaseResult, settings.CaseConcurrency)
	errCh := make(chan error, 1)
	var workers sync.WaitGroup
	for range settings.CaseConcurrency {
		workers.Add(1)
		go func() {
			defer workers.Done()
			for item := range jobs {
				result, err := ingestPreparedCase(ctx, cfg, settings, prepared, item)
				if err != nil {
					select {
					case errCh <- fmt.Errorf("case %06d: %w", item.Ordinal, err):
						cancel()
					default:
					}
					return
				}
				results <- result
			}
		}()
	}
	go func() {
		defer close(jobs)
		for _, item := range prepared.Cases {
			select {
			case <-ctx.Done():
				return
			case jobs <- item:
			}
		}
	}()
	go func() {
		workers.Wait()
		close(results)
	}()

	all := make([]ingestCaseResult, 0, prepared.Instances)
	var finished atomic.Int64
	for result := range results {
		all = append(all, result)
		count := finished.Add(1)
		fmt.Fprintf(os.Stderr, "ingested %d/%d cases (case %06d, fragments=%d, reused=%t)\n",
			count, prepared.Instances, result.Ordinal, result.Fragments, result.Reused)
	}
	select {
	case err := <-errCh:
		return err
	default:
	}
	if len(all) != prepared.Instances {
		return fmt.Errorf("completed %d cases; expected %d", len(all), prepared.Instances)
	}
	sort.Slice(all, func(i, j int) bool { return all[i].Ordinal < all[j].Ordinal })
	summary := ingestionSummary{Output: settings.Output, Model: settings.Model, Cases: prepared.Instances, Elapsed: time.Since(started).String()}
	for _, result := range all {
		summary.Completed++
		if result.Reused {
			summary.Reused++
		}
		summary.Turns += result.Turns
		summary.Fragments += result.Fragments
		summary.Embeddings += result.Embeddings
		summary.Bytes += result.Bytes
	}
	run.CompletedAt = time.Now().UTC()
	if err := writeJSONAtomic(filepath.Join(settings.Output, "run.json"), run); err != nil {
		return err
	}
	writeJSON(os.Stdout, summary)
	return nil
}

func validateIngestSettings(settings ingestSettings) error {
	if settings.Prepared == "" || settings.Output == "" || settings.EnvFile == "" || settings.Model == "" {
		return errors.New("-prepared, -output, -env, and -model are required")
	}
	if settings.Dimensions < 0 || settings.RequestBatch < 1 || settings.RequestBatch > 512 {
		return errors.New("dimensions must be non-negative and request batch must be between 1 and 512")
	}
	if settings.CaseConcurrency < 1 || settings.CaseConcurrency > 32 || settings.EmbeddingConcurrency < 1 || settings.EmbeddingConcurrency > 32 {
		return errors.New("case and embedding concurrency must be between 1 and 32")
	}
	if settings.Retries < 0 || settings.Retries > 20 || settings.RetryDelay <= 0 || settings.Timeout <= 0 {
		return errors.New("invalid retry or timeout configuration")
	}
	return nil
}

func ensureRunManifest(output string, desired *ingestionRunManifest) error {
	path := filepath.Join(output, "run.json")
	var existing ingestionRunManifest
	if err := readStrictJSON(path, &existing); err == nil {
		startedAt := existing.StartedAt
		completedAt := existing.CompletedAt
		existing.StartedAt = time.Time{}
		existing.CompletedAt = time.Time{}
		comparison := *desired
		comparison.StartedAt = time.Time{}
		comparison.CompletedAt = time.Time{}
		if existing != comparison {
			return errors.New("output directory belongs to a different ingestion configuration")
		}
		desired.StartedAt = startedAt
		desired.CompletedAt = completedAt
		return nil
	} else if !errors.Is(err, os.ErrNotExist) {
		return err
	}
	return writeJSONAtomic(path, desired)
}
