# Artifact inventory

## Committed

- Raw benchmark report: `artifacts/report.json`.
- Run and environment record: `artifacts/run.json`.
- Local generated-artifact hashes: `artifacts/artifact-hashes.json`.
- Benchmark-specific source snapshot: **33 files**.
- SQLite and PostgreSQL schemas under `source-snapshot/internal/storagebenchmark/schema/`.
- Verification and summary tools.

## Not committed

- Source CVA: `chatgpt-conversations-fastpath-20260805.cva` (112,359,916 bytes), identified by SHA-256.
- Generated SQLite database: `continuity-memory-chatgpt.db` (818,679,808 bytes), identified by SHA-256.
- PostgreSQL data directory: generated benchmark-only cluster, stopped cleanly after measurement.
- Credentials, `.env` files, API keys, and local database passwords.
