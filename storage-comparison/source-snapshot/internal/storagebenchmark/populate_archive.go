package storagebenchmark

import (
	"context"
	"database/sql"
	"fmt"

	"github.com/Lokee86/continuity-memory/internal/benchmarkdata"
)

func populateArchive(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	if err := insertMetadata(ctx, tx, dialect, snapshot); err != nil {
		return err
	}
	if err := insertConversations(ctx, tx, dialect, snapshot); err != nil {
		return err
	}
	if err := insertTurns(ctx, tx, dialect, snapshot); err != nil {
		return err
	}
	if err := insertFragments(ctx, tx, dialect, snapshot); err != nil {
		return err
	}
	if err := insertFragmentJobs(ctx, tx, dialect, snapshot); err != nil {
		return err
	}
	if err := insertSummaries(ctx, tx, dialect, snapshot); err != nil {
		return err
	}
	return insertEmbeddings(ctx, tx, dialect, snapshot)
}

func insertMetadata(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	insert, err := prepareInserter(ctx, tx, dialect, "archive_metadata", "key", "value")
	if err != nil {
		return err
	}
	defer insert.close()
	return insert.exec(ctx, "archive_id", snapshot.ArchiveID)
}

func insertConversations(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	insert, err := prepareInserter(ctx, tx, dialect, "conversations", "id", "title", "scope", "created_at", "updated_at", "last_turn_at", "completed_at", "first_sequence", "last_sequence", "turn_count", "archived", "deleted")
	if err != nil {
		return err
	}
	defer insert.close()
	for _, item := range snapshot.Conversations {
		if err := insert.exec(ctx, item.ID, item.Title, item.Scope, dbTime(dialect, item.CreatedAt), dbTime(dialect, item.UpdatedAt), dbTime(dialect, item.LastTurnAt), dbTime(dialect, item.CompletedAt), item.FirstSequence, item.LastSequence, item.TurnCount, item.Archived, item.Deleted); err != nil {
			return fmt.Errorf("insert conversation %q: %w", item.ID, err)
		}
	}
	return nil
}

func insertTurns(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	insert, err := prepareInserter(ctx, tx, dialect, "turns", "conversation_id", "sequence", "id", "role", "content", "created_at", "metadata_json")
	if err != nil {
		return err
	}
	defer insert.close()
	for _, item := range snapshot.Turns {
		metadata, err := dbJSON(dialect, item.Metadata)
		if err != nil {
			return err
		}
		if err = insert.exec(ctx, item.ConversationID, item.Sequence, item.ID, string(item.Role), item.Content, dbTime(dialect, item.CreatedAt), metadata); err != nil {
			return fmt.Errorf("insert turn %q: %w", item.ID, err)
		}
	}
	return nil
}

func insertFragments(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	insert, err := prepareInserter(ctx, tx, dialect, "fragments", "id", "conversation_id", "start_sequence", "end_sequence", "text", "created_at", "summary_state", "embedding_state")
	if err != nil {
		return err
	}
	defer insert.close()
	for _, item := range snapshot.Fragments {
		if err := insert.exec(ctx, item.ID, item.ConversationID, item.StartSequence, item.EndSequence, item.Text, dbTime(dialect, item.CreatedAt), string(item.SummaryState), string(item.EmbeddingState)); err != nil {
			return fmt.Errorf("insert fragment %q: %w", item.ID, err)
		}
	}
	return nil
}

func insertFragmentJobs(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	insert, err := prepareInserter(ctx, tx, dialect, "fragment_jobs", "fragment_id", "job", "state", "reason", "started_at")
	if err != nil {
		return err
	}
	defer insert.close()
	for _, item := range snapshot.FragmentJobs {
		if err := insert.exec(ctx, item.FragmentID, item.Job, string(item.State), item.Reason, dbNanoTime(dialect, item.StartedAt)); err != nil {
			return fmt.Errorf("insert fragment job %q/%s: %w", item.FragmentID, item.Job, err)
		}
	}
	return nil
}

