#!/usr/bin/env python3
"""Run a frozen BEAM batch and account for the answer and official judge tokens."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from judge_beam import CodexJudge, Probe, aggregate, evaluate_all, load_scorer, read_probes
from run_batch import Batch, RateLimitPause, batch_lock, read_json, recoverable, verify_owner_files, write_json
from summarize import digest


def totals(paths):
    result = dict(input_tokens=0, output_tokens=0, provider_usage_receipts=0,
                  requests_without_full_usage=0, http_rejected_requests=0)
    for path in paths:
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                if not line.endswith("\n"):
                    break  # A live worker may still be writing this receipt.
                usage = json.loads(line)["usage"] or {}
                for key in ("input_tokens", "output_tokens"):
                    result[key] += usage.get(key) or 0
                if usage.get("input_tokens") is not None and usage.get("output_tokens") is not None:
                    result["provider_usage_receipts"] += 1
                elif usage.get("http_error_status") is None:
                    result["requests_without_full_usage"] += 1
                if usage.get("http_error_status") is not None:
                    result["http_rejected_requests"] += 1
    return result


def token_totals(root, judge_root):
    return {
        "answer": totals(root.glob("*/answer-token-usage/*/*.jsonl")),
        "judge": totals((judge_root / "judge-token-usage").glob("*/*.jsonl")),
    }


def token_usage_by_phase(root, judge_root):
    preflight_path = root / "usage-preflight.json"
    preflight_totals = read_json(preflight_path) if preflight_path.exists() else None
    combined = token_totals(root, judge_root)
    preflight_totals = preflight_totals or combined
    run_totals = {
        role: {key: total - preflight_totals[role][key] for key, total in counts.items()}
        for role, counts in combined.items()
    }
    if any(value < 0 for counts in run_totals.values() for value in counts.values()):
        raise RuntimeError("Provider token receipts are missing from the measured run")
    return {"preflight": preflight_totals, "run": run_totals}


def preflight(batch, judge, corpus):
    path, plan = batch.plans[0]
    verify_owner_files(plan)
    work = [(probe, receipt) for probe, receipt in batch.work(path, plan)
            if probe["id"] in ("event_ordering-0", "knowledge_update-0")]
    if len(work) != 2:
        raise ValueError("The token preflight requires the first event ordering and knowledge update probes")
    rubrics = read_json(corpus / "probes" / f"{plan['history']}.json")
    for probe, receipt in work:
        if receipt.exists() and recoverable(read_json(receipt)):
            batch.archive(plan, probe, receipt, "preflight-transport")
    while pending := [(probe, receipt) for probe, receipt in work if not receipt.exists()]:
        batch.invoke(path, plan, pending)

    probes = []
    for probe, receipt in work:
        row = read_json(receipt)
        if not row.get("llm_response"):
            raise RuntimeError(f"Token preflight answer failed for {probe['id']}. {row.get('error')}")
        ledger = path.parent / "answer-token-usage" / row["context_model"] / f"{probe['id']}.jsonl"
        if totals([ledger])["provider_usage_receipts"] < 2:
            raise RuntimeError(f"Token preflight did not see both answer turns for {probe['id']}")
        ability, index = probe["category"], probe["index"]
        reference = rubrics[ability][index]
        if row["question"] != reference["question"]:
            raise RuntimeError(f"Token preflight question differs from its rubric for {probe['id']}")
        probes.append(Probe(plan["conversation_id"], ability, index, row["question"],
                            row["llm_response"], reference["rubric"]))
    evaluate_all(judge, probes, batch.workers)
    for probe in probes:
        identity = Path(str(probe.history)) / probe.slug
        calls = read_json(judge.root / "judge-calls" / identity.with_suffix(".json"))
        ledger = judge.root / "judge-token-usage" / identity.with_suffix(".jsonl")
        if totals([ledger])["provider_usage_receipts"] < len(calls):
            raise RuntimeError(f"Token preflight lacked provider usage for judge {probe.slug}")
    write_json(batch.root / "usage-preflight.json", token_totals(batch.root, judge.root))
    batch.event("usage_preflight_passed", probes=[probe.slug for probe in probes])


def run(root, batch, judge, upstream):
    if not (root / "usage-preflight.json").exists():
        preflight(batch, judge, Path(read_json(root / "batch.json")["corpus"]))
    batch.run()
    for path, plan in batch.plans:
        for probe, receipt in batch.work(path, plan):
            row = read_json(receipt)
            if row.get("llm_response"):
                continue
            attempt = row["attempts"][-1]
            if attempt.get("provider_status") in (401, 403, 404):
                raise RuntimeError(f"Provider rejected {plan['history']} {probe['id']}. {row['error']}")
            if "Failed to persist answer token receipt" in (row.get("error") or ""):
                raise RuntimeError(f"Token receipt failed at {receipt}. {row['error']}")
            batch.archive(plan, probe, receipt, "missing-answer")
            batch.event("retrying_missing_answer", history=plan["history"], probe=probe["id"],
                        error=row.get("error"))
            while not receipt.exists():
                batch.invoke(path, plan, [(probe, receipt)])
    if batch.state["status"] != "finished":
        batch.export()
        batch.checkpoint("finished")
    probes, fingerprints = read_probes(root)
    for path in (upstream / "prompts.py", *sorted((upstream / "evaluation").glob("*.py"))):
        fingerprints[str(path)] = digest(path)
    provenance = judge.root / "input-fingerprints.json"
    if provenance.exists() and read_json(provenance) != fingerprints:
        raise RuntimeError("The judge checkpoint was created with different inputs")
    write_json(provenance, fingerprints)
    if batch.state["credential"] == "codex" and judge.state["credential"] == "codex-alt":
        judge.state.update(credential="codex", retry_at=batch.state["retry_at"])
        write_json(judge.route_state, judge.state)
        judge.log("using_answer_stage_route", credential="codex")
    evaluate_all(judge, probes, batch.workers)
    aggregate(judge, probes, fingerprints)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--reliquary-cli", type=Path,
                        help="Reliquary CLI used to refresh Codex OAuth after HTTP 401")
    args = parser.parse_args()
    root = args.run.resolve(strict=True)
    official = root / "official-judge"
    upstream, judge_root = official / "upstream" / "src", official / "luna-5.6-codex"
    if args.status:
        print(json.dumps(token_usage_by_phase(root, judge_root)))
        return
    spec = read_json(root / "batch.json")
    judge_root.mkdir(parents=True, exist_ok=True)
    with batch_lock(root / "run.lock"), batch_lock(judge_root / "judge.lock"):
        batch = Batch(root / "batch.json", root / "bin" / "beam-context-pilot.exe")
        if len(batch.plans) != 20 or batch.expected != 400 or not spec["track_token_usage"]:
            raise ValueError("The measured run must contain the complete 400-probe BEAM 100k batch")
        for _, plan in batch.plans:
            if not plan["track_answer_tokens"]:
                raise ValueError(f"Missing answer token tracking for {plan['history']}")
        if batch.stop_on_429 and batch.state.get("pause_reason") == "http_429":
            raise RuntimeError("The batch is paused after HTTP 429 and requires an explicit resume")
        judge = CodexJudge(judge_root, root / "bin" / "beam-judge-transport.exe",
                           Path(batch.plans[0][1]["config"]), load_scorer(upstream), track_usage=True,
                           stop_on_429=batch.stop_on_429,
                           allow_credential_fallback=batch.use_codex_fallback,
                           refresh_cli=args.reliquary_cli)
        if batch.stop_on_429 and batch.state["credential"] != judge.state["credential"]:
            raise RuntimeError("Answer and judge credentials must match for a stop-on-429 run")
        try:
            run(root, batch, judge, upstream)
        except RateLimitPause as pause:
            batch.state.update(pause_reason="http_429", paused_stage=pause.stage,
                               paused_at_utc=datetime.now(timezone.utc).isoformat())
            batch.checkpoint("paused", pause.history if pause.stage == "answer" else None)
            batch.event("paused_on_http_429", credential=batch.state["credential"],
                        stage=pause.stage, history=pause.history, probes=pause.probes, http=429,
                        answered=batch.state["answered"], total=batch.expected)
        finally:
            write_json(root / "token-usage.json", token_usage_by_phase(root, judge_root))


if __name__ == "__main__":
    main()
