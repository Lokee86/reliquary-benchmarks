package storagebenchmark

import (
	"context"
	"database/sql"
	"fmt"

	"github.com/Lokee86/continuity-memory/internal/benchmarkdata"
	"github.com/Lokee86/continuity-memory/internal/domain"
)

func insertWorkingMemoryHistory(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	insert, err := prepareInserter(ctx, tx, dialect, "working_memory_revisions", "id", "revision", "category", "title", "content", "tags_json", "metadata_json", "scope", "sensitivity", "sensitivity_source", "type", "type_source", "lifecycle_state", "workflow_state", "archived", "superseded_by", "parent_id", "source_id", "content_source_id", "source_episode_id", "mutation_id", "created_at", "updated_at")
	if err != nil {
		return err
	}
	defer insert.close()
	for _, item := range snapshot.WorkingMemoryHistory {
		if err := insertWorkingMemoryRevision(ctx, insert, dialect, item); err != nil {
			return err
		}
	}
	return nil
}

func insertWorkingMemoryRevision(ctx context.Context, insert *inserter, dialect Dialect, item domain.WorkingMemory) error {
	tags, err := dbJSON(dialect, item.Tags)
	if err != nil {
		return err
	}
	metadata, err := dbJSON(dialect, item.Metadata)
	if err != nil {
		return err
	}
	if err = insert.exec(ctx, item.ID, item.Revision, item.Category, item.Title, item.Content, tags, metadata, item.Scope, item.Sensitivity, item.SensitivitySource, item.Type, item.TypeSource, item.LifecycleState, item.WorkflowState, item.Archived, item.SupersededBy, item.ParentID, item.SourceID, item.ContentSourceID, item.SourceEpisodeID, item.MutationID, dbTime(dialect, item.CreatedAt), dbTime(dialect, item.UpdatedAt)); err != nil {
		return fmt.Errorf("insert working memory revision %q/%d: %w", item.ID, item.Revision, err)
	}
	return nil
}

func insertGraphEdgeHistory(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	insert, err := prepareInserter(ctx, tx, dialect, "graph_edge_revisions", "edge_id", "source", "target", "relation", "lane", "revision", "mutation_id", "confidence", "provenance", "pinned", "producer_version", "active", "timestamp")
	if err != nil {
		return err
	}
	defer insert.close()
	for _, item := range snapshot.GraphEdgeHistory {
		if err := insert.exec(ctx, item.EdgeID, item.Source, item.Target, item.Relation, item.Lane, item.Revision, item.MutationID, item.Confidence, item.Provenance, item.Pinned, item.ProducerVersion, item.Active, fmt.Sprint(item.Timestamp)); err != nil {
			return fmt.Errorf("insert graph edge revision %q/%d: %w", item.EdgeID, item.Revision, err)
		}
	}
	return nil
}
