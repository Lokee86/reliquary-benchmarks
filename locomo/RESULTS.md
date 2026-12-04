# LoCoMo results

## 2026-08-25 Reliquary agentic baseline

### Status

Complete internal diagnostic run. The result is authoritative for this run, but it is **not publication-clean/homogeneous**: several mechanical recovery paths in the benchmark harness were corrected during execution, and only still-incomplete questions were rerun after each fix. Retrieval configuration and stored archives were not retuned.

### Condition

- dataset: upstream LoCoMo `locomo10.json`, 10 conversations, 1,986 QA rows;
- standard public evaluation subset: 1,540 non-adversarial questions;
- archive: one Reliquary CVA per conversation;
- vectors: 1,024-dimensional F32;
- fragments: 8 turns, 2-turn overlap;
- retrieval: 30 candidates, 10 results, lexical 0.45 / semantic 0.55;
- no Insomnia, Dream, Ego, extracted Memories, benchmark-specific reranker, or benchmark-specific retrieval tuning;
- final reader: `stealth/ox-alpha`;
- retrieval controller: `deepseek/deepseek-v4-flash-0731`;
- outer reader has only `memory_recall`;
- nested controller uses real Reliquary `memory_search` and authoritative `memory_read`;
- deterministic QA grader: `tools/evaluate.py` using LoCoMo-style normalized/stemmed token F1 for categories 1–4 and binary refusal scoring for category 5.

### Completion and integrity

- total questions: **1,986**;
- successful durable rows: **1,964 / 1,986 = 98.89%**;
- unresolved mechanical failures: **22**;
- duplicate success rows in final set: **0**;
- invalid JSONL rows in final set: **0**.

During interrupted/resumed execution, nine IDs acquired duplicate success rows with different stochastic answers. Both rows for every affected ID were removed, backups and a repair log were preserved, and those IDs were rerun rather than selecting a preferred answer. A separate PowerShell repair briefly introduced UTF-8 BOMs into repaired shard files; BOMs were stripped at byte level and all shard JSONL was revalidated before continuing.

### Deterministic QA score

Across the **1,964 successfully answered rows**:

- QA score: **63.2365%**;
- exact-turn gold evidence recall: **93.4846%**;
- complete gold evidence returned: **89.9695%**;
- exact-turn gold evidence read: **85.1180%**.

Counting all **22 mechanical failures as zero**, the all-1,986 end-to-end score is:

- **62.5360%**.

Category results on completed rows:

| LoCoMo category | Completed | QA | Exact-turn evidence recall |
| --- | ---: | ---: | ---: |
| Multi-hop | 282 | **43.6739%** | **82.1439%** |
| Temporal | 318 | **59.5485%** | **94.0776%** |
| Open-domain | 92 | **34.7037%** | **79.4104%** |
| Single-hop | 837 | **66.4889%** | **97.6902%** |
| Adversarial | 435 | **78.3908%** | **95.2874%** |

### Semantic J-score

A separate binary semantic review was performed across every successful answer. This score is intentionally separate from deterministic token-F1.

- judge: **Aster / GPT-5.6 Sol direct semantic review**;
- categories 1–4: correct when the prediction is semantically equivalent to the reference answer, allowing paraphrases, aliases, harmless extra wording, and equivalent/approximately expressed dates, while requiring materially complete multi-part answers;
- category 5: correct only for a clear `not mentioned` / unavailable abstention; the supplied reference answer is treated as the adversarial distractor rather than as a truth target;
- no retrieval traces or external knowledge were used in judging;
- deterministic-score `1.0` rows were accepted automatically as semantic wins (**825 rows**); the remaining **1,139 rows** were reviewed individually;
- all **1,964** successful IDs have exactly one semantic verdict.

Semantic results:

- correct among completed rows: **1,495 / 1,964**;
- answered-question J-score: **76.1202%**;
- end-to-end J-score with all 22 mechanical failures counted as zero: **75.2769%**.

| LoCoMo category | Correct / completed | Answered J-score | End-to-end J-score |
| --- | ---: | ---: | ---: |
| Multi-hop | 134 / 282 | **47.5177%** | **47.5177%** |
| Temporal | 248 / 318 | **77.9874%** | **77.2586%** |
| Open-domain | 41 / 92 | **44.5652%** | **42.7083%** |
| Single-hop | 731 / 837 | **87.3357%** | **86.9203%** |
| Adversarial | 341 / 435 | **78.3908%** | **76.4574%** |

The standard non-adversarial 1,540-question subset produced:

- semantic correct among completed rows: **1,154 / 1,529**;
- answered-question J-score: **75.4742%**;
- end-to-end J-score with 11 mechanical failures counted as zero: **74.9351%**.

Compared with deterministic scoring, semantic review raises the all-category answered score from **63.24% to 76.12% (+12.88 pp)** and the standard-subset answered score from **58.93% to 75.47% (+16.55 pp)**. The largest remaining weakness is still genuinely incomplete multi-hop/open-domain answers rather than token-normalization artifacts.

The complete verdict set and machine-checked summary are local generated artifacts under `work/agentic-ox-ds4-1024f32-v3/semantic-judge/`. This is a **single-judge internal J-score**, not a replicated external leaderboard score.

