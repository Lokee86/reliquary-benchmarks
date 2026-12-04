import argparse
import json
import os
import re
import sys
from pathlib import Path

from run_progress import load_progress, recover_travellers, save_progress
from run_trace import result_entry, write_trace

HERE = Path(__file__).resolve().parent
DEFAULT_MEMORYARENA = Path(r"C:\!bin\benchmarks\MemoryArena")


def main():
    args = parse_args()
    sys.path.insert(0, str(args.memoryarena_root.resolve()))

    from env.env_systems.travel_planner_env.eval import evaluate
    from reliquary_adapter import ReliquaryAdapter
    from reliquary_travel_agent import ReliquaryTravelAgent
    from submit_plan import parse_rendered_plan, render_plan

    task = load_task(args.fixture)
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    rel_path = output / f"task-{task['id']}.prj.rel"
    phy_path = output / f"task-{task['id']}.phy"
    progress_path = output / "progress.json"
    submission_path = output / "submission.jsonl"
    trace_path = output / "trace.json"
    progress = load_progress(progress_path, task["id"], args.model)
    agent = ReliquaryTravelAgent(model_name=args.model, max_steps=args.max_steps)

    with ReliquaryAdapter() as memory:
        init = memory.initialize(args.reliquary_config, rel_path, phy_path)
        if init.get("resumed") and not progress_path.exists():
            progress = recover_travellers(
                memory,
                init,
                task,
                args.model,
                traveller_name,
                args.quiescence_timeout,
            )
            save_progress(progress_path, progress)
        ensure_base(memory, task, render_plan, progress, progress_path, init, args)
        run_travellers(
            memory,
            task,
            agent,
            progress,
            progress_path,
            init,
            args,
            parse_rendered_plan,
        )
        init["finalBackgroundStatus"] = memory.background_status()

    persons = [entry["person"] for entry in progress["completed"]]
    submission = {"id": task["id"], "persons": persons}
    submission_path.write_text(
        json.dumps(submission, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    write_trace(trace_path, args, init, progress, agent, task["id"])
    metrics = evaluate(
        submission_path=str(submission_path),
        model_name=args.model,
        memory_system="reliquary-native",
    )
    print(json.dumps(metrics, indent=2))


def ensure_base(memory, task, render_plan, progress, progress_path, init, args):
    if progress["base_completed"]:
        return
    base = task["base_person"]
    session_id = f"task-{task['id']}-base-{base['name'].lower()}"
    summary = summaries(init).get(session_id)
    if summary:
        leaf = only_leaf(summary)
        memory.open_session(session_id, resume_from=leaf)
        if summary["turnCount"] < 2:
            days = [normalize_day(day) for day in base["daily_plans"]]
            memory.append_message(session_id, "assistant", render_plan(base["name"], days))
    else:
        memory.open_session(session_id)
        memory.append_message(session_id, "user", base["query"])
        days = [normalize_day(day) for day in base["daily_plans"]]
        memory.append_message(session_id, "assistant", render_plan(base["name"], days))
    memory.finalize_explicit(session_id)
    memory.wait_quiescent(timeout=args.quiescence_timeout)
    memory.close_session(session_id)
    progress["base_completed"] = True
    save_progress(progress_path, progress)


def run_travellers(
    memory, task, agent, progress, progress_path, init, args, parse_rendered_plan
):
    completed = {entry["person"]["person_idx"] for entry in progress["completed"]}
    known = summaries(init)
    for round_idx, query in enumerate(task["questions"], start=1):
        if round_idx in completed:
            continue
        name = traveller_name(query)
        session_id = f"task-{task['id']}-round-{round_idx}-{name.lower()}"
        current = progress.get("current")
        if current and current.get("round_idx") == round_idx and current.get("state") == "submitted":
            finish_submitted(memory, progress, progress_path, args, session_open=False, skip_quiescence=(round_idx == len(task["questions"])))
            completed.add(round_idx)
            continue

        summary = known.get(session_id)
        if (
            current
            and current.get("round_idx") == round_idx
            and current.get("state") == "started"
            and summary
            and summary.get("turnCount", 0) >= 2
        ):
            recover_submitted_current(
                memory,
                progress,
                progress_path,
                args,
                summary,
                round_idx,
                name,
                query,
                parse_rendered_plan,
                skip_quiescence=(round_idx == len(task["questions"])),
            )
            completed.add(round_idx)
            continue
        resume_leaf = None
        if current and current.get("round_idx") == round_idx:
            resume_leaf = current.get("leaf")
        if resume_leaf is None and summary:
            resume_leaf = only_leaf(summary)
        memory.open_session(session_id, resume_from=resume_leaf)
        persist_user = resume_leaf is None
        progress["current"] = {
            "round_idx": round_idx,
            "name": name,
            "session_id": session_id,
            "leaf": resume_leaf,
            "state": "started",
        }
        save_progress(progress_path, progress)
        result = agent.run_person(
            query, name, session_id, memory, persist_user=persist_user
        )
        if not result.success or result.structured_plan is None:
            raise RuntimeError(
                f"{name} failed after {result.total_steps} steps: {result.error_message}"
            )
        transcript = memory.transcript(session_id)
        entry = result_entry(round_idx, name, query, result)
        progress["current"] = {
            "round_idx": round_idx,
            "name": name,
            "session_id": session_id,
            "leaf": transcript["leafMessageId"],
            "state": "submitted",
            "entry": entry,
        }
        save_progress(progress_path, progress)
        finish_submitted(memory, progress, progress_path, args, session_open=True, skip_quiescence=(round_idx == len(task["questions"])))
        completed.add(round_idx)
        print(f"[{round_idx}/{len(task['questions'])}] {name}: {result.total_steps} steps")


def recover_submitted_current(
    memory,
    progress,
    progress_path,
    args,
    summary,
    round_idx,
    name,
    query,
    parse_rendered_plan,
    skip_quiescence=False,
):
    session_id = progress["current"]["session_id"]
    leaf = only_leaf(summary)
    memory.open_session(session_id, resume_from=leaf)
    transcript = memory.transcript(session_id)
    final_turn = transcript["turns"][-1]
    days = parse_rendered_plan(name, final_turn["content"])
    progress["current"] = {
        "round_idx": round_idx,
        "name": name,
        "session_id": session_id,
        "leaf": leaf,
        "state": "submitted",
        "entry": {
            "person": {
                "person_idx": round_idx,
                "name": name,
                "query": query,
                "plan": days,
            },
            "trace": {
                "person_idx": round_idx,
                "name": name,
                "query": query,
                "final_plan": final_turn["content"],
                "structured_plan": days,
                "steps": [],
                "background_status": None,
                "recovered_from_rel": True,
                "assistant_message_id": final_turn["messageId"],
            },
        },
    }
    save_progress(progress_path, progress)
    finish_submitted(memory, progress, progress_path, args, session_open=True, skip_quiescence=skip_quiescence)


def finish_submitted(memory, progress, progress_path, args, session_open, skip_quiescence=False):
    current = progress["current"]
    session_id = current["session_id"]
    if not session_open:
        memory.open_session(session_id, resume_from=current["leaf"])
    if skip_quiescence:
        status = {
            "skipped": True,
            "reason": "final traveller submitted; evaluate immediately",
        }
        memory.close_session(session_id)
    else:
        memory.finalize_explicit(session_id)
        status = memory.wait_quiescent(timeout=args.quiescence_timeout)
        memory.close_session(session_id)
    entry = current["entry"]
    entry["trace"]["background_status"] = status
    progress["completed"].append(entry)
    progress["current"] = None
    save_progress(progress_path, progress)


def summaries(init):
    return {item["conversationId"]: item for item in init.get("conversations", [])}


def only_leaf(summary):
    leaves = summary.get("leafNodeIds", [])
    if len(leaves) != 1:
        raise RuntimeError(f"benchmark session has {len(leaves)} leaves")
    return leaves[0]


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
    parser.add_argument("--max-steps", type=int, default=30)
    parser.add_argument("--quiescence-timeout", type=float, default=300.0)
    return parser.parse_args()


if __name__ == "__main__":
    main()
