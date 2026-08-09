## LongMemEval V1 agent-tool benchmark

Status date: 2026-08-09

This document defines the LongMemEval evaluation boundary for standalone Continuity and preserves both the original direct-reader evaluation and the later published DS4+GPT-5.6 Sol result. It is not a claim that Continuity conforms to the paper's RAG experiments. The implementation-phase history below is retained because it documents how the original corpus and harness were established; later run-specific configuration is preserved in each promoted run artifact.

## Current status

Implemented and verified:

- benchmark design and data-boundary plan;
- LongMemEval V1 dataset adapter;
- pinned preparation and leakage audit of all 500 Short instances;
- resumable OpenRouter ingestion using Qwen3 Embedding 8B;
- single-case, sequential, and five-worker agent execution harness;
- exact read-only Continuity tool traces and evaluator-compatible answer export;
- reader reasoning-state preservation across OpenRouter tool turns;
- complete final-fragment materialization for bounded JSONL imports;
- a corrected ten-case Qwen3.5-9B pilot with frozen answers and judgments;
- a corrected, fully embedded, independently audited 500-CVA corpus with 42,274 fragments and embeddings;
- a promoted effective 500-case GPT-5.6 Sol + DeepSeek V4 Flash retrieval-controller run with three-judge consensus and a 92.0% majority score.

Superseded artifact:

- the original 500-CVA corpus omitted each conversation's incomplete final fragment because bulk JSONL import called ordinary materialization instead of completed-import materialization;
- those 500 CVAs and their 21,690 embeddings are retained only for diagnosis and must not be used for answer generation or scoring.

Current published full-run result:

```text
reader model:                   gpt-5.6-sol (high reasoning)
reader endpoint:                Codex endpoint
retrieval controller:           deepseek/deepseek-v4-flash-0731
retrieval endpoint:             OpenRouter
embedding model:                qwen/qwen3-embedding-8b
cases:                          500
Aster/manual correct:           460  (92.0%)
Grok 4.5 correct:               460  (92.0%)
Qwen3.8-Max correct:            458  (91.6%)
2-of-3 majority correct:        460  (92.0%)
unanimous judge agreement:      490  (98.0%)
```

The promoted record is `artifacts/runs/lme-sol-ds4-full500-20260808-consensus/`. It preserves the effective 500-case answer set, source-run mapping, constituent run manifests, per-case traces, frozen answers, external judgments, consensus labels, hashes, and provenance limitations. The effective set is composite rather than one uninterrupted invocation.

Two historical provenance limitations are retained explicitly: the source manifests record Continuity revision `aa2d35b18692d739a643fbd8d7ff7601b5621afb+dirty` without a separately archived dirty diff, and the original Aster/manual per-case judgment file was not saved. The reconstructed manual labels reproduce the recorded 460/500 manual total and 460/500 majority result exactly.

Earlier direct-reader full-run result:

```text
reader model:                   deepseek/deepseek-v4-flash-0731
reader endpoint:                https://inference-api.nousresearch.com/v1
embedding model:                qwen/qwen3-embedding-8b (4,096 dimensions)
model reranker:                 disabled
model classifier:               disabled
cases:                          500
completed answers:              490
semantic correct:               448
semantic incorrect:              42
mechanical reader failures:      10
end-to-end accuracy:           89.60%
answered semantic accuracy:    91.43%
any expected source returned:  99.80%
all expected sources returned: 98.20%
effective tool execution:      99.77%
```

These retrieval diagnostics belong to the earlier direct-reader condition and must not be attributed to the later 92.0% DS4+Sol condition. In the direct-reader baseline, Continuity returned at least one expected source memory in 499 of 500 cases. No completed semantic miss was classified as a retrieval-coverage failure; the remaining completed-answer errors were attributed to reader reasoning or evidence selection.

The corrected ten-case Qwen3.5-9B pilot scored 8/10 and remains a diagnostic pilot separate from both full-run conditions.