### Standard 1,540-question comparison subset

Published LoCoMo memory-system comparisons normally exclude the 446 adversarial rows and evaluate 1,540 questions. In this run:

- completed non-adversarial rows: **1,529 / 1,540**;
- mechanical failures on the standard subset: **11**;
- deterministic token-F1 on completed non-adversarial rows: **58.9251%**;
- deterministic token-F1 with the 11 failures counted as zero: **58.5042%**;
- exact-turn evidence recall on completed non-adversarial rows: **92.9717%**;
- complete evidence rate on completed non-adversarial rows: **88.4892%**.

Use **58.50%** as the conservative deterministic-F1 headline when comparing this run to other 1,540-question LoCoMo F1 results. Do **not** compare it directly to the much more common LLM-as-a-judge accuracy numbers without explicitly naming the scoring difference.

### Current public leaderboard positioning

As checked on 2026-08-25, the SOTA2 `Conversational Memory on LoCoMo` table reproduces the Prism paper comparison:

| Rank | System | F1 | J-score |
| ---: | --- | ---: | ---: |
| 1 | Prism | 71.6 | 88.1 |
| 2 | Full Context | 58.2 | 71.4 |
| 3 | Mem0g | 55.1 | 68.4 |
| 4 | Mem0 | 53.9 | 67.2 |
| 5 | CC Memory | 52.4 | 65.1 |
| 6 | DeerFlow | 49.8 | 62.5 |
| 7 | RAG-512 | 47.1 | 59.8 |

Reliquary's **58.50 F1** is therefore numerically above Full Context's 58.2 and would place **#2 by deterministic F1** in that table, behind Prism, subject to external acceptance/reproduction of the run. This is useful visibility even though Reliquary is no longer being positioned primarily as a standalone commercial memory product.

The Prism table's J-scores are internally comparable because the Prism authors evaluated those baselines under one judge setup. Reliquary's **74.94% standard-subset semantic J-score** was produced by a different judge/rubric and must **not** be inserted into that J-score column as directly comparable. Regrading all frozen Reliquary answers with Prism's paid judge setup is deliberately deferred because the expected visibility gain does not justify current inference spend. The deterministic F1 result requires no such paid regrading.

### Retrieval improvement versus the frozen one-shot baseline

The earlier 1,024/F32 one-shot condition used one raw question, one search, top-10 fragments, and stopped. It produced:

- exact-turn evidence recall: **72.4518%**;
- complete evidence rate: **67.4723%**.

The agentic controller produced:

- exact-turn evidence recall: **93.4846%** (**+21.03 pp**);
- complete evidence rate: **89.9695%** (**+22.50 pp**).

Additional agentic diagnostics:

- exact-turn evidence read recall: **85.1180%**;
- mean outer `memory_recall` calls per successful question: **1.0036**;
- mean distinct returned node IDs per successful question: **178.93**;
- mean distinct read node IDs per successful question: **21.84**.

The primary result is therefore not a retrieval failure. Iterative retrieval substantially improved evidence discovery. The largest remaining gap is between **evidence returned (93.48%)**, **evidence actually read (85.12%)**, and **final deterministic QA (63.24% on completed rows)**. Multi-hop and open-domain questions expose that synthesis/selection gap most strongly.

### Mechanical failures and harness corrections

The original high-concurrency run exposed several avoidable benchmark-harness costs:

1. Reliquary embedding compatibility probes were being repeated on every dynamic `memory_search`. The agent runner now caches compatibility embeddings per shard process while retaining Reliquary's compatibility check.
2. Fabricated, truncated, or prefix-dropped fragment handles previously killed the entire question. `memory_read` now returns recoverable tool errors and accepts an otherwise valid raw fragment hash without the `fragment-` prefix.
3. Malformed tool-call JSON now returns a recoverable tool error rather than aborting the question.
4. Empty successful model turns are retried locally instead of automatically replaying the whole question/shard.
5. Reader token budgets are separated: a larger tool-calling budget before first recall and a short final-answer budget after evidence is available.
6. The orchestrator now launches only incomplete shards/questions.
7. Final recovery ran at 12 workers with **zero automatic whole-question retry waves** to bound inference spend.

After the compatibility/handle fixes, the bounded recovery pass did not show another new compatibility-error storm or fatal bad-handle failure. The dominant residual observed failure mode was Ox returning an empty assistant response; three DS4 cases exceeded the 50-round retrieval ceiling and one DS4 case returned repeated empty turns. The final pathological shard was terminated after roughly 14 minutes without a new durable row; its final three unresolved cases retain older sidecar errors and were not charged through another complete retry.

### Interpretation

This condition strongly supports the architecture split already seen in LongMemEval: a retrieval controller materially improves evidence discovery over a one-shot raw query. On LoCoMo, however, improved evidence discovery does **not** translate proportionally into deterministic answer F1. The current bottleneck is downstream evidence selection/reading and answer synthesis, not basic archive retrieval.

Because recovery mechanics changed during execution, this run should be used as a diagnostic baseline and engineering target. A future publication-grade run should freeze the corrected harness before question 1 and execute the full condition without mid-run behavior changes.
