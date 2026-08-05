PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS insomnia_episodes;
DROP TABLE IF EXISTS episode_processing_passes;
DROP TABLE IF EXISTS episodes;
DROP TABLE IF EXISTS source_assets;
DROP TABLE IF EXISTS source_nodes;
DROP TABLE IF EXISTS source_conversations;
DROP TABLE IF EXISTS source_imports;
DROP TABLE IF EXISTS graph_edge_revisions;
DROP TABLE IF EXISTS graph_edges;
DROP TABLE IF EXISTS working_memory_revisions;
DROP TABLE IF EXISTS working_memories;
DROP TABLE IF EXISTS embeddings;
DROP TABLE IF EXISTS embedding_generations;
DROP TABLE IF EXISTS embedding_profiles;
DROP TABLE IF EXISTS summaries;
DROP TABLE IF EXISTS fragment_jobs;
DROP TABLE IF EXISTS fragments;
DROP TABLE IF EXISTS turns;
DROP TABLE IF EXISTS conversations;
DROP TABLE IF EXISTS archive_metadata;

CREATE TABLE archive_metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
) WITHOUT ROWID;

CREATE TABLE conversations (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    scope TEXT NOT NULL,
    created_at TEXT,
    updated_at TEXT,
    last_turn_at TEXT,
    completed_at TEXT,
    first_sequence INTEGER NOT NULL,
    last_sequence INTEGER NOT NULL,
    turn_count INTEGER NOT NULL,
    archived INTEGER NOT NULL,
    deleted INTEGER NOT NULL
) WITHOUT ROWID;
CREATE INDEX conversations_updated_at_idx ON conversations(updated_at);

CREATE TABLE turns (
    conversation_id TEXT NOT NULL REFERENCES conversations(id),
    sequence INTEGER NOT NULL,
    id TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT,
    metadata_json TEXT NOT NULL,
    PRIMARY KEY (conversation_id, sequence)
) WITHOUT ROWID;
CREATE INDEX turns_created_at_idx ON turns(created_at);

CREATE TABLE fragments (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversations(id),
    start_sequence INTEGER NOT NULL,
    end_sequence INTEGER NOT NULL,
    text TEXT NOT NULL,
    created_at TEXT,
    summary_state TEXT NOT NULL,
    embedding_state TEXT NOT NULL
) WITHOUT ROWID;
CREATE INDEX fragments_conversation_range_idx ON fragments(conversation_id, start_sequence, end_sequence);

CREATE TABLE fragment_jobs (
    fragment_id TEXT NOT NULL REFERENCES fragments(id),
    job TEXT NOT NULL,
    state TEXT NOT NULL,
    reason TEXT NOT NULL,
    started_at TEXT,
    PRIMARY KEY (fragment_id, job)
) WITHOUT ROWID;

CREATE TABLE summaries (
    id TEXT PRIMARY KEY,
    fragment_id TEXT NOT NULL UNIQUE REFERENCES fragments(id),
    text TEXT NOT NULL,
    model TEXT NOT NULL,
    version INTEGER NOT NULL,
    created_at TEXT
) WITHOUT ROWID;

CREATE TABLE embedding_profiles (
    id TEXT PRIMARY KEY,
    active_generation_id TEXT NOT NULL,
    schema_version INTEGER NOT NULL,
    claimed_provider TEXT NOT NULL,
    model TEXT NOT NULL,
    endpoint_reported_model TEXT NOT NULL,
    model_revision TEXT NOT NULL,
    model_artifact_digest TEXT NOT NULL,
    native_dimensions INTEGER NOT NULL,
    dimensions INTEGER NOT NULL,
    dimension_strategy TEXT NOT NULL,
    input_pipeline_version TEXT NOT NULL,
    query_input_mode TEXT NOT NULL,
    document_input_mode TEXT NOT NULL,
    normalization TEXT NOT NULL,
    probe_suite_version TEXT NOT NULL,
    behavior_fingerprint TEXT NOT NULL,
    compatibility_policy_version TEXT NOT NULL,
    encoding TEXT NOT NULL,
    vector_namespace TEXT NOT NULL,
    probe_references_json TEXT NOT NULL,
    legacy INTEGER NOT NULL,
    created_at TEXT
) WITHOUT ROWID;

CREATE TABLE embedding_generations (
    id TEXT PRIMARY KEY,
    profile_json TEXT NOT NULL,
    state TEXT NOT NULL,
    expected_count INTEGER NOT NULL,
    completed_count INTEGER NOT NULL,
    source_population_digest TEXT NOT NULL,
    created_at TEXT,
    verified_at TEXT,
    activated_at TEXT,
    retired_at TEXT,
    failure TEXT NOT NULL
) WITHOUT ROWID;

