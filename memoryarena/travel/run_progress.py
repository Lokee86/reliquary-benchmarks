import json
from pathlib import Path

from submit_plan import parse_rendered_plan


def new_progress(task_id, model):
    return {
        "task_id": task_id,
        "model": model,
        "base_completed": False,
        "completed": [],
        "current": None,
        "resumed_from_rel": False,
    }


def load_progress(path, task_id, model):
    if not path.exists():
        return new_progress(task_id, model)
    progress = json.loads(path.read_text(encoding="utf-8"))
    if progress.get("task_id") != task_id or progress.get("model") != model:
        raise RuntimeError("benchmark progress does not match task/model")
    return progress


def save_progress(path, progress):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(progress, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    temporary.replace(path)


def conversation_map(init):
    return {
        item["conversationId"]: item for item in init.get("conversations", [])
    }


def only_leaf(summary):
    leaves = summary.get("leafNodeIds", [])
    if len(leaves) != 1:
        raise RuntimeError(
            f"benchmark session {summary.get('conversationId')} has {len(leaves)} leaves"
        )
    return leaves[0]


def recover_travellers(memory, init, task, model, traveller_name, timeout):
    conversations = conversation_map(init)
    recovered = new_progress(task["id"], model)
    recovered["resumed_from_rel"] = True
    recovered["base_completed"] = False

    for round_idx, query in enumerate(task["questions"], start=1):
        name = traveller_name(query)
        session_id = f"task-{task['id']}-round-{round_idx}-{name.lower()}"
        summary = conversations.get(session_id)
        if summary is None:
            break
        leaf = only_leaf(summary)
        memory.open_session(session_id, resume_from=leaf)
        transcript = memory.transcript(session_id)
        turns = transcript["turns"]
        memory.close_session(session_id)
        if len(turns) < 2:
            recovered["current"] = {
                "round_idx": round_idx,
                "name": name,
                "session_id": session_id,
                "leaf": leaf,
                "state": "started",
            }
            break
        final_turn = turns[-1]
        days = parse_rendered_plan(name, final_turn["content"])
        memory.open_session(session_id, resume_from=leaf)
        memory.finalize_explicit(session_id)
        status = memory.wait_quiescent(timeout=timeout)
        memory.close_session(session_id)
        recovered["completed"].append(
            {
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
                    "background_status": status,
                    "recovered_from_rel": True,
                    "assistant_message_id": final_turn["messageId"],
                },
            }
        )
    return recovered