## Purpose

Measure whether an agent can recognize that a question depends on prior interactions, choose to call Continuity, search and read the relevant archived material, and produce the correct answer.

The system under test is this control flow:

```text
question
→ reader reasons about whether recall is needed
→ zero or more explicit Continuity tool calls
→ reader answers
```

The benchmark must not transform Continuity into this control flow:

```text
question
→ harness retrieves top-K context
→ harness injects context into reader
→ reader answers
```

The second flow measures a Continuity-backed RAG pipeline that is not the product being evaluated.

## Source benchmark

Use LongMemEval V1 from the official repository and the September 2025 cleaned dataset release:

- repository: https://github.com/xiaowu0162/LongMemEval
- cleaned dataset: https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned
- paper: https://arxiv.org/abs/2410.10813

LongMemEval contains 500 evaluation instances. Each instance has its own question, expected answer, question date, timestamped synthetic chat history, evidence-session identifiers, and turn-level evidence labels. The histories are not one shared user history and must not be merged.

The initial Continuity run targets `longmemeval_s_cleaned.json`. It contains the full 500-question set with the shorter history configuration. The runner should remain compatible with `longmemeval_m_cleaned.json`, but a medium-history run is not required for the first result.

## Resolved administration issue

The original plan considered two versions: the benchmark's question delivery and a corrected version that asks questions individually. That split is unnecessary. LongMemEval V1 already packages each question as an independent evaluation instance with a separate history.

The Continuity run therefore asks every question individually in a fresh reader session. There is no all-questions batch and no alternate question-delivery result.

## Per-instance execution

Corpus construction happens before answer generation. For each of the 500 instances, the preparation and ingestion phases:

1. Import only that instance's `haystack_sessions`, preserving role, opaque session occurrence, session timestamp, and turn order.
2. Exclude `question`, `answer`, `answer_session_ids`, `has_answer`, and all other gold labels from ingestion and reader-visible metadata.
3. Build the normal Continuity fragments and embeddings without access to the future question.
4. Publish one verified single-file `.cva`, bound by ordinal and private `question_id` in its status record.

During the benchmark run, each selected instance:

1. Opens its already prepared CVA and verifies the status binding and object counts.
2. Starts a fresh reader conversation with no history or retrieved material injected.
3. Receives only the question date and question.
4. Exposes the pinned read-only Continuity tool surface.
5. Allows the reader to make zero or more tool calls and then answer.
6. Records the final answer, token usage, timing, and complete tool trace.
7. Closes the CVA before the worker accepts another case.

The 500 CVAs are retained as the immutable benchmark input corpus so answer generation can be resumed or repeated without re-importing or re-embedding the histories.

## Reader condition

The current published 92.0% condition used `gpt-5.6-sol` at high reasoning effort through the Codex endpoint as the answer reader. The reader saw one `memory_recall` tool; `deepseek/deepseek-v4-flash-0731` through OpenRouter acted as the delegated retrieval controller behind that tool. The exact reader prompt, tool schema, retrieval-controller safeguards, worker/time-out configuration, and constituent source-run manifests are preserved under `artifacts/runs/lme-sol-ds4-full500-20260808-consensus/`.

The earlier direct-reader baseline pinned `deepseek/deepseek-v4-flash-0731` through the Nous OpenAI-compatible endpoint. That harness accepted an explicit model identifier and endpoint, and the recorded run kept the reader model, provider, client behavior, system prompt, and tool schemas fixed across cases.

The final report must record the exact model identifier, reasoning setting or documented provider default, reader endpoint, retry and timeout policy, system prompt, tool schemas, Continuity commit, and Continuity configuration actually used.

For the earlier direct-reader retrieval diagnostics, the Continuity runtime explicitly disabled its optional model reranker and classifier for both corpus ingestion and agent execution. Retrieval used the stored Qwen3 Embedding 8B vectors together with Continuity's lexical/vector ranking path; no model reranking or query classification contributed to those reported retrieval metrics.

