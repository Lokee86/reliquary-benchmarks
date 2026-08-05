package storagebenchmark

import (
	"fmt"

	"github.com/Lokee86/continuity-memory/internal/benchmarkdata"
	"github.com/Lokee86/continuity-memory/internal/domain"
)

func (w *StreamWriter) WorkingMemory(item domain.WorkingMemory) error {
	return w.workingMemoryRow("working_memories", item)
}

func (w *StreamWriter) WorkingMemoryRevision(item domain.WorkingMemory) error {
	return w.workingMemoryRow("working_memory_revisions", item)
}

func (w *StreamWriter) workingMemoryRow(table string, item domain.WorkingMemory) error {
	tags, err := dbJSON(w.dialect, item.Tags)
	if err != nil {
		return err
	}
	metadata, err := dbJSON(w.dialect, item.Metadata)
	if err != nil {
		return err
	}
	err = w.row(table, []string{"id", "revision", "category", "title", "content", "tags_json", "metadata_json", "scope", "sensitivity", "sensitivity_source", "type", "type_source", "lifecycle_state", "workflow_state", "archived", "superseded_by", "parent_id", "source_id", "content_source_id", "source_episode_id", "mutation_id", "created_at", "updated_at"},
		item.ID, item.Revision, item.Category, item.Title, item.Content, tags, metadata, item.Scope, item.Sensitivity, item.SensitivitySource, item.Type, item.TypeSource, item.LifecycleState, item.WorkflowState, item.Archived, item.SupersededBy, item.ParentID, item.SourceID, item.ContentSourceID, item.SourceEpisodeID, item.MutationID, dbTime(w.dialect, item.CreatedAt), dbTime(w.dialect, item.UpdatedAt))
	if err != nil {
		return fmt.Errorf("insert %s %q/%d: %w", table, item.ID, item.Revision, err)
	}
	return nil
}

func (w *StreamWriter) GraphEdge(item benchmarkdata.GraphEdge) error {
	return w.graphEdgeRow("graph_edges", item)
}

func (w *StreamWriter) GraphEdgeRevision(item benchmarkdata.GraphEdge) error {
	return w.graphEdgeRow("graph_edge_revisions", item)
}

func (w *StreamWriter) graphEdgeRow(table string, item benchmarkdata.GraphEdge) error {
	err := w.row(table, []string{"edge_id", "source", "target", "relation", "lane", "revision", "mutation_id", "confidence", "provenance", "pinned", "producer_version", "active", "timestamp"},
		item.EdgeID, item.Source, item.Target, item.Relation, item.Lane, item.Revision, item.MutationID, item.Confidence, item.Provenance, item.Pinned, item.ProducerVersion, item.Active, fmt.Sprint(item.Timestamp))
	if err != nil {
		return fmt.Errorf("insert %s %q/%d: %w", table, item.EdgeID, item.Revision, err)
	}
	return nil
}
