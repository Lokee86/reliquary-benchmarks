# Artifact inventory

All `longmemeval-agent-*` run directories were copied from the isolated benchmark worktree.

| Run | Files | Bytes |
|---|---:|---:|
| `longmemeval-agent-deepseek-v4-flash-first10` | 14 | 378.03 KiB |
| `longmemeval-agent-deepseek-v4-flash-latest-first10` | 12 | 13.19 KiB |
| `longmemeval-agent-ling-2.6-flash-first10` | 14 | 385.54 KiB |
| `longmemeval-agent-mock-smoke-v2` | 3 | 44.23 KiB |
| `longmemeval-agent-nemotron-3-nano-30b-a3b-free-first10` | 18 | 322.87 KiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-cap50-rerun` | 36 | 4.72 MiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-cap50-rerun-throttled` | 36 | 9.10 MiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-effective-cap50-final` | 501 | 46.25 MiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-effective-final` | 501 | 42.07 MiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-effective-pre-retry` | 501 | 39.63 MiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-effective-retry1` | 501 | 41.20 MiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-effective-retry2` | 501 | 42.07 MiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-first10` | 12 | 12.71 KiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-first10-rerun` | 14 | 572.79 KiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-full` | 564 | 42.20 MiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-retry-000002-a1` | 3 | 87.97 KiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-retry-000068-a1` | 3 | 115.48 KiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-retry-000070-a1` | 3 | 112.18 KiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-retry1-01` | 41 | 4.25 MiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-retry1-02` | 41 | 3.94 MiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-retry1-03` | 40 | 4.10 MiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-retry2-01` | 29 | 3.85 MiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-retry2-02` | 28 | 3.62 MiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-retry3-01` | 23 | 2.97 MiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-retry3-02` | 22 | 3.03 MiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-shard-01` | 97 | 7.14 MiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-shard-02` | 96 | 7.09 MiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-shard-03` | 96 | 7.00 MiB |
| `longmemeval-agent-nous-deepseek-v4-flash-0731-shard-04` | 96 | 6.89 MiB |
| `longmemeval-agent-qwen3.5-9b-first10` | 12 | 319.66 KiB |
| `longmemeval-agent-qwen3.5-9b-first10-corrected-full` | 20 | 423.77 KiB |
| `longmemeval-agent-qwen3.5-9b-first10-tailfix` | 17 | 424.22 KiB |
| `longmemeval-agent-qwen3.5-9b-first10-v2` | 12 | 308.85 KiB |

Metadata copied:

- `longmemeval-v1\metadata\prepared-manifest.json`
- `longmemeval-v1\metadata\prepared-audit.json`
- `longmemeval-v1\metadata\ingestion-aggregate-audit.json`
- `longmemeval-v1\metadata\ingestion-status`

Additional published benchmark artifacts:

- all 14 prepared corpus trees under `longmemeval-v1/corpora/prepared/`;
- the exact 30-file benchmark adapter and harness source snapshot;
- full-set retrieval ranking metrics and per-case ranks in `final-cap50/retrieval-ranking-metrics.json`;
- a human-readable retrieval ranking report in `final-cap50/RETRIEVAL_RANKING.md`;
- the reproducible metric generator at `longmemeval-v1/tools/compute_retrieval_ranking_metrics.py`.

Deliberately not copied: the upstream dataset file, `.cva` archives, Continuity implementation packages, and credentials.