The reader receives a minimal instruction equivalent to:

```text
Answer the user's question. The question may depend on previous conversations stored in Continuity. Use the available Continuity tools when recall is needed. Do not invent unavailable details.
```

The harness must not:

- search Continuity before the reader acts;
- force a memory call;
- rewrite the question into a retrieval query;
- inject hidden search results;
- expose the question type or evidence labels;
- add benchmark-only retrieval tools or shortcuts.

Expose the same explicit read-only tools intended for normal agent use, initially `memory_overview`, `memory_search`, and `memory_read`. Pin their exact schemas before the run. Compatibility prompt-block injection endpoints are excluded.

Use normal host safeguards against runaway tool loops rather than an artificial top-K retrieval budget. Any tool-call or token ceiling must be chosen before execution, held constant for all instances, and reported with the result.

## Baselines and claims

Do not implement or run a foreign RAG system merely to create a local baseline. Do not build a harness-controlled Continuity RAG condition for the first result.

Published LongMemEval V1 full-history, retrieval, and retrieval-augmented results may be cited as external context. They are not a controlled head-to-head comparison because reader models, prompts, retrieval implementations, and judges differ.

The first result supports this narrow claim:

> End-to-end LongMemEval V1 accuracy of the reported pinned reader model using standalone Continuity through explicit, model-selected recall tools.

It does not by itself establish superiority over the paper's RAG configurations or evaluate ContinuityX, Insomnia, or Dream.

## Recorded outputs

Write one immutable result record per question. At minimum preserve:

```json
{
  "question_id": "...",
  "question_type": "...",
  "question_date": "...",
  "candidate_answer": "...",
  "reader_model": "...",
  "continuity_commit": "...",
  "tool_calls": [],
  "tool_call_count": 0,
  "elapsed_ms": 0,
  "run_id": "..."
}
```

Tool-call records must include the tool name, arguments, returned record identifiers, returned source-session identifiers where available, returned text, errors, and timing. Keep the reader-facing response exactly as delivered; diagnostic provenance may be stored separately.

Also emit the official evaluator-compatible JSONL projection:

```json
{"question_id":"...","hypothesis":"..."}
```

This allows later re-judging without rerunning ingestion, retrieval, or answer generation.

## Evaluation

Do not call a Codex judge during the benchmark run. Generate and freeze every candidate answer before grading begins.

For the current published 92.0% result, the effective 500-answer set was frozen before judging. The same frozen answers were graded independently by Grok 4.5 and Qwen3.8-Max, while an Aster/manual label set supplied the third vote. The primary published aggregation is a 2-of-3 majority: 460/500 correct, with 490/500 unanimous cases. Tool traces, tool-call counts, latency, and retrieval diagnostics were not used to determine semantic correctness. The promoted run artifact preserves the external judgments, reconstructed manual labels, consensus, answer hash, and the manual-provenance limitation.

For the earlier direct-reader baseline, frozen candidate answers were graded in separate Hermes grading sessions using only the question, question date where required, expected answer, candidate answer, and question-type rubric. Tool traces, tool-call counts, latency, and retrieval diagnostics were excluded from the grading input.

Record for every answer:

```json
{
  "question_id": "...",
  "verdict": "correct|incorrect",
  "judge_model": "...",
  "rationale": "...",
  "review_required": false
}
```

Use the official binary score for the primary metric. Preserve all grading inputs, outputs, and rationales so the frozen answers can be independently re-judged without rerunning retrieval or answer generation.

Grading reliability audit:

```text
completed answers:                    490
independently double-graded:            59  (12.04%)
independent-pass agreements:            55
independent-pass disagreements:          4
raw agreement on audited subset:     93.22%
```

Audit breakdown:

- original semantic-miss audit: 21/22 agreement, or 95.45%;
- recovered retry-2 miss audit: 12/13 agreement, or 92.31%;
- complete cap-50 recovered batch: 22/24 agreement, or 91.67%.

