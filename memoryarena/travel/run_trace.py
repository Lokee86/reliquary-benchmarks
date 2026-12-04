import json
from dataclasses import asdict


def result_entry(round_idx, name, query, result):
    return {
        "person": {
            "person_idx": round_idx,
            "name": name,
            "query": query,
            "plan": result.structured_plan,
        },
        "trace": {
            "person_idx": round_idx,
            "name": name,
            "query": query,
            "final_plan": result.final_plan,
            "structured_plan": result.structured_plan,
            "context_search": result.context_search,
            "steps": [asdict(step) for step in result.scratchpad],
            "background_status": None,
        },
    }


def write_trace(path, args, init, progress, agent, task_id):
    traces = [entry["trace"] for entry in progress["completed"]]
    payload = {
        "metadata": {
            "model": args.model,
            "reliquary": init,
            "task_id": task_id,
            "forced_plan_tool": True,
            "execute_preflight": False,
            "context_task_separation": True,
            "context_agent": True,
            "bounded_query_agent": True,
            "batched_query_assessor": True,
            "software_owned_retrieval_progression": True,
            "task_agent_memory_tools": False,
            "phase_gated_context_search": False,
            "same_context_handoff": False,
            "retrieval_workers": False,
            "search_reopen_enabled": False,
            "pre_inference_memory_injection": False,
            "reasoning_effort": "medium",
            "resumed": progress.get("resumed_from_rel", False),
        },
        "travellers": traces,
        "usage": agent.get_usage_stats(),
    }
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
