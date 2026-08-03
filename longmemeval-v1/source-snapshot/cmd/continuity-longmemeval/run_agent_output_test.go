package main

import (
	"os"
	"path/filepath"
	"testing"
	"time"
)

func TestWriteAgentCaseResultPreservesFailedAttempt(t *testing.T) {
	output := t.TempDir()
	failedAt := time.Date(2026, 8, 2, 20, 30, 0, 123, time.UTC)
	failed := agentCaseResult{SchemaVersion: 1, RunID: "run", Ordinal: 1,
		QuestionID: "q-one", Status: "failed", Error: "reader timeout", CompletedAt: failedAt}
	if err := writeAgentCaseResult(output, failed); err != nil {
		t.Fatal(err)
	}
	completed := failed
	completed.Status, completed.Error = "completed", ""
	completed.CandidateAnswer = "answer"
	completed.CompletedAt = failedAt.Add(time.Minute)
	if err := writeAgentCaseResult(output, completed); err != nil {
		t.Fatal(err)
	}
	attempts, err := os.ReadDir(filepath.Join(output, "attempts", "000001"))
	if err != nil {
		t.Fatal(err)
	}
	if len(attempts) != 1 {
		t.Fatalf("expected one archived attempt, got %d", len(attempts))
	}
	var archived agentCaseResult
	if err := readStrictJSON(filepath.Join(output, "attempts", "000001", attempts[0].Name()), &archived); err != nil {
		t.Fatal(err)
	}
	if archived.Status != "failed" || archived.Error != "reader timeout" {
		t.Fatalf("unexpected archived attempt: %+v", archived)
	}
}

func TestSameAgentRunBindsReaderPolicyAndSelectedCases(t *testing.T) {
	base := agentRunManifest{
		RunID: "run", ReaderTimeout: "10m0s", ReaderRetries: 4,
		ReaderRetryDelay: "1s", Cases: 1,
		SelectedCases: []agentCaseSelection{{Ordinal: 1, QuestionID: "q-one"}},
	}
	matching := base
	if !sameAgentRun(base, matching) {
		t.Fatal("identical run configuration did not match")
	}
	changedRetry := base
	changedRetry.ReaderRetries = 5
	if sameAgentRun(base, changedRetry) {
		t.Fatal("reader retry change was not detected")
	}
	changedCase := base
	changedCase.SelectedCases = []agentCaseSelection{{Ordinal: 2, QuestionID: "q-two"}}
	if sameAgentRun(base, changedCase) {
		t.Fatal("selected case change was not detected")
	}
}