The audited subset was challenge-selected rather than random: 35 cases were chosen because the first pass marked them incorrect, while the complete 24-case cap-50 recovery batch was independently regraded. The 93.22% figure is therefore reported as inter-pass agreement on the audited subset, not as an unbiased estimate of grading error across all answers. The four disagreements—cases 93, 163, 366, and 442—were resolved in the final judgment set before aggregation.

## Reported metrics

Primary metrics:

- overall answer accuracy;
- accuracy by LongMemEval question type;
- correct abstention rate.

Agent and retrieval diagnostics:

- percentage of questions with at least one Continuity call;
- accuracy with and without a Continuity call;
- mean and percentile tool calls per question;
- percentage of questions where a gold evidence session appeared in returned results;
- accuracy when gold evidence was returned versus when it was not;
- time to first useful result and total elapsed time;
- tool errors and unreadable source handles.

Gold evidence identifiers are used only after answer generation to analyze traces. They never influence retrieval or the reader.

Ranking diagnostics are computed over all 500 effective final traces, including mechanical reader failures. For each required source session, the analysis records the minimum position at which that source appeared across every `memory_search` and `memory_overview` result list issued by the reader for that case.

- **Ordinary Recall@K:** for each case, divide the number of required source sessions with best rank at most K by the number of required sessions; report the macro-average across all 500 cases. A micro source-session value is also retained over all 948 required sessions.
- **Any-evidence Hit@K:** fraction of cases with at least one required source at rank K or better.
- **Complete-evidence Recall@K:** fraction of cases where every required source has a best rank at most K.
- **MRR:** mean reciprocal rank of the first required source across all 500 cases; a case with no required source in any ranked result contributes zero.
- **Complete-evidence rank:** the worst best-rank among all required sources for a case; it is missing when any required source never appears.

Because the reader selected and reformulated its own queries, these are agentic best-observed ranking metrics. They must not be represented as a conventional single-query offline retriever evaluation.

## Reproducibility record

Pin and publish with the result:

- LongMemEval dataset filename, revision, and file hash;
- Continuity repository commit and dirty status;
- reader model, reasoning setting, client version, and host configuration;
- exact reader system prompt;
- exact Continuity MCP tool schemas;
- Continuity configuration relevant to ingestion, lexical search, vectors, ranking, and result limits;
- run order, run ID, timestamps, and failure/retry policy;
- raw answers, traces, judgments, and aggregation code.

A failed instance may be retried only under a documented mechanical failure policy. The original failed trace remains in the result set.

## Non-goals for the first run

- reproducing the paper's complete experiment matrix;
- implementing another memory system;
- creating a harness-controlled RAG version of Continuity;
- running LongMemEval-M before the short-history harness is validated;
- evaluating ContinuityX, Dream, or Insomnia;
- paying for an API judge before the frozen answers exist;
- merging the 500 incompatible synthetic histories into one archive.

## Implementation phases

### Phase 1 — dataset adapter

Implemented in commit `6f6e6bb` on `feat/longmemeval-phase-1`:

- decode and validate LongMemEval instances;
- find one instance by `question_id`;
- convert its sessions to normal Continuity turn JSONL;
- replace source identifiers with opaque conversation and turn identifiers;
- keep the question/date separate from expected answers and evidence labels;
- test the boundary with synthetic fixtures.

The adapter reads the top-level array one instance at a time. This is ordinary bounded parsing, not a benchmark feature.

### Phase 2 — pinned real dataset preparation

Implemented in commit `3be86d8` on `feat/longmemeval-phase-2` against the official cleaned Short file:

```text
dataset revision: 98d7416c24c778c2fee6e6f3006e7a073259d48f
file:             longmemeval_s_cleaned.json
bytes:            277,383,467
SHA-256:          d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442
instances:        500
session entries:  23,867
turns:            246,750
```

Question-type counts:

