# Continuity storage comparison

This package preserves the reproducible CVA, SQLite, and PostgreSQL storage comparison run `chatgpt-current-vectors-20260805`.

## Headline result

| Store | Persistent bytes | MiB | Relative to CVA |
|---|---:|---:|---:|
| CVA | 112,359,916 | 107.15 | 1.00x |
| SQLite | 818,679,808 | 780.75 | 7.29x |
| PostgreSQL database | 426,546,879 | 406.79 | 3.80x |
| PostgreSQL benchmark schema | 417,497,088 | 398.16 | 3.72x |

SQLite occupied 1.92 times the total PostgreSQL database size and 1.96 times the PostgreSQL benchmark-schema allocation.

## Contents

- `METHODOLOGY.md` — comparison contract and measurement boundaries.
- `RESULTS.md` — complete measured result and interpretation.
- `REPRODUCIBILITY.md` — exact profile, commands, environment, and rerun procedure.
- `artifacts/report.json` — raw report emitted by the harness.
- `artifacts/run.json` — run identity, source revision, environment, and exclusions.
- `artifacts/artifact-hashes.json` — hashes for generated local inputs/outputs that are not committed.
- `source-snapshot/` — exact benchmark-specific Go source and SQL schemas at Continuity commit `1f9f88ae415949e1d583c6f4eeef2668a222a7f5`.
- `tools/verify.py` and `tools/summarize.py` — standalone package checks.

## Deliberate exclusions

The source CVA is not committed. The generated 780.75 MiB SQLite database and PostgreSQL data directory are also omitted because they are reproducible benchmark outputs that can be recreated from the excluded source archive. Their sizes and identifying hashes where useful are recorded in `artifacts/`.

The source snapshot is an audit artifact. It retains its original imports and is not intended to build independently of the Continuity repository.
