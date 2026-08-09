# LME-V1 DS4 + GPT-5.6 Sol — effective full 500

## Result

This record preserves the effective 500-case LongMemEval V1 run that used DeepSeek V4 Flash as the delegated retrieval controller and GPT-5.6 Sol at high reasoning effort as the reader. The final 500-answer set was judged independently by Aster/manual review, Grok 4.5, and Qwen3.8-Max.

| Judge | Correct | Accuracy |
| --- | ---: | ---: |
| Aster / manual | 460 / 500 | 92.0% |
| Grok 4.5 | 460 / 500 | 92.0% |
| Qwen3.8-Max | 458 / 500 | 91.6% |
| **2-of-3 majority** | **460 / 500** | **92.0%** |

Judge agreement was **490/500 unanimous**. The ten disagreement ordinals were **17, 93, 128, 129, 136, 161, 186, 222, 255, 424**.

## Effective-set construction

This was a composite effective full set rather than a single uninterrupted invocation. `provenance.json` records the selected source run for every ordinal.

| Source run | Cases selected |
| --- | ---: |
| `lme-sol-ds-openrouter-remaining37` | 36 |
| `lme-sol-ds-openrouter-remaining431-a` | 215 |
| `lme-sol-ds-openrouter-remaining431-b` | 215 |
| `lme-sol-ds-openrouter-retry155` | 1 |
| `lme-sol-ds-openrouter-retry294` | 1 |
| `lme-sol-ds-recall-all-original-failures` | 32 |

The constituent `run.json` files are preserved under `source-runs/`.

## Runtime configuration

- Reader: `gpt-5.6-sol` through the Codex endpoint, reasoning effort `high`.
- Retrieval controller: `deepseek/deepseek-v4-flash-0731` through OpenRouter.
- Retrieval-controller safeguard: 50 tool calls; 2,048 output tokens.
- Embedding model: `qwen/qwen3-embedding-8b`.
- Main shards used 12 workers, 15-minute case timeout, 10-minute reader timeout, 8 retries, and 1-second retry delay.
- Reader tool/output budgets were unlimited (`0`) on the main shards. One 32-case recovery shard retained a 4,096 reader-output-token cap; the exact source-run manifests preserve this difference.
- The reader-facing tool was `memory_recall`; the exact system prompt and tool schema are preserved in each source `run.json`.

## Preserved artifacts

- `results/`: all 500 final per-case result/tracing JSON files.
- `provenance.json`: ordinal -> source-run mapping for the effective set.
- `source-runs/`: exact run manifests for all six source runs.
- `judges/grok45/`: complete Grok 4.5 frozen-answer and per-case judgment artifacts.
- `judges/qwen38/`: complete Qwen3.8-Max frozen-answer and per-case judgment artifacts.
- `judges/aster-manual-reconstructed/`: reconstructed manual label set and provenance note.
- `judges/consensus.json`: all three labels, unanimity, and majority result for every case.
- `manifest.json`: machine-readable experiment identity, model/configuration summary, hashes, composition, judging totals, and provenance limitations.

The frozen 500-answer set used by Grok and Qwen has SHA-256 `c8ed4f06c597818e02804feda37aff357328c99b1c843e5b3d77177b2e0b1650`. The stable hash over the 500 final result files in this promoted record is `2c6014ff93fe21cd59b798889ace914521f8a24d8c4ac7997cfe134746197a7d`.

## Provenance limitations

The result data itself is now preserved, but two historical limitations must remain explicit. First, the source manifests record Continuity revision `aa2d35b18692d739a643fbd8d7ff7601b5621afb+dirty`; the uncommitted diff was not separately archived, so the exact executing source state cannot be reconstructed from Git alone. Second, the original Aster/manual per-case judgment file was not saved. The manual label set here is reconstructed from the preserved Grok labels plus the six explicitly recorded manual/Grok disagreements: manual-wrong/Grok-pass **222, 255, 424**; Grok-wrong/manual-pass **17, 128, 186**. This reconstruction reproduces the recorded **460/500** manual total and the recorded **490 unanimous / 10 disagreement / 460 majority** consensus exactly.

## Artifact lifecycle rule

`.go-test-tmp/` is an execution scratch directory and should remain ignored. Any run used for a reported benchmark number, regression baseline, paper result, or optimization target must be **promoted into the benchmark repository's tracked `artifacts/runs/` tree before the scratch copy is treated as disposable**. CVAs, prepared corpora, ingestion caches, credentials, and other regenerable/runtime-heavy inputs remain ignored.
