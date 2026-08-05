package main

import (
	"bytes"
	"context"
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
	"time"

	"github.com/Lokee86/continuity-memory/internal/domain"
	"github.com/Lokee86/continuity-memory/internal/storagebenchmark"
	"github.com/Lokee86/continuity-memory/internal/store/cva"
)

func TestRunCreatesSQLiteComparisonAndReport(t *testing.T) {
	ctx := context.Background()
	root := t.TempDir()
	cvaPath := filepath.Join(root, "fixture.cva")
	sqlitePath := filepath.Join(root, "comparison.db")
	store, err := cva.Open(cva.Config{Path: cvaPath})
	if err != nil {
		t.Fatal(err)
	}
	now := time.Date(2026, 8, 4, 18, 0, 0, 0, time.UTC)
	turns := []domain.Turn{
		{ID: "turn-1", ConversationID: "conversation-1", Sequence: 0, Role: domain.RoleUser, Content: "remember blue", CreatedAt: now},
		{ID: "turn-2", ConversationID: "conversation-1", Sequence: 1, Role: domain.RoleAssistant, Content: "blue remembered", CreatedAt: now.Add(time.Second)},
	}
	for _, turn := range turns {
		if err = store.AppendTurn(ctx, turn); err != nil {
			t.Fatal(err)
		}
	}
	fragment := domain.Fragment{ID: "fragment-1", ConversationID: "conversation-1", StartSequence: 0, EndSequence: 1, Text: "remember blue", CreatedAt: now}
	if err = store.CreateFragment(ctx, fragment); err != nil {
		t.Fatal(err)
	}
	if err = store.SaveSummary(ctx, domain.Summary{ID: "summary-1", FragmentID: fragment.ID, Text: "Blue.", Model: "summary", Version: 1, CreatedAt: now}); err != nil {
		t.Fatal(err)
	}
	if err = store.SaveEmbedding(ctx, domain.Embedding{FragmentID: fragment.ID, Model: "embedding", Dimensions: 2, Vector: []float32{0.25, 0.75}, CreatedAt: now}); err != nil {
		t.Fatal(err)
	}
	if _, err = store.AppendWorkingMemory(ctx, domain.WorkingMemory{ID: "memory-1", Title: "Blue", Content: "Blue.", Scope: "global", CreatedAt: now, UpdatedAt: now}, 0); err != nil {
		t.Fatal(err)
	}
	if err = store.Close(); err != nil {
		t.Fatal(err)
	}

	var output bytes.Buffer
	if err = run(ctx, []string{"--cva", cvaPath, "--sqlite", sqlitePath, "--include-vectors", "--include-history"}, &output); err != nil {
		t.Fatal(err)
	}
	var report storagebenchmark.Report
	if err = json.Unmarshal(output.Bytes(), &report); err != nil {
		t.Fatal(err)
	}
	if report.SQLite == nil || report.SQLite.FileBytes == 0 {
		t.Fatalf("SQLite metrics = %+v", report.SQLite)
	}
	if !report.VectorsIncluded || !report.HistoryIncluded || report.Counts.Summaries != 1 || report.Counts.Embeddings != 1 || report.Counts.WorkingMemoryRevisions != 1 {
		t.Fatalf("report = %+v", report)
	}
	if info, statErr := os.Stat(sqlitePath); statErr != nil || info.Size() == 0 {
		t.Fatalf("SQLite output info=%v err=%v", info, statErr)
	}
}