```text
knowledge-update:             78
multi-session:               133
single-session-assistant:     56
single-session-preference:    30
single-session-user:          70
temporal-reasoning:          133
```

The real file revealed that a history can contain the same source session ID more than once at different haystack positions and dates. Each occurrence is preserved as a separate opaque Continuity conversation. The shared source ID remains only in private provenance.

`prepare-all` validates and prepares all instances in one pass:

```powershell
go run ./cmd/continuity-longmemeval prepare-all `
  -dataset .go-test-tmp\longmemeval-data\longmemeval_s_cleaned.json `
  -dataset-revision 98d7416c24c778c2fee6e6f3006e7a073259d48f `
  -output .go-test-tmp\longmemeval-prepared\s-98d7416c
```

The generated corpus is physically separated:

```text
reader/
  000001/
    question.json
    turns.jsonl
  ...
  000500/

private/
  manifest.json
  audit.json
  000001/
    case.json
    provenance.json
  ...
  000500/
```

Reader paths use ordinals rather than question IDs. The private tree contains the expected answer, question type, evidence IDs, source-ID mapping, dataset revision, dataset hash, and aggregate counts.

Preparation performs an in-memory structural audit before writing and an on-disk audit before publishing the output. The on-disk audit requires exact reader/private directory shapes, rejects unknown JSON fields, validates every Continuity turn, checks contiguous per-conversation sequences, rejects raw source IDs in identifiers or metadata, and hashes the complete reader tree.

```text
reader corpus SHA-256: 37170197d445c07b8beef4c3bcb0ccdf00bd2a90c4ae4751c8d736af97ed9599
audit result:          passed
```

The audit can be repeated independently:

```powershell
go run ./cmd/continuity-longmemeval audit `
  -prepared .go-test-tmp\longmemeval-prepared\s-98d7416c
```

A real ingestion smoke test used reader case `000001` with Continuity's normal JSONL importer. It inserted 550 turns across 53 conversations and created 50 fragments. The resulting current-runtime store reported 598 objects and passed 600 verification checks. No benchmark-specific importer was needed.

CVA authority was integrated into the benchmark branch by commit `cf1688d`. `ingest-all` opens the production single-file runtime directly and publishes each completed archive atomically from a `.partial` path. The live Short-dataset ingestion uses the pinned Qwen3 Embedding 8B model through OpenRouter and can be resumed from per-case archive and status files.

The downloaded dataset and generated corpus remain under ignored `.go-test-tmp/` paths and are not committed.

### Phase 3 — isolated CVA ingestion

Implemented in commit `4b9186f`.

`ingest-all` creates one verified single-file `.cva` per prepared instance. Each archive is published only after all turns, fragments, and embeddings are complete. Status files bind every archive ordinal to its private question ID, preventing the reader harness from loading the wrong synthetic history.

The command loads external-provider credentials from the repository-root `.env` without logging the API key. Completed archives are reopened and verified on resume rather than re-imported or re-embedded.

Corrected ingestion configuration:

```text
provider base URL:         https://openrouter.ai/api/v1
embedding model:           qwen/qwen3-embedding-8b
returned dimensions:       4096 native
provider request batch:    32 fragment texts
parallel CVAs:             8
request concurrency/CVA:   4
maximum concurrent calls: 32
transient HTTP retries:    8
initial retry delay:       500ms
request timeout:           2m
```

The live provider probe returned the expected 4,096-dimensional Qwen3 Embedding 8B vector before corpus ingestion began. The corrected run used:

```powershell
go run ./cmd/continuity-longmemeval ingest-all `
  -prepared .go-test-tmp\longmemeval-prepared\s-98d7416c `
  -output .go-test-tmp\longmemeval-ingested\s-98d7416c-qwen3-embedding-8b-tailfix-fast `
  -env .env `
  -model qwen/qwen3-embedding-8b `
  -request-batch 32 `
  -case-concurrency 8 `
  -embedding-concurrency 4 `
  -retries 8 `
  -retry-delay 500ms `
  -timeout 2m
```

