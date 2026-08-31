# MemoryArena Reliquary bridge

Benchmark-only process API between the Python MemoryArena harness and the Rust Reliquary/Warlock context libraries.

This is intentionally a sidecar executable, not a DLL, C ABI, Python extension, or product service. Python starts one process per benchmark group and communicates with newline-delimited JSON over stdin/stdout. The process keeps the REL, PHY, `ReliquaryRuntimeHost`, compaction state, and runtime routes alive for the group.

## Ownership

Python remains authoritative for MemoryArena task loading, travel tools, model-agent orchestration, forced `submit_travel_plan`, and the official evaluator.

The bridge owns only native product behavior that must not be reimplemented in Python: Reliquary turn/Echo persistence, episode finalization, Insomnia/vector/Dream background processing, memory/provenance/archive operations, and `warlock-context` current-context/compaction policy.

## Protocol

Every request is one JSON object with an optional numeric `id` and an `op`. Every response is one JSON object with the same `id`, `ok`, and either `result` or `error`.

Current operations: `ping`, `init`, `open_session`, `append_message`, `put_echo`, `finalize_explicit`, `background_status`, `memory_search`, `memory_provenance`, `archive_search`, `live_transcript_search`, `echo_read`, `echo_events`, `transcript`, `context_request`, `compaction_plan`, `commit_compaction`, `close_session`, and `shutdown`.

`background_status` is based on native host state, not sleeps: it reports Insomnia work plus REL/PHY vector and Dream backlogs and marks the runtime quiescent only when all are drained.

The Python wrapper is `../reliquary_adapter.py`. It can launch the bridge through Cargo for development or use `MEMORYARENA_RELIQUARY_BRIDGE` to point at a prebuilt executable for benchmark runs.
