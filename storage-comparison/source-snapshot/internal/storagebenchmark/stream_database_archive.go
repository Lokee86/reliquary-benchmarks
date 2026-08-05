package storagebenchmark

import (
	"fmt"

	"github.com/Lokee86/continuity-memory/internal/benchmarkdata"
	"github.com/Lokee86/continuity-memory/internal/domain"
)

func (w *StreamWriter) Archive(value string) error {
	return w.row("archive_metadata", []string{"key", "value"}, "archive_id", value)
}

func (w *StreamWriter) Conversation(item domain.ConversationSummary) error {
	err := w.row("conversations", []string{"id", "title", "scope", "created_at", "updated_at", "last_turn_at", "completed_at", "first_sequence", "last_sequence", "turn_count", "archived", "deleted"},
		item.ID, item.Title, item.Scope, dbTime(w.dialect, item.CreatedAt), dbTime(w.dialect, item.UpdatedAt), dbTime(w.dialect, item.LastTurnAt), dbTime(w.dialect, item.CompletedAt), item.FirstSequence, item.LastSequence, item.TurnCount, item.Archived, item.Deleted)
	if err != nil {
		return fmt.Errorf("insert conversation %q: %w", item.ID, err)
	}
	return nil
}

func (w *StreamWriter) Turn(item domain.Turn) error {
	metadata, err := dbJSON(w.dialect, item.Metadata)
	if err != nil {
		return err
	}
	err = w.row("turns", []string{"conversation_id", "sequence", "id", "role", "content", "created_at", "metadata_json"},
		item.ConversationID, item.Sequence, item.ID, string(item.Role), item.Content, dbTime(w.dialect, item.CreatedAt), metadata)
	if err != nil {
		return fmt.Errorf("insert turn %q: %w", item.ID, err)
	}
	return nil
}

func (w *StreamWriter) Fragment(item domain.Fragment) error {
	err := w.row("fragments", []string{"id", "conversation_id", "start_sequence", "end_sequence", "text", "created_at", "summary_state", "embedding_state"},
		item.ID, item.ConversationID, item.StartSequence, item.EndSequence, item.Text, dbTime(w.dialect, item.CreatedAt), string(item.SummaryState), string(item.EmbeddingState))
	if err != nil {
		return fmt.Errorf("insert fragment %q: %w", item.ID, err)
	}
	return nil
}

func (w *StreamWriter) FragmentJob(item benchmarkdata.FragmentJob) error {
	err := w.row("fragment_jobs", []string{"fragment_id", "job", "state", "reason", "started_at"},
		item.FragmentID, item.Job, string(item.State), item.Reason, dbNanoTime(w.dialect, item.StartedAt))
	if err != nil {
		return fmt.Errorf("insert fragment job %q/%s: %w", item.FragmentID, item.Job, err)
	}
	return nil
}

func (w *StreamWriter) Summary(item domain.Summary) error {
	err := w.row("summaries", []string{"id", "fragment_id", "text", "model", "version", "created_at"},
		item.ID, item.FragmentID, item.Text, item.Model, item.Version, dbTime(w.dialect, item.CreatedAt))
	if err != nil {
		return fmt.Errorf("insert summary %q: %w", item.ID, err)
	}
	return nil
}

func (w *StreamWriter) EmbeddingProfile(item domain.EmbeddingProfile) error {
	probes, err := dbJSON(w.dialect, item.ProbeReferences)
	if err != nil {
		return err
	}
	return w.row("embedding_profiles", []string{"id", "active_generation_id", "schema_version", "claimed_provider", "model", "endpoint_reported_model", "model_revision", "model_artifact_digest", "native_dimensions", "dimensions", "dimension_strategy", "input_pipeline_version", "query_input_mode", "document_input_mode", "normalization", "probe_suite_version", "behavior_fingerprint", "compatibility_policy_version", "encoding", "vector_namespace", "probe_references_json", "legacy", "created_at"},
		item.ID, item.ActiveGenerationID, item.SchemaVersion, item.ClaimedProvider, item.Model, item.EndpointReportedModel, item.ModelRevision, item.ModelArtifactDigest, item.NativeDimensions, item.Dimensions, item.DimensionStrategy, item.InputPipelineVersion, item.QueryInputMode, item.DocumentInputMode, item.Normalization, item.ProbeSuiteVersion, item.BehaviorFingerprint, item.CompatibilityPolicyVersion, string(item.Encoding), item.VectorNamespace, probes, item.Legacy, dbTime(w.dialect, item.CreatedAt))
}

func (w *StreamWriter) EmbeddingGeneration(item domain.EmbeddingGeneration) error {
	profile, err := dbJSON(w.dialect, item.Profile)
	if err != nil {
		return err
	}
	err = w.row("embedding_generations", []string{"id", "profile_json", "state", "expected_count", "completed_count", "source_population_digest", "created_at", "verified_at", "activated_at", "retired_at", "failure"},
		item.ID, profile, string(item.State), item.ExpectedCount, item.CompletedCount, item.SourcePopulationDigest, dbTime(w.dialect, item.CreatedAt), dbTime(w.dialect, item.VerifiedAt), dbTime(w.dialect, item.ActivatedAt), dbTime(w.dialect, item.RetiredAt), item.Failure)
	if err != nil {
		return fmt.Errorf("insert embedding generation %q: %w", item.ID, err)
	}
	return nil
}

func (w *StreamWriter) Embedding(item benchmarkdata.Embedding) error {
	err := w.row("embeddings", []string{"fragment_id", "generation_id", "model", "dimensions", "encoding", "created_at", "payload", "payload_bytes"},
		item.FragmentID, item.GenerationID, item.Model, item.Dimensions, string(item.Encoding), dbNanoTime(w.dialect, item.CreatedAt), item.Payload, len(item.Payload))
	if err != nil {
		return fmt.Errorf("insert embedding %q: %w", item.FragmentID, err)
	}
	return nil
}
