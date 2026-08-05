# Source snapshot

`source-snapshot/` contains the exact benchmark-specific source copied from Continuity commit `1f9f88ae415949e1d583c6f4eeef2668a222a7f5`.

Included:

- `cmd/continuity-storage-benchmark/` — dual-sink benchmark command and tests.
- `cmd/continuity-storage-fixture/` — deterministic vector-fixture command and tests.
- `internal/benchmarkdata/` — logical snapshot and streaming sink contracts.
- `internal/storagebenchmark/` — SQLite/PostgreSQL writers, metrics, schemas, and tests.
- `internal/store/cva/benchmark_*.go` plus `benchmark_source.go` — CVA extraction and DAG source-manifest expansion.

The snapshot contains **33 files**. Original private imports are retained to preserve the integration boundary. Product implementation dependencies outside these benchmark-specific files are not copied, so the snapshot is an audit record rather than a standalone build.

`source-snapshot/go.mod` is a containment boundary so parent-repository `go test ./...` commands do not treat the incomplete audit snapshot as a second product source tree.
