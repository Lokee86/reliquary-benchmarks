# LongMemEval V1 results

## Primary scorecard

| Metric | Result |
|---|---:|
| Cases | 500 |
| Correct source retrieved | **499/500 — 99.8%** |
| All required sources retrieved | **491/500 — 98.2%** |
| Any required source read | **492/500 — 98.4%** |
| All required sources read | **456/500 — 91.2%** |
| Tool execution success | **3,397/3,405 — 99.77%** |
| Completed answers | 490 |
| Semantic correct | 448 |
| Semantic incorrect | 42 |
| Mechanical reader failures | 10 |
| End-to-end accuracy | **89.6%** |
| Answered semantic accuracy | **91.43%** |

## Retrieval ranking

All ranking metrics use the complete 500-case effective final set, including the ten mechanical reader failures. For each required source session, its rank is the best position it achieved across all recorded `memory_search` and `memory_overview` calls for that case.

| K | Ordinary Recall@K | Source-session Recall@K | Any-evidence Hit@K | Complete-evidence Recall@K |
|---:|---:|---:|---:|---:|
| 1 | **75.98%** | 71.20% (675/948) | 94.80% (474/500) | **56.60%** (283/500) |
| 5 | **97.70%** | 97.57% (925/948) | 98.80% (494/500) | **96.20%** (481/500) |
| 10 | **99.03%** | 98.73% (936/948) | 99.80% (499/500) | **98.20%** (491/500) |
| 25 | **99.03%** | 98.73% (936/948) | 99.80% (499/500) | **98.20%** (491/500) |

- Mean reciprocal rank: **0.967043**.
- Complete evidence was rank 1 in **283/500 — 56.6%** of cases.
- Complete evidence was within rank 5 in **481/500 — 96.2%** of cases.
- Complete evidence was within rank 10 in **491/500 — 98.2%** of cases.
- Nine cases were missing at least one required source from all ranked results.
- Recorded result lists contained at most ten entries, so Recall@25 equals Recall@10.

`Ordinary Recall@K` is the macro-average across cases of the fraction of required source sessions found within K. These are agentic best-observed metrics across model-selected query reformulations, not single-query offline retriever measurements. Complete definitions, per-case ranks, and the exact rank distribution are recorded in `artifacts/runs/longmemeval-agent-nous-deepseek-v4-flash-0731-full/final-cap50/retrieval-ranking-metrics.json` and `RETRIEVAL_RANKING.md`.

## Grading reliability

- Independently double-graded: **59/490 — 12.04%** of completed answers.
- Independent-pass agreement: **55/59 — 93.22%**.
- Four disagreements were explicitly adjudicated before final aggregation.
- The audited subset was challenge-selected rather than random, so 93.22% is reported only as agreement on that audited subset.

## Attribution of remaining failures

- Reader reasoning failures: 28
- Reader evidence-selection failures: 14
- Mechanical reader failures: 10
- Completed semantic misses caused by retrieval coverage failure: 0

The complete calculations and per-case records are under `artifacts/runs/`.
