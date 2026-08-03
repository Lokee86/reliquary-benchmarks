from pathlib import Path

benchmark = Path('docs/longmemeval-v1-agent-benchmark.md')
text = benchmark.read_text(encoding='utf-8').replace('\r\n', '\n')
old_status = '''Implemented and verified:

- benchmark design and data-boundary plan;
- LongMemEval V1 dataset adapter;
- pinned preparation and leakage audit of all 500 Short instances;
- one isolated, fully embedded, verified CVA per instance;
- resumable OpenRouter ingestion using Qwen3 Embedding 8B;
- single-case, sequential, and five-worker agent execution harness;
- exact read-only Continuity tool traces and evaluator-compatible answer export;
- unit coverage and a mock-reader end-to-end smoke against a real prepared CVA.

Not yet performed:

- pinning the live reader model and reasoning configuration;
- generating and freezing the 500 candidate answers;
- grading those frozen answers;
- publishing an accuracy result.

There is therefore no LongMemEval score yet.
'''
new_status = '''Implemented and verified:

- benchmark design and data-boundary plan;
- LongMemEval V1 dataset adapter;
- pinned preparation and leakage audit of all 500 Short instances;
- resumable OpenRouter ingestion using Qwen3 Embedding 8B;
- single-case, sequential, and five-worker agent execution harness;
- exact read-only Continuity tool traces and evaluator-compatible answer export;
- reader reasoning-state preservation across OpenRouter tool turns;
- complete final-fragment materialization for bounded JSONL imports;
- a corrected ten-case Qwen3.5-9B pilot with frozen answers and judgments.

Invalidated and pending replacement:

- the original 500-CVA corpus omitted each conversation's incomplete final fragment because bulk JSONL import called ordinary materialization instead of completed-import materialization;
- those 500 CVAs and their 21,690 embeddings must not be used for the benchmark and must be rebuilt.

Not yet performed:

- rebuilding and auditing the corrected 500-CVA corpus;
- pinning the production reader configuration for the full run;
- generating and freezing the 500 candidate answers;
- grading those frozen answers;
- publishing a full benchmark accuracy result.

The corrected ten-case pilot scored 8/10. It is a diagnostic pilot, not the final LongMemEval result.
'''
if old_status not in text:
    raise SystemExit('status block not found')
text = text.replace(old_status, new_status)
text = text.replace('Final corpus:\n\n```text\nCVA files:', 'Superseded original corpus:\n\n```text\nCVA files:', 1)
marker = '''aggregate audit:     passed
wall-clock span:     33m 34s
```

One completed case encountered'''
replacement = '''aggregate audit:     passed
wall-clock span:     33m 34s
```

This corpus passed physical and count verification but is logically incomplete. The completed-import path failed to materialize the final partial window for each conversation. The corpus is retained only for diagnosis and must not be used for answer generation or scoring. Commit `ca25b00` corrects both normal and quota-aware JSONL imports and adds a 12-turn regression requiring the final `4–11` fragment after an `0–7` fragment.

One completed case encountered'''
if marker not in text:
    raise SystemExit('corpus marker not found')
text = text.replace(marker, replacement, 1)
pilot = '''### Corrected first-ten pilot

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

The pilot confirms the corrected corpus can expose answer-bearing tail turns, but it also shows that Qwen3.5-9B can emit reasoning-only empty completions and can stop source navigation too early. The full 500-case run remains blocked on rebuilding the corpus and deciding whether this reader behavior is acceptable for the production configuration.

'''
commit_marker = '### Commit trail\n'
if commit_marker not in text:
    raise SystemExit('commit marker not found')
text = text.replace(commit_marker, pilot + commit_marker, 1)
text = text.replace('''5ba1f32  fix: preserve failed benchmark attempts
```''', '''5ba1f32  fix: preserve failed benchmark attempts
0414cc2  fix: preserve reader reasoning across tool calls
ca25b00  fix: materialize final fragments after JSONL import
```''')
benchmark.write_text(text, encoding='utf-8', newline='\n')

evaluation = Path('docs/evaluation.md')
eval_text = evaluation.read_text(encoding='utf-8').replace('\r\n', '\n')
old = 'The active external benchmark implementation is documented in [LongMemEval V1 agent-tool benchmark](longmemeval-v1-agent-benchmark.md). The pinned Short corpus has been prepared, audited, ingested into 500 isolated CVAs, and exercised through the agent harness with a mock reader. No live-model answers or benchmark score have been produced yet. The benchmark evaluates Continuity through explicit model-selected tool calls rather than converting it into a harness-controlled RAG backend.'
new = 'The active external benchmark implementation is documented in [LongMemEval V1 agent-tool benchmark](longmemeval-v1-agent-benchmark.md). The pinned Short dataset is prepared and audited. The original 500-CVA ingestion was invalidated after the first live-reader pilot exposed missing final conversation fragments; commit `ca25b00` fixes completed JSONL materialization. A corrected ten-case Qwen3.5-9B pilot scored 8/10, but the full 500-CVA corpus must be rebuilt before the benchmark can proceed. The benchmark evaluates Continuity through explicit model-selected tool calls rather than converting it into a harness-controlled RAG backend.'
if old not in eval_text:
    raise SystemExit('evaluation paragraph not found')
evaluation.write_text(eval_text.replace(old, new), encoding='utf-8', newline='\n')
