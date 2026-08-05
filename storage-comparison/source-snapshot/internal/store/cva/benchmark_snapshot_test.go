package cva

import (
	"context"
	"path/filepath"
	"testing"
	"time"

	"github.com/Lokee86/continuity-memory/internal/domain"
)

func TestBenchmarkSnapshotExtractsLogicalRecordsAndOptionalVectors(t *testing.T) {
	ctx := context.Background()
	store, err := Open(Config{Path: filepath.Join(t.TempDir(), "memory.cva"), FragmentTurns: 2, FragmentOverlap: 1})
	if err != nil {
		t.Fatal(err)
	}
	defer store.Close()
	now := time.Date(2026, 8, 4, 18, 0, 0, 0, time.UTC)
	turns := []domain.Turn{
		{ID: "turn-1", ConversationID: "conversation-1", Sequence: 0, Role: domain.RoleUser, Content: "remember blue", CreatedAt: now},
		{ID: "turn-2", ConversationID: "conversation-1", Sequence: 1, Role: domain.RoleAssistant, Content: "blue remembered", CreatedAt: now.Add(time.Second)},
	}
	for _, turn := range turns {
		if err := store.AppendTurn(ctx, turn); err != nil {
			t.Fatal(err)
		}
	}
	fragment := domain.Fragment{ID: "fragment-1", ConversationID: "conversation-1", StartSequence: 0, EndSequence: 1, Text: "remember blue", CreatedAt: now}
	if err := store.CreateFragment(ctx, fragment); err != nil {
		t.Fatal(err)
	}
	if err := store.SaveSummary(ctx, domain.Summary{ID: "summary-1", FragmentID: fragment.ID, Text: "Blue.", Model: "summary", Version: 1, CreatedAt: now}); err != nil {
		t.Fatal(err)
	}
	if err := store.SaveEmbedding(ctx, domain.Embedding{FragmentID: fragment.ID, Model: "embedding", Dimensions: 2, Vector: []float32{0.25, 0.75}, CreatedAt: now}); err != nil {
		t.Fatal(err)
	}
	if _, err := store.AppendWorkingMemory(ctx, domain.WorkingMemory{ID: "memory-1", Title: "Blue", Content: "Blue.", Scope: "global", CreatedAt: now, UpdatedAt: now}, 0); err != nil {
		t.Fatal(err)
	}

	withoutVectors, err := store.BenchmarkSnapshot(ctx, false, false)
	if err != nil {
		t.Fatal(err)
	}
	if len(withoutVectors.Turns) != 2 || len(withoutVectors.Fragments) != 1 || len(withoutVectors.Summaries) != 1 || len(withoutVectors.WorkingMemories) != 1 {
		t.Fatalf("unexpected snapshot counts: %+v", withoutVectors)
	}
	if len(withoutVectors.Embeddings) != 0 {
		t.Fatalf("vectors were included: %+v", withoutVectors.Embeddings)
	}

	withVectors, err := store.BenchmarkSnapshot(ctx, true, true)
	if err != nil {
		t.Fatal(err)
	}
	if len(withVectors.Embeddings) != 1 || len(withVectors.Embeddings[0].Payload) != 8 {
		t.Fatalf("embedding payload = %+v", withVectors.Embeddings)
	}
	if len(withVectors.WorkingMemoryHistory) != 1 || withVectors.WorkingMemoryHistory[0].Revision != 1 {
		t.Fatalf("working memory history = %+v", withVectors.WorkingMemoryHistory)
	}
}
