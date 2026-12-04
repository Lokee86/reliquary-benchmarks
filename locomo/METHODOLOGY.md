# LoCoMo baseline methodology

## Status

The first full Reliquary agentic LoCoMo run completed on 2026-08-25. See `RESULTS.md` for the scorecard, integrity repairs, mechanical-failure accounting, and publication caveat. The run is authoritative as an internal diagnostic baseline, but not publication-clean/homogeneous because several benchmark-harness recovery behaviors were corrected during execution and only unresolved cases were rerun afterward.

## Purpose

Measure Reliquary's ordinary Archive retrieval against LoCoMo without Insomnia, Dream, Ego, memory extraction, reranking, or benchmark-specific retrieval tuning.

## Frozen baseline

- one `.cva` per LoCoMo conversation;
- LoCoMo `dia_id` is preserved as the Archive node ID;
- all sessions for a sample form one chronological canonical branch;
- each stored turn includes the source session date, speaker name, text, and distributed BLIP image caption when present;
- fragment policy: 8 turns, 2-turn overlap;
- retrieval: 30 candidates, 10 results, lexical weight 0.45, semantic weight 0.55;
- embeddings: the configured Reliquary embedding route;
- answerer target: Nous `stealth/ox-alpha` while it is available;
- QA scoring follows LoCoMo's category-specific F1/adversarial rules;
- retrieval is reported separately as gold `evidence` node-ID recall.

The date and BLIP-caption treatment follows the information supplied by LoCoMo's own RAG/evaluation helpers: retrieved dialogue contexts include session date text and image captions.

## Primary pipeline

1. `tools/prepare.py` converts upstream `data/locomo10.json` to graph JSONL plus question JSONL.
2. Reliquary's generic `import graph-jsonl` imports each graph into an isolated CVA and materializes ordinary Archive fragments.
3. `agent-runner/` opens the ordinary Archive/vector generation and gives Ox Alpha only a `memory_recall` tool.
4. Each `memory_recall` delegates to DeepSeek V4 Flash, which can iteratively call `memory_search` and `memory_read` against Reliquary before returning source-grounded evidence to Ox.
5. Ox produces the short LoCoMo answer. The runner records returned/read node IDs, nested retrieval traces, model usage, and gold-evidence recall separately from QA correctness.
6. `tools/merge_agent_shards.py` combines successful shard JSONL files; `tools/evaluate.py` then reports LoCoMo QA score and retrieval recall.

This matches the division of labor used by the promoted 92% LongMemEval V1 condition while substituting Ox Alpha as the final reader.

## Semantic J-score

The deterministic LoCoMo score is supplemented by a separate binary semantic review. Categories 1–4 are judged correct when the prediction is semantically equivalent to the reference answer, allowing paraphrases, aliases, harmless extra wording, and equivalent or reasonably approximate date expressions while requiring materially complete multi-part answers. Contradictions and material omissions are incorrect.

Category 5 is adversarial: its `answer` field is a plausible distractor, not the truth target. A category-5 prediction is correct only when it clearly states that the requested information is not mentioned or unavailable.

Rows receiving a deterministic score of exactly `1.0` are safe semantic wins and may be accepted automatically. All other successful rows are reviewed individually from question, reference answer, and prediction only; retrieval traces and external knowledge are excluded. Mechanical failures are reported separately and count as zero only in the end-to-end J-score. The 2026-08-25 run used Aster / GPT-5.6 Sol as a single semantic judge; it is therefore an internal J-score rather than a replicated external judge result.

## Sharding and resume

`agent-runner` partitions a question file deterministically with `--shard-count N --shard-index I`; a question belongs to shard `I` when its absolute question index modulo `N` equals `I`. `--offset` may restrict the starting range and `--limit` may cap a test invocation without changing the persisted shard identity.

Every output JSONL has a sidecar run manifest containing the archive/question paths, reader, retrieval-controller model, offset, and shard identity. Re-running the same command resumes automatically from successful result IDs. A mismatched model, archive, question file, offset, or shard is refused instead of being mixed into the existing output; `--fresh` explicitly starts over.

Successful rows are flushed individually to the main JSONL. Failed cases are written to an `.errors.jsonl` sidecar and make the process exit nonzero; they are not marked complete, so the same shard command retries them on the next invocation. On startup, an incomplete trailing JSONL write is repaired before completed IDs are loaded.

## Evidence boundary

The benchmark repository contains adapter/evaluation code, not proprietary Reliquary implementation. The upstream LoCoMo dataset is not vendored. `.cva` files and local prepared corpora remain ignored generated artifacts.
