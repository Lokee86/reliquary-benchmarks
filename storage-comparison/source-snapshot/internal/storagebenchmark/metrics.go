package storagebenchmark

import (
	"context"
	"database/sql"
	"fmt"

	"github.com/Lokee86/continuity-memory/internal/benchmarkdata"
)

type Counts struct {
	Conversations          int `json:"conversations"`
	Turns                  int `json:"turns"`
	Fragments              int `json:"fragments"`
	Summaries              int `json:"summaries"`
	Embeddings             int `json:"embeddings"`
	WorkingMemories        int `json:"working_memories"`
	WorkingMemoryRevisions int `json:"working_memory_revisions"`
	GraphEdges             int `json:"graph_edges"`
	GraphEdgeRevisions     int `json:"graph_edge_revisions"`
	SourceImports          int `json:"source_imports"`
	SourceConversations    int `json:"source_conversations"`
	SourceNodes            int `json:"source_nodes"`
	SourceAssets           int `json:"source_assets"`
	Episodes               int `json:"episodes"`
}

type DatabaseMetrics struct {
	Engine         string `json:"engine"`
	FileBytes      int64  `json:"file_bytes,omitempty"`
	AllocatedBytes int64  `json:"allocated_bytes"`
	TableBytes     int64  `json:"table_bytes,omitempty"`
	IndexBytes     int64  `json:"index_bytes,omitempty"`
	DatabaseBytes  int64  `json:"database_bytes,omitempty"`
	FreeBytes      int64  `json:"free_bytes,omitempty"`
}

type Report struct {
	ArchiveID              string           `json:"archive_id"`
	CVABytes               int64            `json:"cva_bytes"`
	VectorsIncluded        bool             `json:"vectors_included"`
	HistoryIncluded        bool             `json:"history_included"`
	VectorPayloadBytes     int64            `json:"vector_payload_bytes"`
	Float32EquivalentBytes int64            `json:"float32_equivalent_bytes"`
	Counts                 Counts           `json:"counts"`
	SQLite                 *DatabaseMetrics `json:"sqlite,omitempty"`
	Postgres               *DatabaseMetrics `json:"postgres,omitempty"`
}

func NewStreamReport(stats benchmarkdata.StreamStats, cvaBytes int64, vectorsIncluded, historyIncluded bool) Report {
	return Report{
		ArchiveID: stats.ArchiveID, CVABytes: cvaBytes,
		VectorsIncluded: vectorsIncluded, HistoryIncluded: historyIncluded,
		VectorPayloadBytes:     stats.VectorPayloadBytes,
		Float32EquivalentBytes: stats.Float32EquivalentBytes,
		Counts: Counts{
			Conversations: stats.Conversations, Turns: stats.Turns, Fragments: stats.Fragments,
			Summaries: stats.Summaries, Embeddings: stats.Embeddings,
			WorkingMemories:        stats.WorkingMemories,
			WorkingMemoryRevisions: stats.WorkingMemoryRevisions,
			GraphEdges:             stats.GraphEdges, GraphEdgeRevisions: stats.GraphEdgeRevisions,
			SourceImports: stats.SourceImports, SourceConversations: stats.SourceConversations,
			SourceNodes: stats.SourceNodes, SourceAssets: stats.SourceAssets,
			Episodes: stats.Episodes,
		},
	}
}

func NewReport(snapshot benchmarkdata.Snapshot, cvaBytes int64, vectorsIncluded, historyIncluded bool) Report {
	report := Report{ArchiveID: snapshot.ArchiveID, CVABytes: cvaBytes, VectorsIncluded: vectorsIncluded, HistoryIncluded: historyIncluded}
	report.Counts = Counts{
		Conversations: len(snapshot.Conversations), Turns: len(snapshot.Turns), Fragments: len(snapshot.Fragments),
		Summaries: len(snapshot.Summaries), Embeddings: len(snapshot.Embeddings), WorkingMemories: len(snapshot.WorkingMemories),
		WorkingMemoryRevisions: len(snapshot.WorkingMemoryHistory), GraphEdges: len(snapshot.GraphEdges),
		GraphEdgeRevisions: len(snapshot.GraphEdgeHistory), SourceImports: len(snapshot.SourceImports),
		SourceConversations: len(snapshot.SourceConversations), SourceNodes: len(snapshot.SourceNodes),
		SourceAssets: len(snapshot.SourceAssets), Episodes: len(snapshot.Episodes),
	}
	for _, embedding := range snapshot.Embeddings {
		report.VectorPayloadBytes += int64(len(embedding.Payload))
		report.Float32EquivalentBytes += int64(embedding.Dimensions) * 4
	}
	return report
}

func SQLiteMetrics(ctx context.Context, db *sql.DB, fileBytes int64) (DatabaseMetrics, error) {
	var pageCount, pageSize, freePages int64
	if err := db.QueryRowContext(ctx, "PRAGMA page_count").Scan(&pageCount); err != nil {
		return DatabaseMetrics{}, err
	}
	if err := db.QueryRowContext(ctx, "PRAGMA page_size").Scan(&pageSize); err != nil {
		return DatabaseMetrics{}, err
	}
	if err := db.QueryRowContext(ctx, "PRAGMA freelist_count").Scan(&freePages); err != nil {
		return DatabaseMetrics{}, err
	}
	return DatabaseMetrics{Engine: string(DialectSQLite), FileBytes: fileBytes, AllocatedBytes: pageCount * pageSize, FreeBytes: freePages * pageSize}, nil
}

func PostgresMetrics(ctx context.Context, db *sql.DB) (DatabaseMetrics, error) {
	metrics := DatabaseMetrics{Engine: string(DialectPostgres)}
	query := `SELECT
		COALESCE(sum(pg_relation_size(c.oid)), 0),
		COALESCE(sum(pg_indexes_size(c.oid)), 0),
		COALESCE(sum(pg_total_relation_size(c.oid)), 0)
	FROM pg_class c
	JOIN pg_namespace n ON n.oid = c.relnamespace
	WHERE n.nspname = 'continuity_benchmark' AND c.relkind IN ('r', 'm')`
	if err := db.QueryRowContext(ctx, query).Scan(&metrics.TableBytes, &metrics.IndexBytes, &metrics.AllocatedBytes); err != nil {
		return DatabaseMetrics{}, fmt.Errorf("storage benchmark: measure PostgreSQL schema: %w", err)
	}
	if err := db.QueryRowContext(ctx, "SELECT pg_database_size(current_database())").Scan(&metrics.DatabaseBytes); err != nil {
		return DatabaseMetrics{}, err
	}
	return metrics, nil
}
