# Proprietary boundary

This repository is deliberately separated from the Continuity product repository while preserving the benchmark itself in full.

Included:

- benchmark methodology and configuration records;
- the exact benchmark-specific dataset adapter, ingestion command, runner, agent harness, and tests;
- all prepared reader/private corpora generated for the authoritative run and every retry subset;
- raw reader answers and tool traces;
- retry, shard, and pilot results;
- grading inputs, outputs, rationales, and adjudications;
- aggregate preparation and ingestion audit metadata;
- standalone reporting and verification scripts;
- storage-comparison reports, schemas, benchmark-specific source snapshots, and reproducibility metadata.

The source snapshot retains its original imports of private Continuity interfaces so the integration boundary is visible. Those imports do not make the snapshot independently buildable, because their implementation packages are intentionally absent.

Excluded:

- Continuity product implementation packages outside the benchmark-specific directories;
- `.cva` archives and other product-specific binary stores;
- generated SQLite databases and PostgreSQL data directories, which are reproducible outputs rather than source artifacts;
- API keys, `.env` files, credentials, and local user paths;
- Continuity Git history;
- the original downloaded LongMemEval dataset file, which remains available from the upstream project and is identified by revision and SHA-256 in the records.

This boundary exposes what the benchmark did, how it transformed the dataset, how the agent was driven, and every prepared input supplied to the product, without publishing the proprietary storage, indexing, ranking, archive, licensing, or runtime implementations.
