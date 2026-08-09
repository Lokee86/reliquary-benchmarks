# LongMemEval V1 results

## Primary published result

The current published Continuity LongMemEval-S result is the promoted effective 500-case **GPT-5.6 Sol + DeepSeek V4 Flash retrieval-controller** run preserved at:

`artifacts/runs/lme-sol-ds4-full500-20260808-consensus/`

| Judge / aggregation | Correct | Accuracy |
|---|---:|---:|
| Aster / manual review | 460 / 500 | **92.0%** |
| Grok 4.5 | 460 / 500 | **92.0%** |
| Qwen3.8-Max | 458 / 500 | **91.6%** |
| **2-of-3 majority** | **460 / 500** | **92.0%** |

Judge agreement was **490/500 unanimous**. The ten disagreement ordinals were 17, 93, 128, 129, 136, 161, 186, 222, 255, and 424.

### Runtime condition

- Reader: `gpt-5.6-sol` through the Codex endpoint, reasoning effort `high`.
- Retrieval controller: `deepseek/deepseek-v4-flash-0731` through OpenRouter.
- Embedding model: `qwen/qwen3-embedding-8b`.
- Reader-facing memory tool: `memory_recall`.
- Retrieval-controller safeguard: 50 nested tool calls and 2,048 output tokens.
- Main shards: 12 workers, 15-minute case timeout, 10-minute reader timeout, 8 retries, 1-second retry delay.

The effective 500-case result is composite rather than one uninterrupted invocation. The promoted artifact preserves the selected source run for every ordinal, the constituent `run.json` manifests, all final per-case traces, frozen answers, external judgments, consensus labels, and hashes.

Two provenance limitations remain explicit in the promoted artifact: the source manifests record Continuity revision `aa2d35b18692d739a643fbd8d7ff7601b5621afb+dirty` without a separately archived dirty diff, and the original Aster/manual per-case judgment file was not saved. The reconstructed manual label set reproduces the recorded manual total and consensus exactly. See the run README for the complete provenance note.

## Earlier direct-reader baseline and retrieval diagnostics

Before the delegated retrieval-controller condition above, Continuity was evaluated with `deepseek/deepseek-v4-flash-0731` as the reader through the Nous endpoint and the production read-only tools `memory_overview`, `memory_search`, and `memory_read` exposed directly to the reader.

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

These retrieval metrics belong to the earlier direct-reader condition and must not be presented as measurements of the later 92.0% DS4+Sol condition.

### Retrieval configuration

- Embedding model: `qwen/qwen3-embedding-8b`, 4,096 dimensions.
- Model reranker: **disabled**.
- Model classifier: **disabled**.
- The reported retrieval results therefore do not include model-based reranking or query classification.

### Retrieval ranking

All ranking metrics use the complete 500-case effective direct-reader set, including the ten mechanical reader failures. For each required source session, its rank is the best position it achieved across all recorded `memory_search` and `memory_overview` calls for that case.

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

### Grading reliability for the direct-reader baseline

- Independently double-graded: **59/490 — 12.04%** of completed answers.
- Independent-pass agreement: **55/59 — 93.22%**.
- Four disagreements were explicitly adjudicated before final aggregation.
- The audited subset was challenge-selected rather than random, so 93.22% is reported only as agreement on that audited subset.

### Attribution of remaining direct-reader failures

- Reader reasoning failures: 28
- Reader evidence-selection failures: 14
- Mechanical reader failures: 10
- Completed semantic misses caused by retrieval coverage failure: 0

The complete calculations and per-case records for both conditions are under `artifacts/runs/`.
