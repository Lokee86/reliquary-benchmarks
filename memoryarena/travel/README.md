# MemoryArena Travel — Reliquary Native Fixture

## Purpose

Run one published MemoryArena group-travel task against the **native Reliquary memory/runtime API** while preserving MemoryArena's task, environment, search surfaces, tools, and evaluator.

This is not intended to be a strict MemoryArena leaderboard submission because Reliquary does **not** use MemoryArena's pre-inference `wrap_user_prompt()` retrieval step. The benchmark task and scoring remain unchanged; memory interaction is the experimental variable. Warlock is not part of the benchmark integration boundary.

## Fixture

- MemoryArena dataset: `ZexueHe/memoryarena`, config `group_travel_planner`, test split.
- Frozen task: **ID 1**.
- Base person: **Jennifer**.
- Subsequent sessions: **8** (`Eric`, `Emma`, `Bart`, `Zoey`, `Noah`, `Aurora`, `Emily`, `Mary`).
- Frozen raw record: `travel_task_1.json`.
- Upstream clone used for environment/evaluator: `C:\!bin\benchmarks\MemoryArena`.

## Search-surface rule

Do **not** filter or task-specialize any TravelPlanner database.

The test must use the complete published environment, including the full `clean_Flights_2022.csv` (~305 MB), full restaurant/accommodation/attraction tables, distance matrix, and city data. Reducing those tables changes tool search surfaces and invalidates the comparison.

## Native Reliquary protocol

For each run create a fresh REL and fresh PHY.

Travel has one special initialization step: MemoryArena provides a fixed `base_person` itinerary before the model-planned rounds. Treat Jennifer's base query and finalized plan as **session 0 evidence** in the fresh REL, explicitly finalize that live Episode with `ReliquaryRuntimeHost::finalize_explicit_session`, then run normal memory processing before Eric's session. This matches the information available to MemoryArena memory systems without pre-injecting it into the model.

For each subsequent traveller:

1. Start a fresh model session with only the current traveller request and the benchmark agent system instructions; do not restore prior traveller conversation context.
2. Expose the unmodified MemoryArena travel tools:
   - `FlightSearch`
   - `RestaurantSearch`
   - `AccommodationSearch`
   - `AttractionSearch`
   - `DistanceMatrix`
   - `CitySearch`
3. Expose the same model-facing history tool surface and progressive unlock rules as Warlock, implemented directly over Reliquary:
   - `memory_search` is available at session start. Use the configured embedding route, then query owner-local REL and attached-PHY retrieval lanes separately with `ReliquaryRuntimeHost::retrieve_reliquary_memories` and `retrieve_phylactery_memories`, matching Warlock's grouped-by-owner semantics.
   - `memory_provenance` is unavailable initially and unlocks only after `memory_search` returns an eligible REL Memory. It may read only Memories returned by `memory_search` during the current traveller task. PHY Memories do not unlock provenance, matching Warlock.
   - `archive_search` is unavailable initially and unlocks only for a Reliquary owner after `memory_provenance` expands source evidence for that owner.
   - `echo_read` is unavailable initially and unlocks only for exact source fragments returned by provenance, archive search, or live transcript search that expose Echo evidence.
   - `live_transcript_search` is exposed only if the current traveller conversation has entered the same compacted state that causes Warlock to expose it; otherwise it remains unavailable.
   - Current-context assembly, retained Echo evidence rendering, token estimation, branch-scoped checkpoint application, and compaction planning must use the shared `warlock-context` crate at `warlock-v2/crates/warlock-context`; the benchmark must not copy or approximate that policy.
   - Tool names, descriptions, JSON schemas, limits, per-task access guards, and progressive unlock behavior should be copied from Warlock's current `chat_tool_definitions.rs` / `chat_tool_runtime.rs`, not approximated by the benchmark adapter.
4. Do **not** call MemoryArena `memory.wrap_user_prompt()` or otherwise retrieve memory before model inference.
5. Persist the complete session/tool trace through `ReliquaryRuntimeHost` interaction APIs (`open_session`, message append/completion, Echo events as applicable).
6. At the traveller boundary, explicitly finalize the current live Episode with `ReliquaryRuntimeHost::finalize_explicit_session`, producing `EpisodeBoundary::Explicit` and ImmediateLive Insomnia work. Wait for the chosen Insomnia/Dream/vector quiescence point before starting the next traveller session. `close_session()` also finalizes any remaining non-empty tail explicitly, but the benchmark should call the explicit trigger deliberately so the boundary is observable and attributable.
7. Require the traveller plan to terminate through a strict `submit_travel_plan` tool call. Validate that schema, then deterministically render/serialize it into MemoryArena's evaluator-visible plan structure; do not accept free-form assistant text as the terminal plan.

The model must decide whether historical state is relevant, formulate the query, inspect returned memory, and expand evidence as needed. MemoryArena travel tools are additive domain tools; they must not change or replace the Warlock-equivalent Reliquary history-tool surface.

## Model and comparison

Primary model: `gpt-5-mini`, matching MemoryArena's released travel configs.

Initial comparison:

- **Reliquary-native:** fresh REL/PHY + model-directed retrieval.
- **Reference control:** same model/environment/task with persistent memory unavailable.

A canonical MemoryArena automatic retrieve-and-inject run may be added as a third reference condition, but it is not the primary comparison.

## Metrics

Use MemoryArena's published travel evaluator unchanged:

- **PS** — full person-plan pass rate.
- **SPS** — constrained-slot success score.
- **SR** — complete group success rate.

Also record Reliquary diagnostics separately:

- memory searches per traveller;
- provenance expansions;
- archive searches;
- whether required historical facts were present and retrieved;
- Insomnia/Dream inference calls and cost;
- agent input/output tokens and cost;
- repeated searches/replanning caused by missing or stale context.

## Current setup status

- Upstream MemoryArena clone: present.
- Published full flight database: present, unfiltered.
- Remaining TravelPlanner databases: present from upstream MemoryArena.
- Travel-only Python environment: present in upstream clone `.venv`.
- Task ID 1: frozen locally.
- Tool smoke test: passed against full database; seeded flight `F3573659` and Rockford restaurant/accommodation searches resolve correctly.
- Benchmark-only Reliquary process bridge: implemented under `reliquary-bridge/`; JSONL stdin/stdout, no ABI/FFI/DLL.
- Python bridge adapter: implemented as `reliquary_adapter.py`.
- Native background quiescence status: implemented in `ReliquaryRuntimeHost::background_status()` for Insomnia + REL/PHY vector + Dream backlog.
- Existing MemoryArena Python agent adapted through `reliquary_travel_agent.py`; upstream TravelPlanner tools/databases and evaluator remain unchanged.
- Warlock-equivalent dynamic history-tool access is enforced by `reliquary_tool_runtime.py`; there is no pre-inference memory injection.
- Final plans are forced through strict `submit_travel_plan`, validated, and passed to the published evaluator as structured day objects.
- `run_reliquary.py` is the task runner. It defaults to `openai/gpt-5-mini` through OpenRouter when `OPENROUTER_API_KEY` is set and uses the supplied Reliquary config for Insomnia/Dream/embedding routes.
