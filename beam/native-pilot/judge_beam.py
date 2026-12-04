#!/usr/bin/env python3
"""Run the published BEAM scoring functions with Luna on the Codex transport."""

import argparse
import ast
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
from queue import Empty, Queue
import re
from statistics import fmean
import subprocess
from threading import Event, Lock
import time
from types import SimpleNamespace
from typing import List, Tuple

from json_repair import repair_json
import pandas as pd
from scipy.stats import kendalltau

from run_batch import RateLimitPause, batch_lock, read_json, write_json
from summarize import digest


JUDGE_MODEL = "gpt-5.6-luna"
UPSTREAM_COMMIT = "b2da22eac88bb0874c64665f13457eb99835774a"
RESULT_FILE = "evaluation-results-reliquary-answers.json"
ABILITIES = (
    "abstention", "contradiction_resolution", "event_ordering", "information_extraction",
    "instruction_following", "knowledge_update", "multi_session_reasoning", "preference_following",
    "summarization", "temporal_reasoning",
)


def load_definitions(path, names, scope):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    definitions = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            definitions[node.name] = node
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in names:
                definitions[target.id] = node
    if definitions.keys() != set(names):
        raise RuntimeError(f"Missing upstream definitions in {path}")
    module = ast.Module(body=list(definitions.values()), type_ignores=[])
    exec(compile(module, str(path), "exec"), scope)


def load_scorer(upstream):
    scope = {"os": os, "json": json, "re": re, "pd": pd, "List": List, "Tuple": Tuple,
             "kendalltau": kendalltau, "repair_json": repair_json}
    load_definitions(upstream / "prompts.py", {"unified_llm_judge_base_prompt"}, scope)
    load_definitions(upstream / "evaluation" / "compute_metrics.py", {
        "parse_json_response", "llm_equivalence", "align_with_llm", "event_ordering_score",
        *(f"evaluate_{ability}" for ability in ABILITIES),
    }, scope)
    load_definitions(upstream / "evaluation" / "report_results.py", {"report_llms_accuracies"}, scope)
    return scope


@dataclass(frozen=True)
class Probe:
    history: int
    ability: str
    index: int
    question: str
    answer: str
    rubric: list[str]

    @property
    def slug(self):
        return f"{self.ability}-{self.index}"


def read_probes(answer_run):
    batch = read_json(answer_run / "batch.json")
    corpus = Path(batch["corpus"])
    fingerprints = {}
    probes = []
    for entry in batch["plans"]:
        plan = read_json(answer_run / entry)
        history = plan["conversation_id"]
        answers = answer_run / "answers" / str(history) / "reliquary-answers.json"
        rubrics = corpus / "probes" / f"{plan['history']}.json"
        predicted, reference = read_json(answers), read_json(rubrics)
        fingerprints.update({str(path): digest(path) for path in (answers, rubrics)})
        if set(predicted) != set(reference) or set(reference) != set(ABILITIES):
            raise ValueError(f"BEAM abilities differ for history {history}")
        for ability in ABILITIES:
            if len(reference[ability]) != len(predicted[ability]) or len(reference[ability]) != 2:
                raise ValueError(f"Missing {ability} probes for history {history}")
            for index, (answer, rubric) in enumerate(zip(predicted[ability], reference[ability])):
                if answer["question"] != rubric["question"] or not answer["llm_response"].strip():
                    raise ValueError(f"Invalid frozen answer for history {history} {ability} {index}")
                probes.append(Probe(history, ability, index, rubric["question"],
                                    answer["llm_response"], rubric["rubric"]))
    if len(probes) != batch["probe_count"] or len({(p.history, p.slug) for p in probes}) != len(probes):
        raise ValueError("The frozen answer set does not match the BEAM batch manifest")
    return probes, fingerprints