CREATE TABLE embeddings (
    fragment_id TEXT PRIMARY KEY REFERENCES fragments(id),
    generation_id TEXT NOT NULL,
    model TEXT NOT NULL,
    dimensions INTEGER NOT NULL,
    encoding TEXT NOT NULL,
    created_at TEXT,
    payload BLOB NOT NULL,
    payload_bytes INTEGER NOT NULL
) WITHOUT ROWID;
CREATE INDEX embeddings_generation_idx ON embeddings(generation_id, model, dimensions, encoding);

CREATE TABLE working_memories (
    id TEXT PRIMARY KEY,
    revision INTEGER NOT NULL,
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    tags_json TEXT NOT NULL,
    metadata_json TEXT NOT NULL,
    scope TEXT NOT NULL,
    sensitivity TEXT NOT NULL,
    sensitivity_source TEXT NOT NULL,
    type TEXT NOT NULL,
    type_source TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    workflow_state TEXT NOT NULL,
    archived INTEGER NOT NULL,
    superseded_by TEXT NOT NULL,
    parent_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    content_source_id TEXT NOT NULL,
    source_episode_id TEXT NOT NULL,
    mutation_id TEXT NOT NULL,
    created_at TEXT,
    updated_at TEXT
) WITHOUT ROWID;
CREATE INDEX working_memories_scope_idx ON working_memories(scope, archived, updated_at);
CREATE INDEX working_memories_kind_idx ON working_memories(category, type, lifecycle_state);

CREATE TABLE working_memory_revisions (
    id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    tags_json TEXT NOT NULL,
    metadata_json TEXT NOT NULL,
    scope TEXT NOT NULL,
    sensitivity TEXT NOT NULL,
    sensitivity_source TEXT NOT NULL,
    type TEXT NOT NULL,
    type_source TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    workflow_state TEXT NOT NULL,
    archived INTEGER NOT NULL,
    superseded_by TEXT NOT NULL,
    parent_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    content_source_id TEXT NOT NULL,
    source_episode_id TEXT NOT NULL,
    mutation_id TEXT NOT NULL,
    created_at TEXT,
    updated_at TEXT,
    PRIMARY KEY (id, revision)
) WITHOUT ROWID;
CREATE INDEX working_memory_revisions_scope_idx ON working_memory_revisions(scope, archived, updated_at);

CREATE TABLE graph_edges (
    edge_id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    target TEXT NOT NULL,
    relation TEXT NOT NULL,
    lane TEXT NOT NULL,
    revision INTEGER NOT NULL,
    mutation_id TEXT NOT NULL,
    confidence INTEGER NOT NULL,
    provenance TEXT NOT NULL,
    pinned INTEGER NOT NULL,
    producer_version TEXT NOT NULL,
    active INTEGER NOT NULL,
    timestamp INTEGER NOT NULL
) WITHOUT ROWID;
CREATE INDEX graph_edges_source_idx ON graph_edges(source, lane, active);
CREATE INDEX graph_edges_target_idx ON graph_edges(target, lane, active);

CREATE TABLE graph_edge_revisions (
    edge_id TEXT NOT NULL,
    source TEXT NOT NULL,
    target TEXT NOT NULL,
    relation TEXT NOT NULL,
    lane TEXT NOT NULL,
    revision INTEGER NOT NULL,
    mutation_id TEXT NOT NULL,
    confidence INTEGER NOT NULL,
    provenance TEXT NOT NULL,
    pinned INTEGER NOT NULL,
    producer_version TEXT NOT NULL,
    active INTEGER NOT NULL,
    timestamp INTEGER NOT NULL,
    PRIMARY KEY (edge_id, revision)
) WITHOUT ROWID;
CREATE INDEX graph_edge_revisions_source_idx ON graph_edge_revisions(source, lane, active);
CREATE INDEX graph_edge_revisions_target_idx ON graph_edge_revisions(target, lane, active);

CREATE TABLE source_imports (
    id TEXT PRIMARY KEY,
    format TEXT NOT NULL,
    archive_sha256 TEXT NOT NULL,
    archive_bytes INTEGER NOT NULL,
    expanded_bytes INTEGER NOT NULL,
    started_at TEXT,
    completed_at TEXT,
    options_json TEXT NOT NULL,
    diagnostics_json TEXT NOT NULL
) WITHOUT ROWID;

