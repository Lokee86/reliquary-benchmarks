#!/usr/bin/env python3
"""Run prepared BEAM RELs with a shared credential and durable probe receipts."""

import argparse
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import msvcrt
from pathlib import Path
import re
from statistics import median
import subprocess
from tempfile import NamedTemporaryFile
import time

from summarize import digest, lookup_tools


BATCH_SIZE = 6
TRANSIENT_HTTP = {408, 409, 500, 502, 503, 504}
TRANSIENT_ERRORS = (
    "provider request failed", "provider response exceeded", "provider stream did not complete",
    "provider stream event is invalid", "provider structured output is invalid",
    "provider response is not json",
)


class RateLimitPause(Exception):
    def __init__(self, stage, history, probes):
        super().__init__(f"HTTP 429 during {stage} on {history}")
        self.stage = stage
        self.history = history
        self.probes = probes


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    temporary = Path(handle.name)
    try:
        with handle:
            json.dump(content, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def batch_lock(path):
    with path.open("a+b") as stream:
        stream.seek(0)
        try:
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as error:
            raise RuntimeError("This BEAM batch already has an active coordinator") from error
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def attempt_errors(attempt):
    yield attempt.get("error") or ""
    for call in attempt.get("memory_calls", []):
        for step in call.get("model_requests", []):
            yield step.get("error") or ""


def rate_limited(attempt):
    return (attempt.get("provider_status") == 429
            or any(step.get("provider_status") == 429 for step in attempt.get("query_decisions", []))
            or any(step.get("provider_status") == 429 for call in attempt.get("memory_calls", [])
                   for step in call.get("model_requests", [])))


def recoverable(row):
    last = row["attempts"][-1]
    return not row.get("llm_response") and (
        last.get("provider_status") in TRANSIENT_HTTP
        or any(fragment in error.lower() for error in attempt_errors(last) for fragment in TRANSIENT_ERRORS)
    )


def verify_owner_files(plan):
    if any(digest(plan[owner]) != plan[f"{owner}_sha256"] for owner in ("rel", "phy")):
        raise RuntimeError(f"Owner files differ from the plan for {plan['history']}")


class Batch:
    def __init__(self, index, executable):
        self.root = index.parent
        self.executable = executable
        spec = read_json(index)
        self.workers = spec["workers"]
        credential_policy = spec.get("credential_policy", {})
        self.stop_on_429 = credential_policy.get("on_429") == "pause"
        self.use_codex_fallback = credential_policy.get("use_codex_fallback", True)
        self.plans = [(self.root / name, read_json(self.root / name)) for name in spec["plans"]]
        self.expected = sum(len(plan["probes"]) for _, plan in self.plans)
        if self.expected != spec["probe_count"] or self.workers not in (1, 2):
            raise ValueError("The batch probe count or worker limit differs from its plan")
        self.state_path = self.root / "state.json"
        self.state = read_json(self.state_path) if self.state_path.exists() else {
            "credential": self.plans[0][1]["credentials"][0], "retry_at": 0, "consecutive_429s": 0,
        }

    def event(self, event, **fields):
        row = {"time": datetime.now(timezone.utc).isoformat(), "event": event, **fields}
        with (self.root / "events.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(json.dumps(row, ensure_ascii=True), flush=True)

    @staticmethod
    def work(path, plan):
        model, = plan["context_models"]
        return [(probe, path.parent / "records" / model / f"{probe['id']}.json")
                for probe in plan["probes"]]

    def checkpoint(self, status, history=None):
        paths = [receipt for path, plan in self.plans for _, receipt in self.work(path, plan)]
        rows = [read_json(path) for path in paths if path.is_file()]
        self.state.update(status=status, history=history, recorded=len(rows), total=self.expected,
                          answered=sum(bool(row.get("llm_response")) for row in rows))
        write_json(self.state_path, self.state)

    def archive(self, plan, probe, receipt, kind):
        folder = self.root / "retry-attempts" / plan["history"] / probe["id"]
        folder.mkdir(parents=True, exist_ok=True)
        destination = folder / f"{len(list(folder.glob('*.json'))) + 1:02d}-{kind}.json"
        receipt.replace(destination)

    def observe(self, plan, completed, *, new_results=True):
        if self.stop_on_429:
            if not new_results:
                return
            rejected = []
            for probe, path in completed:
                row = read_json(path)
                if any(rate_limited(attempt) for attempt in row["attempts"]):
                    rejected.append(probe["id"])
                    if not row.get("llm_response"):
                        self.archive(plan, probe, path, "http-429-stop")
            if rejected:
                raise RateLimitPause("answer", plan["history"], rejected)
            return

        limited = []
        for probe, path in completed:
            row = read_json(path)
            for attempt in row["attempts"]:
                if (new_results and self.use_codex_fallback and rate_limited(attempt)
                        and attempt["credential"] == "codex-alt"
                        and "codex" in plan["credentials"] and self.state["credential"] != "codex"):
                    self.state["credential"] = "codex"
                    self.event("credential_switched", previous="codex-alt", current="codex", http=429)
            last_attempt = row["attempts"][-1]
            if (rate_limited(last_attempt)
                    and last_attempt.get("credential") == self.state["credential"]):
                limited.append((probe, path, row))
        if limited:
            self.state["consecutive_429s"] += 1
            delay = 60 * 2 ** min(5, self.state["consecutive_429s"] - 1)
            for probe, path, row in limited:
                hints = [float(match) for attempt in row["attempts"] for error in attempt_errors(attempt)
                         for match in re.findall(r"retry_after: Some\(([0-9.]+)s\)", error)]
                delay = max([delay, *hints])
                self.archive(plan, probe, path, "http-429")
            self.state["retry_at"] = time.time() + delay
            self.checkpoint("provider_backoff", plan["history"])
            self.event("provider_backoff", history=plan["history"], credential=self.state["credential"],
                       waiting_seconds=delay, probes=[probe["id"] for probe, _, _ in limited])
        elif completed and new_results:
            self.state["consecutive_429s"] = 0
            self.state["retry_at"] = 0

    def invoke(self, path, plan, eligible):
        while (remaining := self.state["retry_at"] - time.time()) > 0:
            time.sleep(min(remaining, 60))
        active = path.with_name("active-plan.json")
        credentials = plan["credentials"]
        start = credentials.index(self.state["credential"])
        selected = credentials[start:start + 1] if self.stop_on_429 else credentials[start:]
        write_json(active, {**plan, "credentials": selected,
                            "probes": [probe for probe, _ in eligible]})
        self.checkpoint("running", plan["history"])
        with (path.parent / "run.log").open("ab") as stream:
            child = subprocess.run([str(self.executable), str(active), str(self.workers)],
                                   stdout=stream, stderr=subprocess.STDOUT, check=False)
        completed = [(probe, receipt) for probe, receipt in eligible if receipt.is_file()]
        self.observe(plan, completed)
        if child.returncode:
            raise RuntimeError(f"Native runner exited {child.returncode} for {plan['history']}")
        if not completed:
            raise RuntimeError(f"Native runner made no probe receipts on {plan['history']}")
        status = "provider_backoff" if self.state["retry_at"] > time.time() else "running"
        self.checkpoint(status, plan["history"])
        self.event("batch_checkpoint", history=plan["history"], recorded=self.state["recorded"],
                   answered=self.state["answered"], total=self.expected)

    def run(self):
        for path, plan in self.plans:
            verify_owner_files(plan)
            result = subprocess.run([str(self.executable), str(path), "--check-archive"],
                                    capture_output=True, text=True, encoding="utf-8")
            if result.returncode:
                raise RuntimeError(f"Archive preflight failed for {plan['history']}. {result.stderr.strip()}")
        wave_size = self.workers if self.stop_on_429 else BATCH_SIZE
        for path, plan in self.plans:
            work = self.work(path, plan)
            existing = [(probe, receipt) for probe, receipt in work if receipt.is_file()]
            self.observe(plan, existing, new_results=False)
            while pending := [(probe, receipt) for probe, receipt in work if not receipt.is_file()]:
                self.invoke(path, plan, pending[:wave_size])
            self.event("history_recorded", history=plan["history"], probes=len(work))

        for path, plan in self.plans:
            for probe, receipt in self.work(path, plan):
                original = read_json(receipt)
                archive = self.root / "retry-attempts" / plan["history"] / probe["id"]
                if recoverable(original) and not any(archive.glob("*-transport.json")):
                    self.archive(plan, probe, receipt, "transport")
                    self.event("retrying_transport", history=plan["history"], probe=probe["id"])
                    while not receipt.is_file():
                        self.invoke(path, plan, [(probe, receipt)])

        unanswered = []
        for path, plan in self.plans:
            for probe, receipt in self.work(path, plan):
                row = read_json(receipt)
                if not row.get("llm_response"):
                    last = row.get("attempts", [{}])[-1]
                    unanswered.append({
                        "history": plan["history"],
                        "probe": probe["id"],
                        "provider_status": last.get("provider_status"),
                        "credential": last.get("credential"),
                    })
        if unanswered:
            self.checkpoint("held")
            self.event("batch_held", reason="unanswered_probes", count=len(unanswered),
                       failures=unanswered[:20])
            raise RuntimeError(
                f"Batch has {len(unanswered)} unanswered probes; see events.jsonl before judging"
            )

        self.export()
        self.checkpoint("finished")
        self.event("answer_generation_finished", recorded=self.state["recorded"],
                   answered=self.state["answered"], total=self.expected)

    def export(self):
        totals = Counter()
        actions = Counter()
        failures = Counter()
        histories = []
        packages = []
        answer_times = []
        for path, plan in self.plans:
            verify_owner_files(plan)
            answers = {}
            history_totals = Counter()
            model, = plan["context_models"]
            for probe, receipt in self.work(path, plan):
                row = read_json(receipt)
                if (row["history"], row["probe_id"], row["question"], row["answer_model"], row["context_model"]) != (
                        plan["history"], probe["id"], probe["question"], plan["answer_model"], model):
                    raise ValueError(f"Receipt differs from its plan at {receipt}")
                history_totals["probes"] += 1
                attempt = row["attempts"][-1]
                successful_calls = [call for call in attempt.get("memory_calls", []) if call.get("package")]
                if row.get("llm_response"):
                    if not successful_calls:
                        raise ValueError(f"Answer bypassed the memory tool at {receipt}")
                    history_totals["answered"] += 1
                    answer_times.append(attempt["elapsed_ms"])
                    history_totals["answers_with_source_evidence"] += any(
                        call["package"].get("evidence") for call in successful_calls
                    )
                else:
                    failures[row.get("error") or "Unknown error"] += 1
                for call in attempt.get("memory_calls", []):
                    history_totals["context_model_requests"] += len(call["model_requests"])
                    for step in call["model_requests"]:
                        tools = lookup_tools(step)
                        actions.update(tools)
                        history_totals["batched_lookup_steps"] += len(tools) > 1
                for call in successful_calls:
                    packages.append({"history": plan["history"], "probe_id": probe["id"],
                                     "question": call["question"], "elapsed_ms": call["elapsed_ms"],
                                     "package": call["package"]})
                category = answers.setdefault(probe["category"], [])
                if len(category) != probe["index"]:
                    raise ValueError(f"Probe order differs from the BEAM scorer input at {receipt}")
                category.append({"question": probe["question"], "llm_response": row.get("llm_response"),
                                 "error": row.get("error")})
            totals.update(history_totals)
            histories.append({"history": plan["history"], **history_totals})
            write_json(self.root / "answers" / str(plan["conversation_id"]) / "reliquary-answers.json", answers)
        (self.root / "context-packages.jsonl").write_text(
            "".join(json.dumps(package, ensure_ascii=False) + "\n" for package in packages), encoding="utf-8",
        )
        write_json(self.root / "summary.json", {
            **totals, "histories": histories, "failures": dict(failures),
            "lookup_requests": dict(actions), "owner_hashes_match": True,
            "median_answer_seconds": median(answer_times) / 1000 if answer_times else None,
        })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("--runner", type=Path, required=True)
    args = parser.parse_args()
    index = args.batch.resolve()
    with batch_lock(index.parent / "run.lock"):
        batch = Batch(index, args.runner.resolve())
        try:
            batch.run()
        except (OSError, RuntimeError, ValueError) as error:
            batch.checkpoint("interrupted", batch.state.get("history"))
            batch.event("interrupted", error=str(error))
            raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
