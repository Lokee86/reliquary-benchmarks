DROP SCHEMA IF EXISTS continuity_benchmark CASCADE;
CREATE SCHEMA continuity_benchmark;
SET search_path TO continuity_benchmark;

CREATE TABLE archive_metadata (
    key text PRIMARY KEY,
    value text NOT NULL
);

CREATE TABLE conversations (
    id text PRIMARY KEY,
    title text NOT NULL,
    scope text NOT NULL,
    created_at timestamptz,
    updated_at timestamptz,
    last_turn_at timestamptz,
    completed_at timestamptz,
    first_sequence bigint NOT NULL,
    last_sequence bigint NOT NULL,
    turn_count bigint NOT NULL,
    archived boolean NOT NULL,
    deleted boolean NOT NULL
);
CREATE INDEX conversations_updated_at_idx ON conversations(updated_at);

CREATE TABLE turns (
    conversation_id text NOT NULL REFERENCES conversations(id),
    sequence bigint NOT NULL,
    id text NOT NULL UNIQUE,
    role text NOT NULL,
    content text NOT NULL,
    created_at timestamptz,
    metadata_json jsonb NOT NULL,
    PRIMARY KEY (conversation_id, sequence)
);
CREATE INDEX turns_created_at_idx ON turns(created_at);

CREATE TABLE fragments (
    id text PRIMARY KEY,
    conversation_id text NOT NULL REFERENCES conversations(id),
    start_sequence bigint NOT NULL,
    end_sequence bigint NOT NULL,
    text text NOT NULL,
    created_at timestamptz,
    summary_state text NOT NULL,
    embedding_state text NOT NULL
);
CREATE INDEX fragments_conversation_range_idx ON fragments(conversation_id, start_sequence, end_sequence);

CREATE TABLE fragment_jobs (
    fragment_id text NOT NULL REFERENCES fragments(id),
    job text NOT NULL,
    state text NOT NULL,
    reason text NOT NULL,
    started_at timestamptz,
    PRIMARY KEY (fragment_id, job)
);

CREATE TABLE summaries (
    id text PRIMARY KEY,
    fragment_id text NOT NULL UNIQUE REFERENCES fragments(id),
    text text NOT NULL,
    model text NOT NULL,
    version integer NOT NULL,
    created_at timestamptz
);

CREATE TABLE embedding_profiles (
    id text PRIMARY KEY,
    active_generation_id text NOT NULL,
    schema_version integer NOT NULL,
    claimed_provider text NOT NULL,
    model text NOT NULL,
    endpoint_reported_model text NOT NULL,
    model_revision text NOT NULL,
    model_artifact_digest text NOT NULL,
    native_dimensions integer NOT NULL,
    dimensions integer NOT NULL,
    dimension_strategy text NOT NULL,
    input_pipeline_version text NOT NULL,
    query_input_mode text NOT NULL,
    document_input_mode text NOT NULL,
    normalization text NOT NULL,
    probe_suite_version text NOT NULL,
    behavior_fingerprint text NOT NULL,
    compatibility_policy_version text NOT NULL,
    encoding text NOT NULL,
    vector_namespace text NOT NULL,
    probe_references_json jsonb NOT NULL,
    legacy boolean NOT NULL,
    created_at timestamptz
);

CREATE TABLE embedding_generations (
    id text PRIMARY KEY,
    profile_json jsonb NOT NULL,
    state text NOT NULL,
    expected_count bigint NOT NULL,
    completed_count bigint NOT NULL,
    source_population_digest text NOT NULL,
    created_at timestamptz,
    verified_at timestamptz,
    activated_at timestamptz,
    retired_at timestamptz,
    failure text NOT NULL
);

CREATE TABLE embeddings (
    fragment_id text PRIMARY KEY REFERENCES fragments(id),
    generation_id text NOT NULL,
    model text NOT NULL,
    dimensions integer NOT NULL,
    encoding text NOT NULL,
    created_at timestamptz,
    payload bytea NOT NULL,
    payload_bytes bigint NOT NULL
);
CREATE INDEX embeddings_generation_idx ON embeddings(generation_id, model, dimensions, encoding);

