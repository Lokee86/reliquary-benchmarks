package storagebenchmark

import (
	"context"
	"database/sql"
	"fmt"

	"github.com/Lokee86/continuity-memory/internal/benchmarkdata"
)

func populateMemory(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	if err := insertWorkingMemories(ctx, tx, dialect, snapshot); err != nil {
		return err
	}
	if err := insertWorkingMemoryHistory(ctx, tx, dialect, snapshot); err != nil {
		return err
	}
	if err := insertGraphEdges(ctx, tx, dialect, snapshot); err != nil {
		return err
	}
	if err := insertGraphEdgeHistory(ctx, tx, dialect, snapshot); err != nil {
		return err
	}
	if err := insertSourceData(ctx, tx, dialect, snapshot); err != nil {
		return err
	}
	return insertEpisodes(ctx, tx, dialect, snapshot)
}

func insertWorkingMemories(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	insert, err := prepareInserter(ctx, tx, dialect, "working_memories", "id", "revision", "category", "title", "content", "tags_json", "metadata_json", "scope", "sensitivity", "sensitivity_source", "type", "type_source", "lifecycle_state", "workflow_state", "archived", "superseded_by", "parent_id", "source_id", "content_source_id", "source_episode_id", "mutation_id", "created_at", "updated_at")
	if err != nil {
		return err
	}
	defer insert.close()
	for _, item := range snapshot.WorkingMemories {
		tags, err := dbJSON(dialect, item.Tags)
		if err != nil {
			return err
		}
		metadata, err := dbJSON(dialect, item.Metadata)
		if err != nil {
			return err
		}
		if err = insert.exec(ctx, item.ID, item.Revision, item.Category, item.Title, item.Content, tags, metadata, item.Scope, item.Sensitivity, item.SensitivitySource, item.Type, item.TypeSource, item.LifecycleState, item.WorkflowState, item.Archived, item.SupersededBy, item.ParentID, item.SourceID, item.ContentSourceID, item.SourceEpisodeID, item.MutationID, dbTime(dialect, item.CreatedAt), dbTime(dialect, item.UpdatedAt)); err != nil {
			return fmt.Errorf("insert working memory %q: %w", item.ID, err)
		}
	}
	return nil
}

func insertGraphEdges(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	insert, err := prepareInserter(ctx, tx, dialect, "graph_edges", "edge_id", "source", "target", "relation", "lane", "revision", "mutation_id", "confidence", "provenance", "pinned", "producer_version", "active", "timestamp")
	if err != nil {
		return err
	}
	defer insert.close()
	for _, item := range snapshot.GraphEdges {
		if err := insert.exec(ctx, item.EdgeID, item.Source, item.Target, item.Relation, item.Lane, item.Revision, item.MutationID, item.Confidence, item.Provenance, item.Pinned, item.ProducerVersion, item.Active, fmt.Sprint(item.Timestamp)); err != nil {
			return fmt.Errorf("insert graph edge %q: %w", item.EdgeID, err)
		}
	}
	return nil
}

func insertSourceData(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	if err := insertSourceImports(ctx, tx, dialect, snapshot); err != nil {
		return err
	}
	if err := insertSourceConversations(ctx, tx, dialect, snapshot); err != nil {
		return err
	}
	if err := insertSourceNodes(ctx, tx, dialect, snapshot); err != nil {
		return err
	}
	return insertSourceAssets(ctx, tx, dialect, snapshot)
}

func insertSourceImports(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	insert, err := prepareInserter(ctx, tx, dialect, "source_imports", "id", "format", "archive_sha256", "archive_bytes", "expanded_bytes", "started_at", "completed_at", "options_json", "diagnostics_json")
	if err != nil {
		return err
	}
	defer insert.close()
	for _, item := range snapshot.SourceImports {
		if err := insert.exec(ctx, item.ID, item.Format, item.ArchiveSHA256, item.ArchiveBytes, item.ExpandedBytes, dbTime(dialect, item.StartedAt), dbTime(dialect, item.CompletedAt), item.OptionsJSON, item.DiagnosticsJSON); err != nil {
			return fmt.Errorf("insert source import %q: %w", item.ID, err)
		}
	}
	return nil
}

func insertSourceConversations(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	insert, err := prepareInserter(ctx, tx, dialect, "source_conversations", "import_id", "branch_id", "source_conversation_id", "source_node_id", "parent_node_id", "branch_leaf_id", "title", "create_time", "update_time", "model_slug", "archived", "canonical", "shard_member", "metadata_json")
	if err != nil {
		return err
	}
	defer insert.close()
	for _, item := range snapshot.SourceConversations {
		if err := insert.exec(ctx, item.ImportID, item.BranchID, item.SourceConversationID, item.SourceNodeID, item.ParentNodeID, item.BranchLeafID, item.Title, item.CreateTime, item.UpdateTime, item.ModelSlug, item.Archived, item.Canonical, item.ShardMember, item.MetadataJSON); err != nil {
			return fmt.Errorf("insert source conversation %q: %w", item.BranchID, err)
		}
	}
	return nil
}