Corrected authoritative corpus:

```text
CVA files:             500
status records:        500
turns:             246,750
conversations:      23,867
fragments:          42,274
embeddings:         42,274
CVA bytes:       1,043,599,255
integrity checks:  331,298
partial files:           0
aggregate audit:    passed
wall-clock span:    25m 14s including one resume
```

The first aggressive pass completed 290 archives before case `000298` failed while importing a transiently corrupted decoded role (`assistan\x00`). The prepared JSONL remained unchanged and valid. The exact same pinned command reopened and verified all 290 completed CVAs, rebuilt the unpublished cases, successfully completed case `000298` with 91 fragments, and finished the remaining corpus. Atomic publication prevented the failed partial archive from entering the benchmark corpus. The failure's precise runtime cause remains unresolved.

The independent aggregate audit matched all 500 ordinals and private question IDs to the prepared manifest, confirmed prepared turn and conversation counts, required fragment/embedding/processed-count parity for every case, matched every status byte count to its physical CVA, and found no partial files. Its report is stored beside the corpus as `aggregate-audit.json`.

Superseded original corpus:

```text
CVA files:          500
status records:     500
turns:              246,750
fragments:           21,690
embeddings:          21,690
CVA bytes:      666,388,704
integrity checks:   290,130
partial files:            0
aggregate audit:     passed
wall-clock span:     33m 34s
```

This corpus passed physical and count verification but is logically incomplete. The completed-import path failed to materialize the final partial window for each conversation. The corpus is retained only for diagnosis and must not be used for answer generation or scoring. Commit `ca25b00` corrects both normal and quota-aware JSONL imports and adds a 12-turn regression requiring the final `4–11` fragment after an `0–7` fragment.

One completed case encountered a Windows sharing violation while renaming its closed `.partial` file. No archive data was lost. Final publication now retries the rename for up to ten seconds, and the resumable rerun reopened and verified the first 488 CVAs before completing cases 489–500.

### Phase 4 — agent harness

Implemented in commit `6ff47a7`.

The `run` command supports one case, sequential execution, or a bounded parallel CVA pool. Every worker opens exactly one case archive, validates its status binding and object counts, runs a fresh reader conversation, records the complete read-only Continuity trace, and closes the archive before accepting another case.

Single case:

```powershell
go run ./cmd/continuity-longmemeval run `
  -prepared .go-test-tmp\longmemeval-prepared\s-98d7416c `
  -ingested .go-test-tmp\longmemeval-ingested\s-98d7416c-qwen3-embedding-8b-tailfix-fast `
  -output .go-test-tmp\longmemeval-agent-smoke `
  -case 000001 `
  -reader-model <model-id>
```

Sequential all-case execution uses `-workers 1`. The normal parallel configuration uses `-workers 5`, which keeps up to five independent CVA containers open at once. The harness permits up to 32 workers and now defaults to a 50-call per-case safety cap; this cap is harness protection rather than an official LongMemEval constraint. `-case` accepts either a padded ordinal or the private question ID and always forces one worker.

The reader uses an OpenAI-compatible chat-completions endpoint with model-selected function calls. It receives only the fixed system prompt, question date, and question. The available functions are the production read-only names `memory_overview`, `memory_search`, and `memory_read`; the harness performs no retrieval before the model acts.

The result root contains:

```text
run.json
answers.jsonl
results/
  000001.json
  ...
attempts/
  000001/
    <failed-attempt-timestamp>.json
