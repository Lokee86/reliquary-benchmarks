# Reproducibility

## Source revision

The authoritative harness snapshot was taken from Continuity commit:

`1f9f88ae415949e1d583c6f4eeef2668a222a7f5`

That commit includes the DAG source-manifest expansion required to represent source branches and nodes correctly in relational schemas.

## Benchmark command

From the Continuity repository, after building the native runtime:

```text
go run ./cmd/continuity-storage-benchmark \
  --cva <source.cva> \
  --sqlite <output.db> \
  --postgres "postgres://<role>:<password>@127.0.0.1:<port>/continuity_benchmark?sslmode=disable" \
  --include-vectors
```

The run used a dedicated PostgreSQL 18 cluster and database. The loader dropped and recreated only the `continuity_benchmark` schema. SQLite was recreated from an empty destination. Both sinks were populated from one CVA scan inside transactions.

## Verification

```text
python tools/verify.py
python tools/summarize.py
```

`verify.py` checks every committed package hash and the principal report invariants. `summarize.py` recomputes the headline ratios from `artifacts/report.json`.

## Boundaries

- The CVA was stopped and fully published during the run.
- The exact encoded vector payloads were copied; no synthetic vectors were used for this run.
- SQLite journal files and PostgreSQL WAL are not part of the persistent-size result.
- PostgreSQL total database size includes catalog overhead; benchmark-schema allocation is the cleaner relational comparison.
- No pgvector, SQLite vector extension, or ANN index was present.
