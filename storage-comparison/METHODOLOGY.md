# Methodology


## Purpose

This document defines the reproducible storage-comparison harness for measuring one Continuity Vault Archive against equivalent SQLite and PostgreSQL schemas.

## Overview

The harness copies one CVA into relational schemas using the same logical archive, working-memory, graph, episode, provenance, summary, and embedding values. It measures storage amplification without treating relational storage as a second product authority.

The comparison is based on logical records, not CVA implementation details. The extractor reads the authoritative APIs and writes equivalent values into each database.

The harness uses a streaming export path. It reads global turn and summary pages from the native archive, resolves each body once, derives fragments from the same turn stream, and inserts rows directly into open SQLite and PostgreSQL transactions. When both databases are requested, one CVA scan feeds both writers. The harness does not construct a complete in-memory logical snapshot or reread every conversation to reconstruct fragments.

Source assets referenced by multiple branch manifests are canonicalized into one relational row. Their conversation and message reference lists are merged deterministically before insertion.

## Benchmark profiles

Run each dataset as four distinct profiles:

| Profile | Current records | Retained revisions | Vectors |
|---|---:|---:|---:|
| Current, no vectors | yes | no | no |
| Current, vectors | yes | no | yes |
| History, no vectors | yes | yes | no |
| History, vectors | yes | yes | yes |

Current and retained revisions remain separate SQL tables. This prevents revision history from obscuring the cost of the current queryable state.

Vectors are copied in their exact CVA encoding into SQLite `BLOB` and PostgreSQL `bytea` columns. The report includes both the encoded payload size and the equivalent float32 payload size. This first profile measures SQL row, page, and index overhead around the same bytes. It does not yet include pgvector, SQLite vector extensions, or approximate-nearest-neighbor indexes; those should be measured as separate retrieval-index amplification profiles.

The CVA side must match the selected profile. A no-vector SQL database must be compared to a compacted no-vector CVA, not to a vector-bearing source file. Current-only SQL results should be described as conservative when the source CVA still retains revision history that cannot yet be pruned by the maintenance backend.

## Logical coverage

The schemas include:

- conversations, turns, fragments, fragment jobs, and summaries
- embedding profiles, generations, and optional vector payloads
- current working memories and optional working-memory revisions
- current graph edges and optional graph-edge revisions
- source imports, source conversations, source nodes, and assets
- episodes, episode-processing passes, and Insomnia worker state

The schemas are intentionally competent rather than deliberately wasteful. SQLite uses composite primary keys and `WITHOUT ROWID` where they fit the access pattern. PostgreSQL uses native booleans, timestamps, `jsonb` for structured maps and lists, and targeted B-tree indexes.

## Build

Build the native Continuity runtime first, then the benchmark command:

```powershell
cargo build --manifest-path engine/Cargo.toml -p continuity-ffi
go build -o .go-test-tmp/continuity-storage-benchmark.exe ./cmd/continuity-storage-benchmark
go build -o .go-test-tmp/continuity-storage-fixture.exe ./cmd/continuity-storage-fixture
```

Run against a stopped, fully published CVA or a copy taken from a coordinated snapshot. Do not benchmark a file that another process is mutating.

## Deterministic vector fixtures

When a current-format corpus has no embeddings, create reproducible vector-bearing copies without calling an external model:

```powershell
.\.go-test-tmp\continuity-storage-fixture.exe `
  --source C:\benchmarks\archive-no-vectors.cva `
  --out C:\benchmarks\archive-float16-512.cva `
  --dimensions 512 `
  --encoding float16
```

Supported encodings are `float32`, `float16`, and `int8`. The command copies the source CVA, generates one deterministic normalized vector per fragment, drives the normal claim/save/complete embedding lifecycle, compacts the result, verifies it, and reports the exact encoded payload. Deterministic fixtures are suitable for storage amplification measurements because they preserve dimensions, encoding, lifecycle records, and realistically non-repetitive payload bytes without introducing provider cost or model drift. They are not semantic-retrieval benchmarks.

## SQLite examples

Current records without vectors:

```powershell
.\.go-test-tmp\continuity-storage-benchmark.exe `
  --cva C:\data\continuity.cva `
  --sqlite C:\benchmarks\continuity-current.db
```

Current records with the exact encoded vector payloads:

```powershell
.\.go-test-tmp\continuity-storage-benchmark.exe `
  --cva C:\data\continuity.cva `
  --sqlite C:\benchmarks\continuity-current-vectors.db `
  --include-vectors
```

Include retained working-memory and graph revisions:

```powershell
.\.go-test-tmp\continuity-storage-benchmark.exe `
  --cva C:\data\continuity.cva `
  --sqlite C:\benchmarks\continuity-history-vectors.db `
  --include-history `
  --include-vectors
```

The SQLite destination is recreated on every run.

## PostgreSQL example

```powershell
.\.go-test-tmp\continuity-storage-benchmark.exe `
  --cva C:\data\continuity.cva `
  --postgres "postgres://benchmark:benchmark@127.0.0.1:5432/continuity_benchmark" `
  --include-history `
  --include-vectors
```

The PostgreSQL loader drops and recreates only the `continuity_benchmark` schema. Run it with a role that is allowed to manage that schema. For the cleanest `database_bytes` measurement, use a dedicated empty database; `allocated_bytes` is limited to relations in the benchmark schema.

## Output

The command writes one JSON report to stdout. It includes:

- source CVA file size
- selected vector and history profiles
- row counts for each major logical domain
- exact encoded vector payload bytes
- float32-equivalent vector payload bytes
- SQLite file, allocated-page, and free-page bytes
- PostgreSQL benchmark-schema table, index, and allocated bytes
- total PostgreSQL database bytes

The primary persistent-size comparison should use the source CVA file size, SQLite file size, and PostgreSQL benchmark-schema allocated bytes. PostgreSQL total database size is supplementary because it also includes catalogs and unrelated schemas.

## Measurement boundaries

Use a compacted CVA when the claim concerns live persistent storage. Use an uncompacted CVA only when explicitly measuring retained physical history or pre-maintenance operational footprint.

SQLite journal files and PostgreSQL WAL are transient operational storage and are not included in the current persistent-schema result. Measure them in a separate write-workload profile rather than adding them to the clean persistent baseline.

The schema sources are:

- `internal/storagebenchmark/schema/sqlite.sql`
- `internal/storagebenchmark/schema/postgres.sql`

## Related docs

- [Evaluation](evaluation.md)
- [Storage engine](storage-engine.md)
- [Unified memory container](unified-memory-container-target.md)
- [Development workflow](development.md)

## Notes

This harness produces self-run comparative evidence. It does not make SQLite or PostgreSQL a supported Continuity memory backend, and vector fixtures measure storage representation rather than semantic retrieval quality.