```

Each case result preserves the requested model, Continuity revision, archive ordinal, final answer, token usage, timings, tool arguments, complete tool results, and errors. Completed cases are reusable on restart. Failed cases are retried, and every replaced failed result is archived under `attempts/<ordinal>/` before the next attempt is written. `answers.jsonl` is rebuilt as the official evaluator-compatible projection.

`run.json` binds the run ID to the exact selected ordinals and question IDs, reader model and endpoint, Continuity revision, worker count, tool-call ceiling, output-token ceiling, case timeout, reader timeout, retry count, retry delay, system prompt, and full tool schemas. A resumed run rejects a different configuration instead of mixing results.

The committed harness passed an end-to-end mock-reader smoke using the real CVA for case `000001`:

```text
selected cases:     1
completed:          1
failed:             0
tool calls:         2
sequence:           memory_search → memory_read → answer
candidate answer:   SMOKE_OK
```

That smoke validated archive selection, semantic query embedding through OpenRouter, search-result delivery to the reader, authoritative source reading, trace persistence, answer projection, and CVA shutdown. It did not measure answer quality and did not use the future production reader model.

### Corrected first-ten pilot

The first live-reader pilot used:

```text
reader:                qwen/qwen3.5-9b
reader endpoint:       https://openrouter.ai/api/v1
embedding model:       qwen/qwen3-embedding-8b
Continuity revision:   ca25b00856ce1ec029378a5db1f52d8961f421ff
cases:                 10
workers:               5
corrected turns:       5,177
corrected fragments:     881
corrected embeddings:    881
```

The first attempt on the old corpus exposed two independent defects:

1. OpenRouter reasoning-capable tool responses require `reasoning_details` to be returned unchanged on the next request. Commit `0414cc2` preserves that state.
2. Completed JSONL imports omitted final partial fragments. Commit `ca25b00` switches both import paths to complete materialization.

The corrected pilot required one documented mechanical retry because Qwen returned reasoning-only responses with no answer or tool call for three cases. The replaced failures remain under `attempts/<ordinal>/`.

Final pilot result:

```text
completed cases:              10/10
correct answers:               8/10
accuracy:                        80%
tool calls:                       26
mean tool calls:                 2.6
expected session returned:      9/10
expected session read:          9/10
total reader tokens:         185,770
mean case elapsed:             22.5s
```

Misses:

- case `000008` asked for the bedroom wall color. A failed first attempt retrieved and read the correct lighter-gray source, but the mechanical retry selected the wrong memory and answered that the information was unavailable;
- case `000009` asked when the animal-shelter dinner occurred. The exact evidence was indexed in the corrected `4–11` tail fragment as Valentine's Day, but the reader stopped at an earlier fragment and answered only February 2023 instead of February 14th.

The pilot confirms the corrected corpus can expose answer-bearing tail turns, but it also shows that Qwen3.5-9B can emit reasoning-only empty completions and can stop source navigation too early. The later full run therefore used the pinned DeepSeek reader configuration recorded above.

### Commit trail

```text
422b1bc  docs: define LongMemEval agent-tool benchmark
6f6e6bb  feat: add LongMemEval phase 1 dataset adapter
3be86d8  feat: prepare pinned LongMemEval short corpus
cf1688d  merge: integrate CVA authority into LongMemEval benchmark
4b9186f  feat: ingest LongMemEval corpus with OpenRouter embeddings
6ff47a7  feat: add LongMemEval agent harness
5ba1f32  fix: preserve failed benchmark attempts
0414cc2  fix: preserve reader reasoning across tool calls
ca25b00  fix: materialize final fragments after JSONL import
```

### Later phases

5. Optionally rerun the frozen answers through an external official or preferred judge for comparison.
6. Run the medium-history corpus only after deciding whether its additional cost provides useful product evidence.


The benchmark adapter remains outside Continuity's production retrieval logic and must not introduce benchmark-specific behavior into the product.

## Published benchmark inputs and source

For auditability, this repository includes the exact benchmark-specific adapter and runner source under `source-snapshot/`, plus every prepared corpus under `corpora/prepared/`. The source retains references to private Continuity interfaces but does not include their implementations. The prepared corpora expose the complete transformation from the pinned LongMemEval dataset into reader-safe turns, private gold/provenance records, manifests, and retry subsets before any `.cva` ingestion occurs.
