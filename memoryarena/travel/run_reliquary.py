import argparse
import json
import os
import re
import sys
from dataclasses import asdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_MEMORYARENA = Path(r"C:\!bin\benchmarks\MemoryArena")


def main():
    args = parse_args()
    sys.path.insert(0, str(args.memoryarena_root.resolve()))

    from env.env_systems.travel_planner_env.eval import evaluate
    from reliquary_adapter import ReliquaryAdapter
    from reliquary_travel_agent import ReliquaryTravelAgent
    from submit_plan import render_plan

    task = load_task(args.fixture)
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    rel_path = output / f"task-{task['id']}.prj.rel"
    phy_path = output / f"task-{task['id']}.phy"
    submission_path = output / "submission.jsonl"
    trace_path = output / "trace.json"

    if rel_path.exists() or phy_path.exists():
        raise SystemExit("output REL/PHY already exist; use a fresh output directory")

    api_key, base_url = resolve_agent_endpoint(args)
    agent = ReliquaryTravelAgent(
        model_name=args.model,
        max_steps=args.max_steps,
        api_key=api_key,
        base_url=base_url,
    )
    traces = []
    persons = []

    with ReliquaryAdapter() as memory:
        init = memory.initialize(args.reliquary_config, rel_path, phy_path)
        persist_base(memory, task, render_plan, args.quiescence_timeout)

        for round_idx, raw_query in enumerate(task["questions"], start=1):
            name = traveller_name(raw_query)
            session_id = f"task-{task['id']}-round-{round_idx}-{name.lower()}"
            memory.open_session(session_id)
            result = agent.run_person(raw_query, name, session_id, memory)
            if not result.success or result.structured_plan is None:
                memory.finalize_explicit(session_id)
                raise RuntimeError(
                    f"{name} failed after {result.total_steps} steps: {result.error_message}"
                )
            memory.finalize_explicit(session_id)
            status = memory.wait_quiescent(timeout=args.quiescence_timeout)
            memory.close_session(session_id)
            persons.append(
                {
                    "person_idx": round_idx,
                    "name": name,
                    "query": raw_query,
                    "plan": result.structured_plan,
                }
            )
            traces.append(
                {
                    "person_idx": round_idx,
                    "name": name,
                    "query": raw_query,
                    "final_plan": result.final_plan,
                    "structured_plan": result.structured_plan,
                    "steps": [asdict(step) for step in result.scratchpad],
                    "background_status": status,
                }
            )
            print(f"[{round_idx}/{len(task['questions'])}] {name}: {result.total_steps} steps")

        init["finalBackgroundStatus"] = memory.background_status()

    submission = {"id": task["id"], "persons": persons}
    submission_path.write_text(json.dumps(submission, ensure_ascii=False) + "\n", encoding="utf-8")
    trace_path.write_text(
        json.dumps(
            {
                "metadata": {
                    "model": args.model,
                    "reliquary": init,
                    "task_id": task["id"],
                    "forced_plan_tool": True,
                    "pre_inference_memory_injection": False,
                },
                "travellers": traces,
                "usage": agent.get_usage_stats(),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    metrics = evaluate(
        submission_path=str(submission_path),
        model_name=args.model,
        memory_system="reliquary-native",
    )
    print(json.dumps(metrics, indent=2))


def persist_base(memory, task, render_plan, timeout):
    base = task["base_person"]
    session_id = f"task-{task['id']}-base-{base['name'].lower()}"
    memory.open_session(session_id)
    memory.append_message(session_id, "user", base["query"])
    days = [normalize_day(day) for day in base["daily_plans"]]
    memory.append_message(session_id, "assistant", render_plan(base["name"], days))
    memory.finalize_explicit(session_id)
    memory.wait_quiescent(timeout=timeout)
    memory.close_session(session_id)


def normalize_day(day):
    result = dict(day)
    result["day"] = result.pop("days", result.get("day"))
    return result


def traveller_name(query):
    match = re.match(r"I am (\w+)\.", query)
    if not match:
        raise ValueError(f"cannot determine traveller name from query: {query[:80]}")
    return match.group(1)


def load_task(path):
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_agent_endpoint(args):
    openrouter_key = os.environ.get("OPENROUTER_API_KEY")
    api_key = openrouter_key or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise SystemExit("set OPENROUTER_API_KEY or OPENAI_API_KEY for the planning agent")
    base_url = args.agent_base_url or os.environ.get("OPENAI_API_BASE")
    if base_url is None and openrouter_key:
        base_url = "https://openrouter.ai/api/v1"
    return api_key, base_url


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", type=Path, default=HERE / "travel_task_1.json")
    parser.add_argument(
        "--memoryarena-root",
        type=Path,
        default=Path(os.environ.get("MEMORYARENA_ROOT", DEFAULT_MEMORYARENA)),
    )
    parser.add_argument("--reliquary-config", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--model", default="openai/gpt-5-mini")
    parser.add_argument("--agent-base-url")
    parser.add_argument("--max-steps", type=int, default=30)
    parser.add_argument("--quiescence-timeout", type=float, default=300.0)
    return parser.parse_args()


if __name__ == "__main__":
    main()