func insertSummaries(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	insert, err := prepareInserter(ctx, tx, dialect, "summaries", "id", "fragment_id", "text", "model", "version", "created_at")
	if err != nil {
		return err
	}
	defer insert.close()
	for _, item := range snapshot.Summaries {
		if err := insert.exec(ctx, item.ID, item.FragmentID, item.Text, item.Model, item.Version, dbTime(dialect, item.CreatedAt)); err != nil {
			return fmt.Errorf("insert summary %q: %w", item.ID, err)
		}
	}
	return nil
}

func insertEmbeddings(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	if err := insertEmbeddingProfile(ctx, tx, dialect, snapshot); err != nil {
		return err
	}
	if err := insertEmbeddingGenerations(ctx, tx, dialect, snapshot); err != nil {
		return err
	}
	insert, err := prepareInserter(ctx, tx, dialect, "embeddings", "fragment_id", "generation_id", "model", "dimensions", "encoding", "created_at", "payload", "payload_bytes")
	if err != nil {
		return err
	}
	defer insert.close()
	for _, item := range snapshot.Embeddings {
		if err := insert.exec(ctx, item.FragmentID, item.GenerationID, item.Model, item.Dimensions, string(item.Encoding), dbNanoTime(dialect, item.CreatedAt), item.Payload, len(item.Payload)); err != nil {
			return fmt.Errorf("insert embedding %q: %w", item.FragmentID, err)
		}
	}
	return nil
}

func insertEmbeddingProfile(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	profile := snapshot.EmbeddingProfile
	if profile == nil {
		return nil
	}
	probes, err := dbJSON(dialect, profile.ProbeReferences)
	if err != nil {
		return err
	}
	insert, err := prepareInserter(ctx, tx, dialect, "embedding_profiles", "id", "active_generation_id", "schema_version", "claimed_provider", "model", "endpoint_reported_model", "model_revision", "model_artifact_digest", "native_dimensions", "dimensions", "dimension_strategy", "input_pipeline_version", "query_input_mode", "document_input_mode", "normalization", "probe_suite_version", "behavior_fingerprint", "compatibility_policy_version", "encoding", "vector_namespace", "probe_references_json", "legacy", "created_at")
	if err != nil {
		return err
	}
	defer insert.close()
	return insert.exec(ctx, profile.ID, profile.ActiveGenerationID, profile.SchemaVersion, profile.ClaimedProvider, profile.Model, profile.EndpointReportedModel, profile.ModelRevision, profile.ModelArtifactDigest, profile.NativeDimensions, profile.Dimensions, profile.DimensionStrategy, profile.InputPipelineVersion, profile.QueryInputMode, profile.DocumentInputMode, profile.Normalization, profile.ProbeSuiteVersion, profile.BehaviorFingerprint, profile.CompatibilityPolicyVersion, string(profile.Encoding), profile.VectorNamespace, probes, profile.Legacy, dbTime(dialect, profile.CreatedAt))
}

func insertEmbeddingGenerations(ctx context.Context, tx *sql.Tx, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	insert, err := prepareInserter(ctx, tx, dialect, "embedding_generations", "id", "profile_json", "state", "expected_count", "completed_count", "source_population_digest", "created_at", "verified_at", "activated_at", "retired_at", "failure")
	if err != nil {
		return err
	}
	defer insert.close()
	for _, item := range snapshot.EmbeddingGenerations {
		profile, err := dbJSON(dialect, item.Profile)
		if err != nil {
			return err
		}
		if err = insert.exec(ctx, item.ID, profile, string(item.State), item.ExpectedCount, item.CompletedCount, item.SourcePopulationDigest, dbTime(dialect, item.CreatedAt), dbTime(dialect, item.VerifiedAt), dbTime(dialect, item.ActivatedAt), dbTime(dialect, item.RetiredAt), item.Failure); err != nil {
			return fmt.Errorf("insert embedding generation %q: %w", item.ID, err)
		}
	}
	return nil
}
