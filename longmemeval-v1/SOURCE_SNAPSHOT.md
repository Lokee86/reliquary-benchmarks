# Benchmark source snapshot

`source-snapshot/` contains the exact benchmark-specific Go files from the Continuity benchmark worktree at export time:

- `cmd/continuity-longmemeval/` — preparation, audit, ingestion, selection, execution, and result-output command code;
- `internal/longmemeval/` — LongMemEval decoding, validation, leakage-safe preparation, and tests;
- `internal/benchmarkagent/` — OpenAI-compatible reader loop, tool-call handling, output records, and tests.

The snapshot contains **30 files**. It intentionally preserves imports such as `github.com/Lokee86/continuity-memory/internal/...` because removing or replacing those imports would conceal the actual integration boundary. The referenced product packages are not included, so this snapshot is an audit artifact rather than a standalone build.

The source shows the exact benchmark behavior while keeping proprietary Continuity storage, ranking, retrieval, archive, runtime, configuration, and licensing implementations out of this repository.
