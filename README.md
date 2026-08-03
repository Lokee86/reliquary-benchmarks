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

## Repository contents

- `longmemeval-v1/METHODOLOGY.md` — benchmark design, execution, and limitations.
- `longmemeval-v1/RESULTS.md` — concise final scorecard.
- `longmemeval-v1/artifacts/runs/` — raw pilots, shards, retries, selected effective traces, grading records, and final reports.
- `longmemeval-v1/artifacts/analysis/` — historical analysis and grading scripts used during the run.
- `longmemeval-v1/metadata/` — dataset/preparation/ingestion audit metadata without source histories or `.cva` files.
- `longmemeval-v1/tools/` — standalone verification and summary commands.

The exported agent-run record contains **3,907 files** totaling **324.53 MiB**.

## Verification

```text
python longmemeval-v1/tools/verify.py
python longmemeval-v1/tools/summarize.py
```

## Proprietary boundary

This repository contains no Continuity implementation source, private package imports, credentials, `.cva` stores, or internal repository history. See `PROPRIETARY_BOUNDARY.md`.