CREATE TABLE working_memories (
    id text PRIMARY KEY,
    revision bigint NOT NULL,
    category text NOT NULL,
    title text NOT NULL,
    content text NOT NULL,
    tags_json jsonb NOT NULL,
    metadata_json jsonb NOT NULL,
    scope text NOT NULL,
    sensitivity text NOT NULL,
    sensitivity_source text NOT NULL,
    type text NOT NULL,
    type_source text NOT NULL,
    lifecycle_state text NOT NULL,
    workflow_state text NOT NULL,
    archived boolean NOT NULL,
    superseded_by text NOT NULL,
    parent_id text NOT NULL,
    source_id text NOT NULL,
    content_source_id text NOT NULL,
    source_episode_id text NOT NULL,
    mutation_id text NOT NULL,
    created_at timestamptz,
    updated_at timestamptz
);
CREATE INDEX working_memories_scope_idx ON working_memories(scope, archived, updated_at);
CREATE INDEX working_memories_kind_idx ON working_memories(category, type, lifecycle_state);

CREATE TABLE working_memory_revisions (
    id text NOT NULL,
    revision bigint NOT NULL,
    category text NOT NULL,
    title text NOT NULL,
    content text NOT NULL,
    tags_json jsonb NOT NULL,
    metadata_json jsonb NOT NULL,
    scope text NOT NULL,
    sensitivity text NOT NULL,
    sensitivity_source text NOT NULL,
    type text NOT NULL,
    type_source text NOT NULL,
    lifecycle_state text NOT NULL,
    workflow_state text NOT NULL,
    archived boolean NOT NULL,
    superseded_by text NOT NULL,
    parent_id text NOT NULL,
    source_id text NOT NULL,
    content_source_id text NOT NULL,
    source_episode_id text NOT NULL,
    mutation_id text NOT NULL,
    created_at timestamptz,
    updated_at timestamptz,
    PRIMARY KEY (id, revision)
);
CREATE INDEX working_memory_revisions_scope_idx ON working_memory_revisions(scope, archived, updated_at);

CREATE TABLE graph_edges (
    edge_id text PRIMARY KEY,
    source text NOT NULL,
    target text NOT NULL,
    relation text NOT NULL,
    lane text NOT NULL,
    revision bigint NOT NULL,
    mutation_id text NOT NULL,
    confidence bigint NOT NULL,
    provenance text NOT NULL,
    pinned boolean NOT NULL,
    producer_version text NOT NULL,
    active boolean NOT NULL,
    timestamp numeric(20,0) NOT NULL
);
CREATE INDEX graph_edges_source_idx ON graph_edges(source, lane, active);
CREATE INDEX graph_edges_target_idx ON graph_edges(target, lane, active);

CREATE TABLE graph_edge_revisions (
    edge_id text NOT NULL,
    source text NOT NULL,
    target text NOT NULL,
    relation text NOT NULL,
    lane text NOT NULL,
    revision bigint NOT NULL,
    mutation_id text NOT NULL,
    confidence bigint NOT NULL,
    provenance text NOT NULL,
    pinned boolean NOT NULL,
    producer_version text NOT NULL,
    active boolean NOT NULL,
    timestamp numeric(20,0) NOT NULL,
    PRIMARY KEY (edge_id, revision)
);
CREATE INDEX graph_edge_revisions_source_idx ON graph_edge_revisions(source, lane, active);
CREATE INDEX graph_edge_revisions_target_idx ON graph_edge_revisions(target, lane, active);

CREATE TABLE source_imports (
    id text PRIMARY KEY,
    format text NOT NULL,
    archive_sha256 text NOT NULL,
    archive_bytes bigint NOT NULL,
    expanded_bytes bigint NOT NULL,
    started_at timestamptz,
    completed_at timestamptz,
    options_json text NOT NULL,
    diagnostics_json text NOT NULL
);

