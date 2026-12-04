# Memory benchmark roadmap

Updated: 2026-08-25

## Goal

Use public, reproducible benchmarks to measure Reliquary and adjacent memory layers while minimizing paid judge/inference cost. Prefer deterministic metrics, operation-level diagnostics, and benchmarks that exercise capabilities not already covered by LongMemEval and LoCoMo.

## Completed

### LongMemEval V1

Promoted result: 92.0% majority-judged end-to-end. Strong retrieval coverage and iterative retrieval-controller evidence.

### LoCoMo

Current agentic baseline: 58.50% deterministic F1 end-to-end on the standard 1,540-question subset; 74.94% supplementary semantic J-score; 93.48% exact-turn evidence recall overall. Numerically #2 by deterministic F1 against the current Prism/SOTA2 comparison table, subject to external reproduction/acceptance. Paid Prism/GPT-4o J-score reproduction is deferred for cost reasons.

## Recommended next benchmarks

### 1. MemoryAgentBench — highest priority

ICLR 2026 benchmark designed around incremental multi-turn interaction. Four competency families:

- Accurate Retrieval
- Test-Time Learning
- Long-Range Understanding
- Conflict Resolution

Most core tasks use deterministic exact/substring matching or Recall@5. Only its LongMemEval and InfBench summarization components require LLM judging, so those can be skipped initially because LongMemEval is already covered independently.

Why it matters:

- conflict resolution maps directly onto supersession/update behavior;
- FactConsolidation is relevant to Dream/Insomnia-style consolidation;
- EventQA gives another retrieval measurement without LoCoMo's scoring ambiguity;
- test-time learning measures whether accumulated state improves future behavior rather than merely recalling a fact.

Recommended first condition: Basic Reliquary only, deterministic task families only. Add Insomnia/Dream as ablations afterward.

Source: https://github.com/HUST-AI-HYZ/MemoryAgentBench

### 2. MemBench (ACL 2025) — high priority

Evaluates factual versus reflective memory under both participation and observation scenarios, with explicit effectiveness, efficiency, recall, and capacity measurements. Includes noisy histories around 10k and 100k tokens.

Why it matters:

- reflective memory is much closer to what Insomnia/Dream are intended to produce than LoCoMo;
- participation versus observation tests whether memory works when the agent is not the direct conversational participant;
- capacity/noise scaling gives a useful engineering metric independent of answer-model quality;
- retrieval Recall@10 and efficiency/capacity metrics can be measured without relying entirely on an LLM judge.

Recommended first condition: factual 10k and 100k retrieval/capacity slices, then reflective slices.

Source: https://github.com/import-myself/Membench

### 3. HaluMem — high diagnostic value

Operation-level hallucination benchmark with three stages:

- Memory Extraction
- Memory Update
- Memory Question Answering

Provides Halu-Medium (~160k tokens/user) and Halu-Long (~1M tokens/user), around 15k memory points and 3,467 QA pairs.

Why it matters:

- directly tests whether extraction creates false memories;
- explicitly measures update correctness, hallucination, and omission;
- maps unusually well to Insomnia + Dream rather than only raw Reliquary retrieval;
- gives us failure localization instead of one end-to-end QA number.

Cost caveat: some semantic evaluation stages may require model judging. Use deterministic/structural portions first and inspect the official evaluator before committing to a full run.

Source: https://github.com/MemTensor/HaluMem

### 4. BEAM — broad but expensive

ICLR 2026 benchmark with 100 coherent conversations, 2,000 questions, and 128k/500k/1M/10M-token scales. Covers ten memory abilities:

- information extraction
- multi-hop reasoning
- knowledge update
- temporal reasoning
- abstention
- contradiction resolution
- event ordering
- instruction following
- preference following
- summarization

Why it matters:

- best public stress test for scale and breadth;
- 10M-token condition is a strong demonstration of externalized memory value;
- knowledge update/contradiction/preference/instruction tasks exercise more than simple retrieval.

Cost caveat: official answer evaluation is LLM-as-judge. Do not start with the full 2,000-question benchmark. First run a small 128k or 1M slice to measure retrieval/evidence and mechanical viability; only pay for full judging if the result is worth publishing.

Source: https://github.com/mohammadtavakoli78/BEAM

### 5. PersonaMem — Phylactery-oriented

Dynamic user-profile benchmark with more than 180 simulated user histories, up to 60 sessions each, across 15 personalization tasks.

Why it matters:

- tests evolving preferences and user state rather than project/archive recall;
- directly relevant once Phylactery is ready;
- current frontier models remain weak enough that meaningful differentiation is possible;
- selection/accuracy framing is cheaper and more standardized than open-ended semantic QA.

Not a priority for Basic Reliquary; revisit with Phylactery.

Source: https://github.com/bowen-upenn/PersonaMem

### 6. MemoryArena — Warlock/agent-platform oriented

ICML 2026 benchmark for memory in interdependent multi-session agentic tasks, with environments for web search, shopping, travel, and formal reasoning.

Why it matters:

- tests whether memory improves future actions, not just QA;
- more aligned with Warlock's broader agent-platform direction than a pure memory leaderboard;
- includes many existing memory-system baselines.

Cost/setup caveat: interactive agent runs are materially more expensive and some tasks use an LLM judge (for example GPT-4.1 in current configs). Defer until after cheaper deterministic memory benchmarks.

Source: https://github.com/ZexueHe/MemoryArena

### 7. PM-Bench — Warlock/agent-framework benchmark, not a core memory benchmark

Prospective-memory benchmark built around one deterministic seven-day simulated week with roughly 80 agent decision points. The agent must retain delayed intentions, handle cancellations/reschedules, notice triggering conditions, and execute the correct action at the correct time. Scoring is deterministic Set-F1 rather than an LLM judge.

Why it matters:

- much smaller and cheaper than the large conversational-memory suites;
- exercises whether persistent state actually changes later agent behavior;
- directly tests delayed intentions and event-triggered obligations;
- maps naturally onto a long-lived Warlock runtime with Reliquary/Phylactery support.

Classification note: treat PM-Bench primarily as an **agent-framework / persistent-agent benchmark**, not as evidence that Reliquary alone is a better memory store. Success depends on scheduling, environment/state observation, decision policy, and action execution in addition to memory. It is therefore more useful for validating Warlock as a persistent agent framework than for a pure memory leaderboard.

Source: https://github.com/genglinliu/PMBench

### 8. LifelongAgentBench — later platform benchmark

Evaluates lifelong learning across Database, Operating System, and Knowledge Graph interactive environments with automatic label verification.

Why it matters:

- tests accumulated procedural experience and transfer across tasks;
- highly relevant to a persistent Warlock agent that should improve over repeated work;
- automatic verification is attractive compared with judge-heavy QA benchmarks.

Setup is heavier than memory-only benchmarks and requires interactive Docker environments. Treat as a later Warlock benchmark, not the next Reliquary benchmark.

Source: https://github.com/caixd-220529/LifelongAgentBench

## Current order

1. MemoryAgentBench deterministic families
2. MemBench factual/capacity slices
3. HaluMem operation-level slices
4. BEAM small-scale retrieval/viability slice
5. PersonaMem when Phylactery is ready
6. MemoryArena when Warlock agent execution is ready
7. PM-Bench when Warlock's persistent agent/action loop is ready; treat it as a framework benchmark rather than a memory leaderboard
8. LifelongAgentBench when persistent procedural learning is ready

This ordering deliberately favors new information per dollar over benchmark prestige alone.
