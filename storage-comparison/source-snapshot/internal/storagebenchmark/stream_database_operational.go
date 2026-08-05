package storagebenchmark

import (
	"fmt"

	"github.com/Lokee86/continuity-memory/internal/benchmarkdata"
	"github.com/Lokee86/continuity-memory/internal/domain"
)

func (w *StreamWriter) SourceImport(item domain.SourceImport) error {
	err := w.row("source_imports", []string{"id", "format", "archive_sha256", "archive_bytes", "expanded_bytes", "started_at", "completed_at", "options_json", "diagnostics_json"},
		item.ID, item.Format, item.ArchiveSHA256, item.ArchiveBytes, item.ExpandedBytes, dbTime(w.dialect, item.StartedAt), dbTime(w.dialect, item.CompletedAt), item.OptionsJSON, item.DiagnosticsJSON)
	if err != nil {
		return fmt.Errorf("insert source import %q: %w", item.ID, err)
	}
	return nil
}

func (w *StreamWriter) SourceConversation(item domain.SourceConversation) error {
	err := w.row("source_conversations", []string{"import_id", "branch_id", "source_conversation_id", "source_node_id", "parent_node_id", "branch_leaf_id", "title", "create_time", "update_time", "model_slug", "archived", "canonical", "shard_member", "metadata_json"},
		item.ImportID, item.BranchID, item.SourceConversationID, item.SourceNodeID, item.ParentNodeID, item.BranchLeafID, item.Title, item.CreateTime, item.UpdateTime, item.ModelSlug, item.Archived, item.Canonical, item.ShardMember, item.MetadataJSON)
	if err != nil {
		return fmt.Errorf("insert source conversation %q: %w", item.BranchID, err)
	}
	return nil
}

func (w *StreamWriter) SourceNode(item domain.SourceNode) error {
	err := w.row("source_nodes", []string{"import_id", "branch_id", "node_id", "source_conversation_id", "parent_node_id", "content_type", "hidden_content", "message_metadata_json", "asset_refs_json"},
		item.ImportID, item.BranchID, item.NodeID, item.SourceConversationID, item.ParentNodeID, item.ContentType, item.HiddenContent, item.MessageMetadataJSON, item.AssetRefsJSON)
	if err != nil {
		return fmt.Errorf("insert source node %q: %w", item.NodeID, err)
	}
	return nil
}

func (w *StreamWriter) SourceAsset(item domain.SourceAsset) error {
	err := w.row("source_assets", []string{"import_id", "source_member", "source_asset_id", "original_name", "digest", "size", "mime", "extracted_path", "missing", "conversations", "messages"},
		item.ImportID, item.SourceMember, item.SourceAssetID, item.OriginalName, item.Digest, item.Size, item.MIME, item.ExtractedPath, item.Missing, item.Conversations, item.Messages)
	if err != nil {
		return fmt.Errorf("insert source asset %q: %w", item.SourceAssetID, err)
	}
	return nil
}

func (w *StreamWriter) Episode(item domain.Episode) error {
	err := w.row("episodes", []string{"id", "episode_sequence", "conversation_id", "from_sequence", "to_sequence", "scope", "origin", "state", "source_completed_at", "created_at", "completed_at"},
		item.ID, item.Sequence, item.ConversationID, item.FromSequence, item.ToSequence, item.Scope, string(item.Origin), string(item.State), dbTime(w.dialect, item.SourceCompletedAt), dbTime(w.dialect, item.CreatedAt), dbTime(w.dialect, item.CompletedAt))
	if err != nil {
		return fmt.Errorf("insert episode %q: %w", item.ID, err)
	}
	return nil
}

func (w *StreamWriter) EpisodeProcessing(item domain.EpisodeProcessingPass) error {
	memoryIDs, err := dbJSON(w.dialect, item.MemoryIDs)
	if err != nil {
		return err
	}
	err = w.row("episode_processing_passes", []string{"id", "episode_id", "source", "state", "attempt", "model", "version", "memory_ids_json", "rejected_count", "error", "started_at", "completed_at"},
		item.ID, item.EpisodeID, string(item.Source), string(item.State), item.Attempt, item.Model, item.Version, memoryIDs, item.RejectedCount, item.Error, dbTime(w.dialect, item.StartedAt), dbTime(w.dialect, item.CompletedAt))
	if err != nil {
		return fmt.Errorf("insert episode pass %q: %w", item.ID, err)
	}
	return nil
}

func (w *StreamWriter) InsomniaEpisode(item domain.InsomniaEpisode) error {
	memoryIDs, err := dbJSON(w.dialect, item.MemoryIDs)
	if err != nil {
		return err
	}
	err = w.row("insomnia_episodes", []string{"id", "conversation_id", "from_sequence", "to_sequence", "scope", "source_completed_at", "queued_at", "state", "attempt_count", "lease_owner", "lease_token", "lease_expires_at", "retry_after", "extractor_model", "extractor_version", "memory_ids_json", "rejected_count", "last_error", "completed_at", "terminal_at", "updated_at"},
		item.ID, item.ConversationID, item.FromSequence, item.ToSequence, item.Scope, dbTime(w.dialect, item.SourceCompletedAt), dbTime(w.dialect, item.QueuedAt), string(item.State), item.AttemptCount, item.LeaseOwner, item.LeaseToken, dbTime(w.dialect, item.LeaseExpiresAt), dbTime(w.dialect, item.RetryAfter), item.ExtractorModel, item.ExtractorVersion, memoryIDs, item.RejectedCount, item.LastError, dbTime(w.dialect, item.CompletedAt), dbTime(w.dialect, item.TerminalAt), dbTime(w.dialect, item.UpdatedAt))
	if err != nil {
		return fmt.Errorf("insert insomnia episode %q: %w", item.ID, err)
	}
	return nil
}

var _ benchmarkdata.Sink = (*StreamWriter)(nil)