CREATE TABLE source_conversations (
    import_id TEXT NOT NULL REFERENCES source_imports(id),
    branch_id TEXT NOT NULL,
    source_conversation_id TEXT NOT NULL,
    source_node_id TEXT NOT NULL,
    parent_node_id TEXT NOT NULL,
    branch_leaf_id TEXT NOT NULL,
    title TEXT NOT NULL,
    create_time TEXT NOT NULL,
    update_time TEXT NOT NULL,
    model_slug TEXT NOT NULL,
    archived INTEGER NOT NULL,
    canonical INTEGER NOT NULL,
    shard_member TEXT NOT NULL,
    metadata_json TEXT NOT NULL,
    PRIMARY KEY (import_id, branch_id)
) WITHOUT ROWID;

CREATE TABLE source_nodes (
    import_id TEXT NOT NULL,
    branch_id TEXT NOT NULL,
    node_id TEXT NOT NULL,
    source_conversation_id TEXT NOT NULL,
    parent_node_id TEXT NOT NULL,
    content_type TEXT NOT NULL,
    hidden_content TEXT NOT NULL,
    message_metadata_json TEXT NOT NULL,
    asset_refs_json TEXT NOT NULL,
    PRIMARY KEY (import_id, branch_id, node_id),
    FOREIGN KEY (import_id, branch_id) REFERENCES source_conversations(import_id, branch_id)
) WITHOUT ROWID;
CREATE INDEX source_nodes_conversation_idx ON source_nodes(source_conversation_id, node_id);

CREATE TABLE source_assets (
    import_id TEXT NOT NULL REFERENCES source_imports(id),
    source_member TEXT NOT NULL,
    source_asset_id TEXT NOT NULL,
    original_name TEXT NOT NULL,
    digest TEXT NOT NULL,
    size INTEGER NOT NULL,
    mime TEXT NOT NULL,
    extracted_path TEXT NOT NULL,
    missing INTEGER NOT NULL,
    conversations TEXT NOT NULL,
    messages TEXT NOT NULL,
    PRIMARY KEY (import_id, source_member, source_asset_id)
) WITHOUT ROWID;
CREATE INDEX source_assets_digest_idx ON source_assets(digest);

CREATE TABLE episodes (
    id TEXT PRIMARY KEY,
    episode_sequence INTEGER NOT NULL UNIQUE,
    conversation_id TEXT NOT NULL REFERENCES conversations(id),
    from_sequence INTEGER NOT NULL,
    to_sequence INTEGER NOT NULL,
    scope TEXT NOT NULL,
    origin TEXT NOT NULL,
    state TEXT NOT NULL,
    source_completed_at TEXT,
    created_at TEXT,
    completed_at TEXT
) WITHOUT ROWID;
CREATE INDEX episodes_conversation_idx ON episodes(conversation_id, from_sequence, to_sequence);

CREATE TABLE episode_processing_passes (
    id TEXT PRIMARY KEY,
    episode_id TEXT NOT NULL REFERENCES episodes(id),
    source TEXT NOT NULL,
    state TEXT NOT NULL,
    attempt INTEGER NOT NULL,
    model TEXT NOT NULL,
    version TEXT NOT NULL,
    memory_ids_json TEXT NOT NULL,
    rejected_count INTEGER NOT NULL,
    error TEXT NOT NULL,
    started_at TEXT,
    completed_at TEXT
) WITHOUT ROWID;
CREATE INDEX episode_processing_episode_idx ON episode_processing_passes(episode_id, completed_at);

CREATE TABLE insomnia_episodes (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversations(id),
    from_sequence INTEGER NOT NULL,
    to_sequence INTEGER NOT NULL,
    scope TEXT NOT NULL,
    source_completed_at TEXT,
    queued_at TEXT,
    state TEXT NOT NULL,
    attempt_count INTEGER NOT NULL,
    lease_owner TEXT NOT NULL,
    lease_token TEXT NOT NULL,
    lease_expires_at TEXT,
    retry_after TEXT,
    extractor_model TEXT NOT NULL,
    extractor_version TEXT NOT NULL,
    memory_ids_json TEXT NOT NULL,
    rejected_count INTEGER NOT NULL,
    last_error TEXT NOT NULL,
    completed_at TEXT,
    terminal_at TEXT,
    updated_at TEXT
) WITHOUT ROWID;
CREATE INDEX insomnia_state_idx ON insomnia_episodes(state, retry_after, queued_at);
