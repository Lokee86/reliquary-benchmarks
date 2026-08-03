package main

import (
	"bufio"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"runtime/debug"
	"strings"
	"time"

	"github.com/Lokee86/continuity-memory/internal/benchmarkagent"
)

func openAgentRun(settings agentSettings, prepared datasetManifest, ingested ingestionRunManifest, selected []caseManifest) (agentRunManifest, error) {
	desired := agentRunManifest{
		SchemaVersion: 1, RunID: time.Now().UTC().Format("20060102T150405.000000000Z"),
		DatasetRevision: prepared.DatasetRevision, DatasetSHA256: prepared.DatasetSHA256,
		ReaderSHA256: prepared.ReaderSHA256, ContinuityRevision: settings.ContinuityRevision,
		ReaderModel: settings.ReaderModel, ReaderBaseURL: settings.ReaderBaseURL,
		EmbeddingModel: ingested.Model, EmbeddingBaseURL: ingested.BaseURL,
		Workers: settings.Workers, MaxToolCalls: settings.MaxToolCalls,
		MaxOutputTokens: settings.MaxOutputTokens, CaseTimeout: settings.CaseTimeout.String(),
		ReaderTimeout: settings.ReaderTimeout.String(), ReaderRetries: settings.ReaderRetries,
		ReaderRetryDelay: settings.ReaderRetryDelay.String(),
		SystemPrompt:     benchmarkagent.DefaultSystemPrompt, Tools: benchmarkagent.ReadOnlyTools(),
		StartedAt: time.Now().UTC(), Cases: len(selected), SelectedCases: bindAgentCases(selected),
	}
	path := filepath.Join(settings.Output, "run.json")
	var existing agentRunManifest
	if err := readStrictJSON(path, &existing); err == nil {
		if !sameAgentRun(existing, desired) {
			return agentRunManifest{}, errors.New("output directory belongs to a different agent run configuration")
		}
		desired.RunID = existing.RunID
		desired.StartedAt = existing.StartedAt
		desired.CompletedAt = existing.CompletedAt
		desired.Completed = existing.Completed
		desired.Failed = existing.Failed
		return desired, nil
	} else if !errors.Is(err, os.ErrNotExist) {
		return agentRunManifest{}, err
	}
	if err := writeJSONAtomic(path, desired); err != nil {
		return agentRunManifest{}, err
	}
	return desired, nil
}

func bindAgentCases(cases []caseManifest) []agentCaseSelection {
	bound := make([]agentCaseSelection, len(cases))
	for index, item := range cases {
		bound[index] = agentCaseSelection{Ordinal: item.Ordinal, QuestionID: item.QuestionID}
	}
	return bound
}

func sameAgentRun(left, right agentRunManifest) bool {
	left.RunID, right.RunID = "", ""
	left.StartedAt, right.StartedAt = time.Time{}, time.Time{}
	left.CompletedAt, right.CompletedAt = time.Time{}, time.Time{}
	left.Completed, right.Completed = 0, 0
	left.Failed, right.Failed = 0, 0
	leftJSON, _ := json.Marshal(left)
	rightJSON, _ := json.Marshal(right)
	return string(leftJSON) == string(rightJSON)
}

func writeAgentCaseResult(output string, result agentCaseResult) error {
	ordinal := fmt.Sprintf("%06d", result.Ordinal)
	path := filepath.Join(output, "results", ordinal+".json")
	var existing agentCaseResult
	if err := readStrictJSON(path, &existing); err == nil {
		if existing.Status == "failed" {
			completedAt := existing.CompletedAt.UTC()
			if completedAt.IsZero() {
				completedAt = time.Now().UTC()
			}
			attemptPath := filepath.Join(output, "attempts", ordinal,
				completedAt.Format("20060102T150405.000000000Z")+".json")
			if err := writeJSONAtomic(attemptPath, existing); err != nil {
				return fmt.Errorf("archive failed case attempt: %w", err)
			}
		}
	} else if !errors.Is(err, os.ErrNotExist) {
		return err
	}
	return writeJSONAtomic(path, result)
}

func rebuildAnswerProjection(output, runID string, cases []caseManifest) error {
	path := filepath.Join(output, "answers.jsonl")
	temporary := path + ".tmp"
	file, err := os.Create(temporary)
	if err != nil {
		return err
	}
	writer := bufio.NewWriter(file)
	encoder := json.NewEncoder(writer)
	for _, item := range cases {
		var result agentCaseResult
		resultPath := filepath.Join(output, "results", fmt.Sprintf("%06d.json", item.Ordinal))
		if err := readStrictJSON(resultPath, &result); err != nil {
			if errors.Is(err, os.ErrNotExist) {
				continue
			}
			_ = file.Close()
			_ = os.Remove(temporary)
			return err
		}
		if result.RunID != runID || result.Status != "completed" {
			continue
		}
		if err := encoder.Encode(map[string]string{"question_id": result.QuestionID, "hypothesis": result.CandidateAnswer}); err != nil {
			_ = file.Close()
			_ = os.Remove(temporary)
			return err
		}
	}
	if err := writer.Flush(); err != nil {
		_ = file.Close()
		_ = os.Remove(temporary)
		return err
	}
	if err := file.Close(); err != nil {
		_ = os.Remove(temporary)
		return err
	}
	if err := os.Remove(path); err != nil && !errors.Is(err, os.ErrNotExist) {
		_ = os.Remove(temporary)
		return err
	}
	return os.Rename(temporary, path)
}

func continuityRevision() string {
	revision, modified := buildRevision()
	if revision == "" {
		output, err := exec.Command("git", "rev-parse", "HEAD").Output()
		if err == nil {
			revision = strings.TrimSpace(string(output))
			status, statusErr := exec.Command("git", "status", "--porcelain").Output()
			modified = statusErr == nil && len(strings.TrimSpace(string(status))) > 0
		}
	}
	if revision == "" {
		return "unknown"
	}
	if modified {
		return revision + "+dirty"
	}
	return revision
}

func buildRevision() (string, bool) {
	info, ok := debug.ReadBuildInfo()
	if !ok {
		return "", false
	}
	revision, modified := "", false
	for _, setting := range info.Settings {
		switch setting.Key {
		case "vcs.revision":
			revision = setting.Value
		case "vcs.modified":
			modified = setting.Value == "true"
		}
	}
	return revision, modified
}
