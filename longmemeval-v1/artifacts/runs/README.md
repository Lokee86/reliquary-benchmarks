# Benchmark run artifact policy

`artifacts/runs/` is the durable, Git-tracked home for benchmark runs that are used as reported results, regression baselines, paper evidence, or optimization targets.

Execution scratch directories such as Continuity's `.go-test-tmp/` may remain ignored. They are appropriate for incomplete runs, temporary shards, caches, and disposable diagnostics. A scratch run becomes a durable experiment only after its effective result set and provenance are promoted here.

A promoted run should preserve, when available:

- final per-case result traces;
- the exact effective-set composition and retry provenance;
- source `run.json` manifests, model identifiers, endpoints, prompts, tool schemas, limits, timeouts, and source revision;
- frozen answers used for grading;
- per-case judge outputs and judge summaries;
- consensus/adjudication output when multiple judges are used;
- hashes that identify the dataset, frozen answer set, and promoted result set;
- explicit limitations when exact reproduction is impossible, such as a `+dirty` source revision or a missing historical artifact.

CVAs, prepared/source corpora, ingestion caches, credentials, and other large regenerable/runtime inputs can remain ignored unless a specific experiment requires them to be archived separately.

A result should not be cited as a benchmark baseline after its only copy remains in an ignored scratch directory.
