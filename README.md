# Reliquary Benchmarks

Independent benchmark records and reproducibility artifacts for Reliquary, including archived Continuity benchmark conditions. Proprietary implementation packages are not included.

## LongMemEval V1 headline

**Continuity scored 460/500 — 92.0% end-to-end by 2-of-3 majority judgment** in the published GPT-5.6 Sol + DeepSeek V4 Flash retrieval-controller condition.

- Aster / manual review: **460/500 — 92.0%**
- Grok 4.5: **460/500 — 92.0%**
- Qwen3.8-Max: **458/500 — 91.6%**
- Unanimous judge agreement: **490/500 — 98.0%**
- The complete promoted run, source-run provenance, frozen answers, traces, judgments, and hashes are under `longmemeval-v1/artifacts/runs/lme-sol-ds4-full500-20260808-consensus/`.

The earlier direct-reader condition remains preserved separately. It retrieved at least one correct source memory in **499/500 — 99.8%** of cases and scored **448/500 — 89.6%** end-to-end. Its retrieval diagnostics must not be attributed to the later 92.0% condition.

## LoCoMo baseline

The first full Reliquary v2 agentic LoCoMo condition completed on 2026-08-25. Ox Alpha was the final reader; `memory_recall` delegated to DeepSeek V4 Flash, which iteratively used ordinary Reliquary Archive search/read. Insomnia, Dream, Ego, extracted Memories, benchmark-specific reranking, and retrieval tuning were excluded.

- **1,964 / 1,986** questions completed mechanically (**98.89%**).
- Deterministic QA on completed rows: **63.24%**; end-to-end with 22 mechanical failures as zero: **62.54%**.
- Semantic J-score on completed rows: **76.12%**; end-to-end with mechanical failures as zero: **75.28%**.
- Standard 1,540-question non-adversarial subset: **58.50% deterministic token-F1 end-to-end** and **74.94% semantic J-score end-to-end**.
- Exact-turn evidence recall: **93.48%**, versus **72.45%** for the frozen one-shot 1,024/F32 baseline.
- Complete evidence rate: **89.97%**, versus **67.47%** one-shot.

`locomo/RESULTS.md` records the full scorecard, integrity repairs, harness changes, mechanical failures, and interpretation. This run is an internal diagnostic baseline rather than a publication-clean homogeneous run because several mechanical recovery paths were fixed during execution and only unresolved cases were subsequently rerun.

## BEAM 100k

Both full runs covered the same 400 questions across 20 RELs using Sol 6.1 for context and Luna 5.6 for answers and rubric scoring.

| Run | Official BEAM rubric | Independent review | Artifacts |
| --- | ---: | ---: | --- |
| [2026-12-05](beam/RESULTS-100K-2026-12-05.md) | **66.7416%** | **66.7344%** | [Answers, grades and traces](beam/artifacts/100k-2026-12-05/) |
| [2026-12-04](beam/RESULTS-100K-2026-12-04.md) | **64.8031%** | **65.3613%** | [Independent grades](beam/artifacts/100k-2026-12-04/independent-review.json) |

The December 5 rerun improved abstention and knowledge update on the official rubric. It took longer per answer and recovered fewer expected events than the earlier ordering-only pilot. The run report compares all ten categories and keeps preflight token usage separate. [Reliquary acceptance records](https://github.com/Lokee86/Reliquary/tree/main/docs/acceptance)

## Space Rocks context retrieval

The 2026-11-28 paired Archive-only and full-tool trial covered three questions. The [published artifact bundle](space-rocks-context-graph-2026-11-28/) contains the questions, matched request records, traces, runner sources, and result files. The generated SQLite fixture and build outputs are excluded. See the [Reliquary acceptance record](https://github.com/Lokee86/Reliquary/blob/main/docs/acceptance/context-retrieval-benchmark-2026-11-28.md) for the matched setup and interpretation.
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

Prepared corpora contain **4,552 files** totaling **663.01 MiB**. The benchmark source snapshot contains **31 files**. The full repository contains **10,627 files** totaling **1,067.35 MiB** before Git object compression.

## Verification

```text
python longmemeval-v1/tools/verify.py
python longmemeval-v1/tools/summarize.py
```

`MANIFEST.sha256` hashes every committed artifact outside `.git` and the manifest itself.

## Proprietary boundary

The benchmark-specific source is published for transparency, including references to the private product interfaces it called. The referenced Continuity implementation packages are not copied. No `.cva` archives or general Continuity product source are present. See `PROPRIETARY_BOUNDARY.md`.
