package main

import (
	"bytes"
	"context"
	"math"
	"path/filepath"
	"testing"
	"time"

	"github.com/Lokee86/continuity-memory/internal/domain"
	"github.com/Lokee86/continuity-memory/internal/store/cva"
)

func TestDeterministicVectorIsStableAndNormalized(t *testing.T) {
	first := deterministicVector("fragment-1", 32)
	second := deterministicVector("fragment-1", 32)
	if len(first) != 32 || len(second) != 32 {
		t.Fatal("unexpected vector length")
	}
	norm := float64(0)
	for index := range first {
		if first[index] != second[index] {
			t.Fatalf("vector differs at %d", index)
		}
		norm += float64(first[index] * first[index])
	}
	if math.Abs(norm-1) > 1e-5 {
		t.Fatalf("norm = %f", norm)
	}
}

func TestRunCreatesVectorFixture(t *testing.T) {
	ctx := context.Background()
	root := t.TempDir()
	source := filepath.Join(root, "source.cva")
	output := filepath.Join(root, "vectors.cva")
	store, err := cva.Open(cva.Config{Path: source, FragmentTurns: 2, FragmentOverlap: 1})
	if err != nil {
		t.Fatal(err)
	}
	now := time.Date(2026, 8, 4, 19, 0, 0, 0, time.UTC)
	for _, turn := range []domain.Turn{
		{ID: "turn-1", ConversationID: "conversation-1", Sequence: 0, Role: domain.RoleUser, Content: "blue", CreatedAt: now},
		{ID: "turn-2", ConversationID: "conversation-1", Sequence: 1, Role: domain.RoleAssistant, Content: "remembered", CreatedAt: now.Add(time.Second)},
	} {
		if err = store.AppendTurn(ctx, turn); err != nil {
			t.Fatal(err)
		}
	}
	if err = store.CreateFragment(ctx, domain.Fragment{ID: "fragment-1", ConversationID: "conversation-1", StartSequence: 0, EndSequence: 1, Text: "blue remembered", CreatedAt: now}); err != nil {
		t.Fatal(err)
	}
	if err = store.Close(); err != nil {
		t.Fatal(err)
	}
	var report bytes.Buffer
	if err = run(ctx, []string{"--source", source, "--out", output, "--dimensions", "16", "--encoding", "float16"}, &report); err != nil {
		t.Fatal(err)
	}
	store, err = cva.Open(cva.Config{Path: output})
	if err != nil {
		t.Fatal(err)
	}
	defer store.Close()
	stats, err := store.Stats(ctx)
	if err != nil {
		t.Fatal(err)
	}
	if stats.Embeddings != 1 {
		t.Fatalf("embeddings = %d", stats.Embeddings)
	}
	embedding, err := store.EmbeddingForFragment(ctx, "fragment-1")
	if err != nil {
		t.Fatal(err)
	}
	if embedding == nil || embedding.Dimensions != 16 || embedding.Encoding != domain.VectorEncodingFloat16 {
		t.Fatalf("embedding = %+v", embedding)
	}
}
