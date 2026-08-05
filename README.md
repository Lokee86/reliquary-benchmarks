# Continuity Benchmarks

Independent benchmark records for Continuity, separated from the proprietary Continuity implementation.

## LongMemEval V1 headline

**Continuity retrieved at least one correct source memory in 499 of 500 cases: 99.8%.**

- All required source memories retrieved: **491/500 — 98.2%**
- Tool execution success on selected attempts: **3,397/3,405 — 99.77%**
- Semantic answers correct: **448/500 — 89.6% end-to-end**
- Answered semantic accuracy: **448/490 — 91.43%**
- Independently double-graded: **59/490 completed answers — 12.04%**
- Agreement on the audited subset: **55/59 — 93.22%**

The reader model, not Continuity, was responsible for the remaining reasoning, evidence-selection, empty-response, and runaway-loop failures. The benchmark records preserve that distinction.


## Storage comparison headline

A 107.15 MiB CVA containing 63,935 turns and 12,073 float16 embeddings occupied **780.75 MiB in SQLite** and **406.79 MiB in PostgreSQL**. SQLite was 7.29x the CVA size; PostgreSQL was 3.80x.

- `storage-comparison/METHODOLOGY.md` — comparison contract and boundaries.
- `storage-comparison/RESULTS.md` — final size and amplification table.
- `storage-comparison/source-snapshot/` — exact benchmark harness, SQL schemas, CVA extraction code, and tests.
- `storage-comparison/artifacts/` — raw report, run metadata, and hashes for excluded generated artifacts.
- `storage-comparison/tools/` — standalone verification and summary commands.

## Repository contents

- `longmemeval-v1/METHODOLOGY.md` — benchmark design, execution, and limitations.
- `longmemeval-v1/RESULTS.md` — concise final scorecard.
- `longmemeval-v1/source-snapshot/` — exact benchmark adapter, runner, agent harness, and tests used in the Continuity worktree.
- `longmemeval-v1/corpora/prepared/` — the full prepared benchmark corpus plus every prepared retry/subset corpus used by the runs.
- `longmemeval-v1/artifacts/runs/` — raw pilots, shards, retries, selected effective traces, grading records, and final reports.
- `longmemeval-v1/artifacts/analysis/` — historical analysis and grading scripts used during the run.
- `longmemeval-v1/metadata/` — dataset, preparation, and ingestion audit metadata.
- `longmemeval-v1/tools/` — standalone verification and summary commands.

Prepared corpora contain **4,552 files** totaling **663.01 MiB**. The benchmark source snapshot contains **30 files**. The full repository contains **9,087 files** totaling **1,000.97 MiB** before Git object compression.

## Verification

```text
python longmemeval-v1/tools/verify.py
python longmemeval-v1/tools/summarize.py
```

`MANIFEST.sha256` hashes every committed artifact outside `.git` and the manifest itself.

## Proprietary boundary

The benchmark-specific source is published for transparency, including references to the private product interfaces it called. The referenced Continuity implementation packages are not copied. No `.cva` archives or general Continuity product source are present. See `PROPRIETARY_BOUNDARY.md`.
