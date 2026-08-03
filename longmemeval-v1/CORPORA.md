# Prepared corpora

These are exact byte-for-byte copies of the prepared LongMemEval directories used during benchmark execution.

The `reader/` trees contain only reader-visible questions and normalized turn JSONL. The `private/` trees contain gold answers, question types, evidence-session identifiers, provenance mappings, manifests, and audits used only after answer generation or for case binding.

No `.cva` files are included. The prepared data precedes Continuity ingestion and is therefore independently inspectable.

| Corpus | Files | Bytes | Purpose |
|---|---:|---:|---|
| `s-98d7416c` | 2,002 | 307,304,376 | authoritative complete 500-case prepared corpus |
| `s-98d7416c-first10` | 42 | 6,217,798 | prepared case subset used for a pilot, shard, retry, or cap adjustment |
| `s-98d7416c-nous-failed-cap50-01` | 138 | 20,927,814 | prepared case subset used for a pilot, shard, retry, or cap adjustment |
| `s-98d7416c-nous-failed-retry1-01` | 158 | 23,972,196 | prepared case subset used for a pilot, shard, retry, or cap adjustment |
| `s-98d7416c-nous-failed-retry1-02` | 158 | 23,928,327 | prepared case subset used for a pilot, shard, retry, or cap adjustment |
| `s-98d7416c-nous-failed-retry1-03` | 154 | 23,400,262 | prepared case subset used for a pilot, shard, retry, or cap adjustment |
| `s-98d7416c-nous-failed-retry2-01` | 110 | 16,575,599 | prepared case subset used for a pilot, shard, retry, or cap adjustment |
| `s-98d7416c-nous-failed-retry2-02` | 106 | 15,920,531 | prepared case subset used for a pilot, shard, retry, or cap adjustment |
| `s-98d7416c-nous-failed-retry3-01` | 86 | 12,927,069 | prepared case subset used for a pilot, shard, retry, or cap adjustment |
| `s-98d7416c-nous-failed-retry3-02` | 82 | 12,285,101 | prepared case subset used for a pilot, shard, retry, or cap adjustment |
| `s-98d7416c-nous-remaining-01` | 382 | 58,364,505 | prepared case subset used for a pilot, shard, retry, or cap adjustment |
| `s-98d7416c-nous-remaining-02` | 378 | 57,854,341 | prepared case subset used for a pilot, shard, retry, or cap adjustment |
| `s-98d7416c-nous-remaining-03` | 378 | 57,743,681 | prepared case subset used for a pilot, shard, retry, or cap adjustment |
| `s-98d7416c-nous-remaining-04` | 378 | 57,797,526 | prepared case subset used for a pilot, shard, retry, or cap adjustment |

The authoritative reader-tree hash recorded during preparation is `37170197d445c07b8beef4c3bcb0ccdf00bd2a90c4ae4751c8d736af97ed9599`. The upstream cleaned Short dataset SHA-256 is `d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442`.