class CodexJudge:
    def __init__(self, root, executable, config, scorer, *, track_usage=False, stop_on_429=False,
                 allow_credential_fallback=True, refresh_cli=None):
        self.root = root
        self.executable = executable
        self.config = config
        self.refresh_cli = Path(refresh_cli) if refresh_cli is not None else None
        self.scorer = scorer
        self.track_usage = track_usage
        self.stop_on_429 = stop_on_429
        self.allow_credential_fallback = allow_credential_fallback
        self.pause = None
        self.lock = Lock()
        self.auth_lock = Lock()
        self.auth_generation = {}
        self.auth_refreshed_at = {}
        self.stopped = Event()
        self.route_state = root / "codex-state.json"
        self.state = read_json(self.route_state) if self.route_state.exists() else {
            "credential": "codex-alt", "retry_at": 0,
        }

    def log(self, event, **extra):
        row = {"time": datetime.now(timezone.utc).isoformat(), "event": event, **extra}
        with self.lock:
            with (self.root / "events.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(row) + "\n")
            print(json.dumps(row), flush=True)

    def credential(self):
        while not self.stopped.is_set():
            with self.lock:
                wait = self.state["retry_at"] - time.time()
                credential = self.state["credential"]
            if wait <= 0:
                return credential
            self.stopped.wait(min(wait, 60))
        if self.pause is not None:
            raise self.pause
        raise RuntimeError("Judge group stopped")

    def refresh_codex(self, credential, observed_generation):
        if self.refresh_cli is None or not self.refresh_cli.is_file():
            self.stopped.set()
            raise RuntimeError("Codex returned HTTP 401; pass --reliquary-cli to refresh and retry")
        with self.auth_lock:
            current = self.auth_generation.get(credential, 0)
            if current != observed_generation:
                return current
            if time.monotonic() - self.auth_refreshed_at.get(credential, 0) < 60:
                self.stopped.set()
                raise RuntimeError("Codex returned HTTP 401 again shortly after refresh")
            try:
                result = subprocess.run(
                    [str(self.refresh_cli), "--config", str(self.config), "config", "credential",
                     "refresh-codex", credential],
                    capture_output=True, text=True, encoding="utf-8", timeout=30, check=False,
                )
            except (OSError, subprocess.TimeoutExpired):
                self.stopped.set()
                raise RuntimeError("Reliquary could not refresh the Codex credential")
            if result.returncode:
                self.stopped.set()
                raise RuntimeError("Reliquary could not refresh the Codex credential")
            current += 1
            self.auth_generation[credential] = current
            self.auth_refreshed_at[credential] = time.monotonic()
        self.log("codex_credential_refreshed", credential=credential, generation=current)
        return current

    def rate_limit(self, credential, hint, identity):
        with self.lock:
            if credential != self.state["credential"]:
                return
            if self.stop_on_429:
                if self.pause is None:
                    self.pause = RateLimitPause("judge", identity.parent.name, [identity.stem])
                    self.stopped.set()
                return
            if credential == "codex-alt" and self.allow_credential_fallback:
                self.state.update(credential="codex", retry_at=0)
                event = "credential_switched"
                delay = 0
            else:
                delay = max(60, (hint or 0) / 1000)
                self.state["retry_at"] = max(self.state["retry_at"], time.time() + delay)
                event = "provider_backoff"
            next_credential = self.state["credential"]
            write_json(self.route_state, self.state)
        self.log(event, previous=credential, credential=next_credential, http=429, seconds=delay)

    def parse_rubric(self, content):
        try:
            return self.scorer["parse_json_response"](content)
        except ValueError:
            return json.loads(repair_json(content))


class Transport:
    def __init__(self, judge, worker):
        self.judge = judge
        self.worker = worker
        self.process = None
        self.credential = None
        self.auth_generation = None

    def close(self):
        if self.process is not None:
            if self.process.poll() is None:
                self.process.stdin.close()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.terminate()
                    self.process.wait(timeout=5)
            self.process.stdout.close()
            self.process = None
        self.credential = None
        self.auth_generation = None

    def send(self, request, credential):
        if self.process is None or self.process.poll() is not None or credential != self.credential:
            self.close()
            self.credential = credential
            self.auth_generation = self.judge.auth_generation.get(credential, 0)
            with (self.judge.root / f"transport-{self.worker}.log").open("ab") as errors:
                self.process = subprocess.Popen(
                    [str(self.judge.executable), str(self.judge.config), credential],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors,
                    encoding="utf-8", text=True, bufsize=1,
                )
        self.process.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
        self.process.stdin.flush()
        reply = self.process.stdout.readline()
        if not reply:
            raise RuntimeError(f"Codex transport {self.worker} exited during a request")
        return json.loads(reply)

    def record_usage(self, request, credential, identity, reply):
        path = self.judge.root / "judge-token-usage" / identity.with_suffix(".jsonl")
        kind = "event_alignment" if request["system"] else "rubric"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as stream:
                for usage in reply.get("usage") or [None]:
                    row = {"kind": kind, "credential": credential, "model": JUDGE_MODEL, "usage": usage}
                    stream.write(json.dumps(row) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
        except OSError:
            self.judge.stopped.set()
            raise

    def ask(self, request, identity):
        errors = []
        track = self.judge.track_usage
        auth_retried = False
        while len(errors) < 4:
            credential = self.judge.credential()
            try:
                try:
                    reply = self.send({**request, "track_usage": True} if track else request, credential)
                except (OSError, ValueError, RuntimeError):
                    if track:
                        self.record_usage(request, credential, identity, {})
                    raise
                if track:
                    self.record_usage(request, credential, identity, reply)
                if reply.get("status") == 429:
                    self.judge.rate_limit(credential, reply.get("retry_after_ms"), identity)
                    continue
                if reply.get("status") == 401:
                    if auth_retried:
                        self.judge.stopped.set()
                        raise RuntimeError("Codex still rejected the judge request after token refresh")
                    self.judge.refresh_codex(credential, self.auth_generation or 0)
                    auth_retried = True
                    self.close()
                    continue
                if reply.get("status") in (400, 403, 404):
                    self.judge.stopped.set()
                    raise RuntimeError(f"Codex rejected the judge request with HTTP {reply['status']}")
                if "error" in reply:
                    raise ValueError(reply["error"])
                content = reply["content"]
                if reply["model"] != JUDGE_MODEL:
                    raise ValueError("Codex transport selected an unexpected judge model")
                if request["system"]:
                    if not re.fullmatch(r"\s*\**(?:yes|no)\**[.!]?\s*", content, flags=re.I):
                        raise ValueError("Event alignment judge returned no binary verdict")
                elif float(self.judge.parse_rubric(content.strip())["score"]) not in (0, 0.5, 1):
                    raise ValueError("Rubric judge returned an out-of-range score")
                return {"credential": credential, "content": content, "model": reply["model"]}
            except (OSError, ValueError, TypeError, KeyError, RuntimeError) as error:
                if self.judge.stopped.is_set():
                    raise
                errors.append(str(error))
                if len(errors) < 4:
                    self.judge.log("judge_request_retry", worker=self.worker, error=str(error))
                    self.judge.stopped.wait(2 ** (len(errors) - 1))
        raise RuntimeError(f"Judge request failed after four attempts ({errors[-1]})")


class ProbeJudge:
    def __init__(self, transport, checkpoint):
        self.transport = transport
        self.checkpoint = checkpoint
        self.identity = checkpoint.relative_to(transport.judge.root / "judge-calls")
        self.calls = read_json(checkpoint) if checkpoint.exists() else []
        self.index = 0

    def invoke(self, prompt):
        if isinstance(prompt, str):
            request = {"system": "", "prompt": prompt}
        else:
            if [message["role"] for message in prompt] != ["system", "user"]:
                raise ValueError("Unexpected message shape from the BEAM scoring functions")
            request = {"system": prompt[0]["content"], "prompt": prompt[1]["content"]}
        fingerprint = hashlib.sha256(json.dumps(request, sort_keys=True).encode("utf-8")).hexdigest()
        if self.index < len(self.calls):
            reply = self.calls[self.index]
            if reply["request_sha256"] != fingerprint:
                raise RuntimeError("Saved judge reply belongs to a different prompt")
        else:
            reply = {**self.transport.ask(request, self.identity), "request_sha256": fingerprint,
                     "kind": "event_alignment" if request["system"] else "rubric"}
            self.calls.append(reply)
            write_json(self.checkpoint, self.calls)
        self.index += 1
        return SimpleNamespace(content=reply["content"])


def evaluate_all(judge, probes, workers):
    pending = Queue()
    failures = Queue()
    for probe in probes:
        if not (judge.root / "judgments" / str(probe.history) / f"{probe.slug}.json").is_file():
            pending.put(probe)
    completed = len(probes) - pending.qsize()
    counter_lock = Lock()
    judge.log("judge_started", existing=completed, total=len(probes), workers=workers,
              judge_model=JUDGE_MODEL)

    def worker(number):
        nonlocal completed
        transport = Transport(judge, number)
        try:
            while not judge.stopped.is_set():
                try:
                    probe = pending.get_nowait()
                except Empty:
                    break
                identity = Path(str(probe.history)) / f"{probe.slug}.json"
                checkpoint = judge.root / "judge-calls" / identity
                model = ProbeJudge(transport, checkpoint)
                try:
                    result = judge.scorer[f"evaluate_{probe.ability}"](
                        rubric=probe.rubric, llm_response=probe.answer, probing_question=probe.question, model=model,
                    )
                    if model.index != len(model.calls) or sum(c["kind"] == "rubric" for c in model.calls) != len(probe.rubric):
                        raise RuntimeError("Judge response count differs from the official rubric")
                    extra = ("tau_norm",) if probe.ability == "event_ordering" else ()
                    if any(not math.isfinite(result[key]) or not 0 <= result[key] <= 1
                           for key in ("llm_judge_score", *extra)):
                        raise ValueError("The published scorer produced a non-finite or out-of-range grade")
                    write_json(judge.root / "judgments" / identity, result)
                except RateLimitPause:
                    break
                except Exception as error:
                    failures.put((probe.history, probe.slug, str(error)))
                    judge.log("judge_probe_failed", history=probe.history, probe=probe.slug, error=str(error))
                    continue
                with counter_lock:
                    completed += 1
                    if completed % 10 == 0 or completed == len(probes):
                        judge.log("judge_checkpoint", completed=completed, total=len(probes))
        finally:
            transport.close()

    with ThreadPoolExecutor(max_workers=workers) as pool:
        threads = [pool.submit(worker, number) for number in range(workers)]
        for thread in threads:
            thread.result()
    if judge.pause is not None:
        raise judge.pause
    if completed != len(probes):
        raise RuntimeError(f"Judged {completed}/{len(probes)} probes. {failures.qsize()} probe errors are in the run log.")


def aggregate(judge, probes, fingerprints):
    if any(digest(path) != expected for path, expected in fingerprints.items()):
        raise RuntimeError("A frozen answer, rubric, or evaluator file changed during judging")
    results = judge.root / "official-results"
    histories = {}
    call_counts = Counter()
    for probe in probes:
        identity = Path(str(probe.history)) / f"{probe.slug}.json"
        scored = read_json(judge.root / "judgments" / identity)
        category = histories.setdefault(probe.history, {}).setdefault(probe.ability, [])
        if len(category) != probe.index:
            raise RuntimeError("Judge result order differs from the original BEAM questions")
        category.append(scored)
        call_counts.update(call["kind"] for call in read_json(judge.root / "judge-calls" / identity))
    for history, grouped in histories.items():
        write_json(results / str(history) / RESULT_FILE, grouped)
    judge.scorer["report_llms_accuracies"](str(results), [RESULT_FILE], "BEAM-100K.xlsx")
    official = pd.read_excel(results / "BEAM-100K.xlsx").iloc[0]
    abilities = {name: float(official[name]) for name in ABILITIES}
    for name, value in abilities.items():
        metric = "tau_norm" if name == "event_ordering" else "llm_judge_score"
        check = fmean(fmean(probe[metric] for probe in grouped[name]) for grouped in histories.values())
        if not math.isclose(check, value, rel_tol=1e-12, abs_tol=1e-12):
            raise RuntimeError(f"Independent aggregation did not match the official report for {name}")
    summary = {
        "judge_model": JUDGE_MODEL, "judge_provider": "Codex", "judge_reasoning_effort": "low",
        "upstream_commit": UPSTREAM_COMMIT, "histories": len(histories), "probes": len(probes),
        "judge_calls": dict(call_counts), "ability_scores": abilities,
        "beam_score_percent": 100 * fmean(abilities.values()),
    }
    write_json(judge.root / "score.json", summary)
    judge.log("judge_finished", **summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("answer_run", type=Path)
    parser.add_argument("--transport", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2, choices=(1, 2))
    args = parser.parse_args()
    answer_run = args.answer_run.resolve()
    official = answer_run / "official-judge"
    upstream = official / "upstream" / "src"
    root = official / "luna-5.6-codex"
    root.mkdir(parents=True, exist_ok=True)
    with batch_lock(root / "judge.lock"):
        probes, fingerprints = read_probes(answer_run)
        for path in (upstream / "prompts.py", *sorted((upstream / "evaluation").glob("*.py"))):
            fingerprints[str(path)] = digest(path)
        provenance = root / "input-fingerprints.json"
        if provenance.exists() and read_json(provenance) != fingerprints:
            raise RuntimeError("The checkpoint was created with different inputs")
        write_json(provenance, fingerprints)
        batch = read_json(answer_run / "batch.json")
        judge = CodexJudge(root, args.transport.resolve(), args.config.resolve(), load_scorer(upstream),
                           track_usage=batch.get("track_token_usage", False))
        evaluate_all(judge, probes, args.workers)
        aggregate(judge, probes, fingerprints)


if __name__ == "__main__":
    main()