func insertSourceNodes(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	insert, err := prepareInserter(ctx, tx, dialect, "source_nodes", "import_id", "branch_id", "node_id", "source_conversation_id", "parent_node_id", "content_type", "hidden_content", "message_metadata_json", "asset_refs_json")
	if err != nil {
		return err
	}
	defer insert.close()
	for _, item := range snapshot.SourceNodes {
		if err := insert.exec(ctx, item.ImportID, item.BranchID, item.NodeID, item.SourceConversationID, item.ParentNodeID, item.ContentType, item.HiddenContent, item.MessageMetadataJSON, item.AssetRefsJSON); err != nil {
			return fmt.Errorf("insert source node %q: %w", item.NodeID, err)
		}
	}
	return nil
}

func insertSourceAssets(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	insert, err := prepareInserter(ctx, tx, dialect, "source_assets", "import_id", "source_member", "source_asset_id", "original_name", "digest", "size", "mime", "extracted_path", "missing", "conversations", "messages")
	if err != nil {
		return err
	}
	defer insert.close()
	for _, item := range snapshot.SourceAssets {
		if err := insert.exec(ctx, item.ImportID, item.SourceMember, item.SourceAssetID, item.OriginalName, item.Digest, item.Size, item.MIME, item.ExtractedPath, item.Missing, item.Conversations, item.Messages); err != nil {
			return fmt.Errorf("insert source asset %q: %w", item.SourceAssetID, err)
		}
	}
	return nil
}

func insertEpisodes(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	if err := insertEpisodeRows(ctx, tx, dialect, snapshot); err != nil {
		return err
	}
	if err := insertEpisodePasses(ctx, tx, dialect, snapshot); err != nil {
		return err
	}
	return insertInsomniaEpisodes(ctx, tx, dialect, snapshot)
}

func insertEpisodeRows(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	insert, err := prepareInserter(ctx, tx, dialect, "episodes", "id", "episode_sequence", "conversation_id", "from_sequence", "to_sequence", "scope", "origin", "state", "source_completed_at", "created_at", "completed_at")
	if err != nil {
		return err
	}
	defer insert.close()
	for _, item := range snapshot.Episodes {
		if err := insert.exec(ctx, item.ID, item.Sequence, item.ConversationID, item.FromSequence, item.ToSequence, item.Scope, string(item.Origin), string(item.State), dbTime(dialect, item.SourceCompletedAt), dbTime(dialect, item.CreatedAt), dbTime(dialect, item.CompletedAt)); err != nil {
			return fmt.Errorf("insert episode %q: %w", item.ID, err)
		}
	}
	return nil
}

func insertEpisodePasses(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	insert, err := prepareInserter(ctx, tx, dialect, "episode_processing_passes", "id", "episode_id", "source", "state", "attempt", "model", "version", "memory_ids_json", "rejected_count", "error", "started_at", "completed_at")
	if err != nil {
		return err
	}
	defer insert.close()
	for _, item := range snapshot.EpisodeProcessing {
		memoryIDs, err := dbJSON(dialect, item.MemoryIDs)
		if err != nil {
			return err
		}
		if err = insert.exec(ctx, item.ID, item.EpisodeID, string(item.Source), string(item.State), item.Attempt, item.Model, item.Version, memoryIDs, item.RejectedCount, item.Error, dbTime(dialect, item.StartedAt), dbTime(dialect, item.CompletedAt)); err != nil {
			return fmt.Errorf("insert episode pass %q: %w", item.ID, err)
		}
	}
	return nil
}

func insertInsomniaEpisodes(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	insert, err := prepareInserter(ctx, tx, dialect, "insomnia_episodes", "id", "conversation_id", "from_sequence", "to_sequence", "scope", "source_completed_at", "queued_at", "state", "attempt_count", "lease_owner", "lease_token", "lease_expires_at", "retry_after", "extractor_model", "extractor_version", "memory_ids_json", "rejected_count", "last_error", "completed_at", "terminal_at", "updated_at")
	if err != nil {
		return err
	}
	defer insert.close()
	for _, item := range snapshot.InsomniaEpisodes {
		memoryIDs, err := dbJSON(dialect, item.MemoryIDs)
		if err != nil {
			return err
		}
		if err = insert.exec(ctx, item.ID, item.ConversationID, item.FromSequence, item.ToSequence, item.Scope, dbTime(dialect, item.SourceCompletedAt), dbTime(dialect, item.QueuedAt), string(item.State), item.AttemptCount, item.LeaseOwner, item.LeaseToken, dbTime(dialect, item.LeaseExpiresAt), dbTime(dialect, item.RetryAfter), item.ExtractorModel, item.ExtractorVersion, memoryIDs, item.RejectedCount, item.LastError, dbTime(dialect, item.CompletedAt), dbTime(dialect, item.TerminalAt), dbTime(dialect, item.UpdatedAt)); err != nil {
			return fmt.Errorf("insert insomnia episode %q: %w", item.ID, err)
		}
	}
	return nil
}
