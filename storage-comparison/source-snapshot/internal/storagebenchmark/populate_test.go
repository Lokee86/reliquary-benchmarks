package storagebenchmark

import (
	"context"
	"path/filepath"
	"testing"
	"time"

	"github.com/Lokee86/continuity-memory/internal/benchmarkdata"
	"github.com/Lokee86/continuity-memory/internal/domain"
)

func TestPopulateSQLiteCopiesLogicalSnapshot(t *testing.T) {
	t.Parallel()
	path := filepath.Join(t.TempDir(), "comparison.db")
	db, err := OpenSQLite(path)
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()

	now := time.Date(2026, 8, 4, 18, 0, 0, 0, time.UTC)
	snapshot := benchmarkdata.Snapshot{
		ArchiveID:            "archive-1",
		Conversations:        []domain.ConversationSummary{{ID: "conversation-1", CreatedAt: now, UpdatedAt: now, LastTurnAt: now, FirstSequence: 1, LastSequence: 1, TurnCount: 1}},
		Turns:                []domain.Turn{{ID: "turn-1", ConversationID: "conversation-1", Sequence: 1, Role: domain.RoleUser, Content: "hello", CreatedAt: now, Metadata: map[string]string{"source": "test"}}},
		Fragments:            []domain.Fragment{{ID: "fragment-1", ConversationID: "conversation-1", StartSequence: 1, EndSequence: 1, Text: "hello", CreatedAt: now, SummaryState: domain.JobComplete, EmbeddingState: domain.JobComplete}},
		FragmentJobs:         []benchmarkdata.FragmentJob{{FragmentID: "fragment-1", Job: "summary", State: domain.JobComplete}},
		Summaries:            []domain.Summary{{ID: "summary-1", FragmentID: "fragment-1", Text: "hello", Model: "test", Version: 1, CreatedAt: now}},
		EmbeddingProfile:     &domain.EmbeddingProfile{ID: "profile-1", ActiveGenerationID: "generation-1", SchemaVersion: 1, Model: "embed", Dimensions: 2, NativeDimensions: 2, Encoding: domain.VectorEncodingFloat32, CreatedAt: now},
		EmbeddingGenerations: []domain.EmbeddingGeneration{{ID: "generation-1", State: domain.EmbeddingGenerationActive, Profile: domain.EmbeddingProfile{ID: "profile-1", Model: "embed", Dimensions: 2}, ExpectedCount: 1, CompletedCount: 1, CreatedAt: now}},
		Embeddings:           []benchmarkdata.Embedding{{FragmentID: "fragment-1", GenerationID: "generation-1", Model: "embed", Dimensions: 2, Encoding: domain.VectorEncodingFloat32, CreatedAt: now.UnixNano(), Payload: make([]byte, 8)}},
		WorkingMemories:      []domain.WorkingMemory{{ID: "memory-1", Revision: 1, Title: "Memory", Content: "content", Scope: "global", CreatedAt: now, UpdatedAt: now}},
		WorkingMemoryHistory: []domain.WorkingMemory{{ID: "memory-1", Revision: 1, Title: "Memory", Content: "content", Scope: "global", CreatedAt: now, UpdatedAt: now}},
		GraphEdges:           []benchmarkdata.GraphEdge{{EdgeID: "edge-1", Source: "memory-1", Target: "memory-1", Relation: "links", Lane: "dream", Revision: 1, Active: true}},
		GraphEdgeHistory:     []benchmarkdata.GraphEdge{{EdgeID: "edge-1", Source: "memory-1", Target: "memory-1", Relation: "links", Lane: "dream", Revision: 1, Active: true}},
		SourceImports:        []domain.SourceImport{{ID: "import-1", Format: "test", StartedAt: now, CompletedAt: now}},
		SourceConversations:  []domain.SourceConversation{{ImportID: "import-1", BranchID: "branch-1", SourceConversationID: "source-conversation-1"}},
		SourceNodes:          []domain.SourceNode{{ImportID: "import-1", BranchID: "branch-1", SourceConversationID: "source-conversation-1", NodeID: "node-1"}},
		SourceAssets:         []domain.SourceAsset{{ImportID: "import-1", SourceMember: "asset.dat", SourceAssetID: "asset-1"}},
		Episodes:             []domain.Episode{{ID: "episode-1", Sequence: 1, ConversationID: "conversation-1", FromSequence: 1, ToSequence: 1, Origin: domain.EpisodeOriginImport, State: domain.EpisodeComplete, CreatedAt: now, CompletedAt: now}},
		EpisodeProcessing:    []domain.EpisodeProcessingPass{{ID: "pass-1", EpisodeID: "episode-1", Source: domain.EpisodeProcessingManual, State: domain.EpisodeProcessingProcessed, CompletedAt: now}},
		InsomniaEpisodes:     []domain.InsomniaEpisode{{ID: "insomnia-1", ConversationID: "conversation-1", FromSequence: 1, ToSequence: 1, State: domain.InsomniaEpisodeComplete, UpdatedAt: now}},
	}
	if err := Populate(context.Background(), db, DialectSQLite, snapshot); err != nil {
		t.Fatal(err)
	}
	for table, expected := range map[string]int{"turns": 1, "fragments": 1, "embeddings": 1, "working_memories": 1, "working_memory_revisions": 1, "graph_edges": 1, "graph_edge_revisions": 1, "source_nodes": 1, "episodes": 1} {
		var count int
		if err := db.QueryRow("SELECT count(*) FROM " + table).Scan(&count); err != nil {
			t.Fatal(err)
		}
		if count != expected {
			t.Fatalf("%s count = %d, want %d", table, count, expected)
		}
	}
	var payloadBytes int
	if err := db.QueryRow("SELECT payload_bytes FROM embeddings WHERE fragment_id = 'fragment-1'").Scan(&payloadBytes); err != nil {
		t.Fatal(err)
	}
	if payloadBytes != 8 {
		t.Fatalf("payload bytes = %d, want 8", payloadBytes)
	}
}