CREATE TABLE source_conversations (
    import_id text NOT NULL REFERENCES source_imports(id),
    branch_id text NOT NULL,
    source_conversation_id text NOT NULL,
    source_node_id text NOT NULL,
    parent_node_id text NOT NULL,
    branch_leaf_id text NOT NULL,
    title text NOT NULL,
    create_time text NOT NULL,
    update_time text NOT NULL,
    model_slug text NOT NULL,
    archived boolean NOT NULL,
    canonical boolean NOT NULL,
    shard_member text NOT NULL,
    metadata_json text NOT NULL,
    PRIMARY KEY (import_id, branch_id)
);

CREATE TABLE source_nodes (
    import_id text NOT NULL,
    branch_id text NOT NULL,
    node_id text NOT NULL,
    source_conversation_id text NOT NULL,
    parent_node_id text NOT NULL,
    content_type text NOT NULL,
    hidden_content text NOT NULL,
    message_metadata_json text NOT NULL,
    asset_refs_json text NOT NULL,
    PRIMARY KEY (import_id, branch_id, node_id),
    FOREIGN KEY (import_id, branch_id) REFERENCES source_conversations(import_id, branch_id)
);
CREATE INDEX source_nodes_conversation_idx ON source_nodes(source_conversation_id, node_id);

CREATE TABLE source_assets (
    import_id text NOT NULL REFERENCES source_imports(id),
    source_member text NOT NULL,
    source_asset_id text NOT NULL,
    original_name text NOT NULL,
    digest text NOT NULL,
    size bigint NOT NULL,
    mime text NOT NULL,
    extracted_path text NOT NULL,
    missing boolean NOT NULL,
    conversations text NOT NULL,
    messages text NOT NULL,
    PRIMARY KEY (import_id, source_member, source_asset_id)
);
CREATE INDEX source_assets_digest_idx ON source_assets(digest);

CREATE TABLE episodes (
    id text PRIMARY KEY,
    episode_sequence bigint NOT NULL UNIQUE,
    conversation_id text NOT NULL REFERENCES conversations(id),
    from_sequence bigint NOT NULL,
    to_sequence bigint NOT NULL,
    scope text NOT NULL,
    origin text NOT NULL,
    state text NOT NULL,
    source_completed_at timestamptz,
    created_at timestamptz,
    completed_at timestamptz
);
CREATE INDEX episodes_conversation_idx ON episodes(conversation_id, from_sequence, to_sequence);

CREATE TABLE episode_processing_passes (
    id text PRIMARY KEY,
    episode_id text NOT NULL REFERENCES episodes(id),
    source text NOT NULL,
    state text NOT NULL,
    attempt integer NOT NULL,
    model text NOT NULL,
    version text NOT NULL,
    memory_ids_json jsonb NOT NULL,
    rejected_count integer NOT NULL,
    error text NOT NULL,
    started_at timestamptz,
    completed_at timestamptz
);
CREATE INDEX episode_processing_episode_idx ON episode_processing_passes(episode_id, completed_at);

CREATE TABLE insomnia_episodes (
    id text PRIMARY KEY,
    conversation_id text NOT NULL REFERENCES conversations(id),
    from_sequence bigint NOT NULL,
    to_sequence bigint NOT NULL,
    scope text NOT NULL,
    source_completed_at timestamptz,
    queued_at timestamptz,
    state text NOT NULL,
    attempt_count integer NOT NULL,
    lease_owner text NOT NULL,
    lease_token text NOT NULL,
    lease_expires_at timestamptz,
    retry_after timestamptz,
    extractor_model text NOT NULL,
    extractor_version text NOT NULL,
    memory_ids_json jsonb NOT NULL,
    rejected_count integer NOT NULL,
    last_error text NOT NULL,
    completed_at timestamptz,
    terminal_at timestamptz,
    updated_at timestamptz
);
CREATE INDEX insomnia_state_idx ON insomnia_episodes(state, retry_after, queued_at);
