# BEAM 100k artifacts — 2026-12-05

[Run report and score comparison](../../RESULTS-100K-2026-12-05.md)

- [Official score](official-score.json) and [independent review](independent-review.json) record the rubric outcomes and individual independent grades.
- [Answer summary](answer-summary.json) and [token usage](token-usage.json) record retrieval totals, median latency, and answer and judge usage with preflight separate.
- [Ordering comparison](ordering-paired-comparison.json) and [missed milestones](ordering-pilot-only-milestones.txt) compare the same 40 probes with the earlier ordering-only run.
- [Run provenance](provenance.json) records the source, dataset, settings, and input fingerprints of the original run.
- [Answers and scoring ZIP](answers-and-scoring.zip) contains 400 answers, their questions and frozen rubrics, the corresponding official judge calls and judgments, the official results workbook, sealed independent annotations, exact benchmark runner source, and scoring and run metadata. The earlier ordering run's answers and alignments are under `ordering-pilot/`.
- [Answer and retrieval traces](answer-retrieval-traces.tar.xz) contains all 400 final answer receipts, the Context Agent calls and delivered packages, answer token receipts, batch logs, four saved retry receipts, and 40 receipts from the earlier ordering pilot. Match a trace to a scoring input by its REL number, ability and zero-based probe index.

The scoring archive uses `answers/1/` through `answers/20/` for answer exports and `probes/beam-100k-01.json` through `probes/beam-100k-20.json` for question and rubric inputs. The archived input-fingerprint manifest uses paths relative to the archives.

The snapshot records routes by label and removes machine-local paths from operational metadata. The runner manifest points to a relative Core checkout. Reliquary owner containers, the downloaded dataset shard, credential configuration and compiled binaries stay outside the bundles. The three upstream rubric scorer source hashes in the fingerprint manifest identify the pinned external scorer.
