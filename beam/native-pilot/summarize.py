#!/usr/bin/env python3
"""Summarize a BEAM Context model pilot from its per-probe receipts."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import median


LOOKUP_ACTIONS = {
    "search_memories", "refine_memories", "search_archive", "read", "read_echo", "traverse",
    "graph_neighbors",
}


def lookup_tools(step):
    """Read batched Context requests and the earlier single-action receipts."""
    output = step.get("output")
    if not isinstance(output, dict):
        return []
    action = output.get("action")
    if action == "look_up":
        lookups = output.get("lookups")
        if not isinstance(lookups, list):
            return []
        return [
            tool for request in lookups
            if isinstance(request, dict)
            and isinstance(tool := request.get("tool"), str)
            and tool in LOOKUP_ACTIONS
        ]
    return [action] if isinstance(action, str) and action in LOOKUP_ACTIONS else []


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    root = args.plan.parent
    models = plan["context_models"]
    probes = plan["probes"]
    packages = []
    summaries = []
    predictions = {probe["id"]: {"question": probe["question"], "answers": {}} for probe in probes}
    for model in models:
        answers = 0
        failures = Counter()
        latencies = []
        trials_with_evidence = 0
        model_requests = 0
        batched_lookup_steps = 0
        finished = 0
        actions = Counter()
        for probe in probes:
            receipt = root / "records" / model / f"{probe['id']}.json"
            if not receipt.is_file():
                continue
            result = json.loads(receipt.read_text(encoding="utf-8"))
            if (result["context_model"], result["probe_id"], result["answer_model"], result["question"]) != (
                    model, probe["id"], plan["answer_model"], probe["question"]):
                raise ValueError(f"Receipt differs from the plan at {receipt}")
            predictions[probe["id"]]["answers"][model] = {
                "answer": result.get("llm_response"), "error": result.get("error"),
            }
            finished += 1
            attempt = result["attempts"][-1]
            has_context_evidence = False
            for index, trial_attempt in enumerate(result["attempts"], 1):
                for call in trial_attempt.get("memory_calls", []):
                    package = call.get("package")
                    if package:
                        packages.append({
                            "context_model": model, "probe_id": probe["id"], "attempt": index,
                            "question": call["question"], "elapsed_ms": call["elapsed_ms"], "package": package,
                        })
                    if trial_attempt is attempt:
                        has_context_evidence |= bool(package and package["evidence"])
                        trace = call["model_requests"]
                        model_requests += len(trace)
                        for step in trace:
                            tools = lookup_tools(step)
                            actions.update(tools)
                            batched_lookup_steps += len(tools) > 1
            if result.get("llm_response"):
                if not any(call.get("package") for call in attempt.get("memory_calls", [])):
                    raise ValueError(f"Answer has no completed retrieval at {receipt}")
                answers += 1
                latencies.append(attempt["elapsed_ms"] / 1000)
                trials_with_evidence += has_context_evidence
            else:
                failures[attempt.get("error", "Unknown error")] += 1
        summaries.append({
            "context_model": model, "answers": answers, "failed": finished - answers,
            "pending": len(probes) - finished, "answers_with_evidence": trials_with_evidence,
            "context_model_requests": model_requests, "lookup_requests": dict(actions),
            "batched_lookup_steps": batched_lookup_steps,
            "median_answer_seconds": round(median(latencies), 2) if latencies else None,
            "failures": dict(failures),
        })

    ok = all(digest(plan[owner]) == plan[f"{owner}_sha256"] for owner in ("rel", "phy"))
    summary = {"history": plan["history"], "answer_model": plan["answer_model"],
               "probes_per_model": len(probes), "owner_hashes_match": ok, "models": summaries}
    (root / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (root / "answers.json").write_text(
        json.dumps(predictions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    (root / "context-packages.jsonl").write_text(
        "".join(json.dumps(package, ensure_ascii=False) + "\n" for package in packages), encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))
    if not ok:
        raise SystemExit("An owner-file hash differs from the pilot plan")


if __name__ == "__main__":
    main()
