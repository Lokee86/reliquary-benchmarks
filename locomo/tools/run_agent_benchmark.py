#!/usr/bin/env python3
import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parent
WORKSPACE = REPO.parent
DEFAULT_CONFIG = WORKSPACE / "continuity-memory-v2" / "reliquary.cfg"
DEFAULT_WORK = HERE / "work"
DEFAULT_OUTPUT = DEFAULT_WORK / "agentic-ox-ds4-1024f32-v3"
EXE = HERE / "agent-runner" / "target" / "release" / "reliquary-locomo-agent.exe"


def samples(work: Path):
    questions = work / "prepared" / "questions"
    cvas = work / "cvas"
    for qpath in sorted(questions.glob("*.jsonl")):
        cva = cvas / f"{qpath.stem}.cva"
        if not cva.exists():
            raise FileNotFoundError(cva)
        yield qpath.stem, qpath, cva


def question_ids(path: Path):
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line)["id"] for line in handle if line.strip()]


def completed_ids(path: Path):
    if not path.exists():
        return set()
    completed = set()
    with path.open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as error:
                raise RuntimeError(f"invalid JSONL at {path}:{line_no}: {error}") from error
            qid = row["id"]
            if qid in completed:
                raise RuntimeError(f"duplicate completed result id {qid} in {path}")
            completed.add(qid)
    return completed


def task_command(config, sample_id, qpath, cva, output_root, shard_index, shard_count):
    output = output_root / sample_id / f"shard-{shard_index:02d}-of-{shard_count:02d}.jsonl"
    return output, [
        str(EXE), "--config", str(config), "--cva", str(cva),
        "--questions", str(qpath), "--output", str(output),
        "--shard-count", str(shard_count), "--shard-index", str(shard_index),
    ]


def run_task(task):
    sample_id, shard_index, output, command = task
    result = subprocess.run(command, cwd=REPO, text=True, capture_output=True)
    log = output.with_suffix(output.suffix + ".run.log")
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as handle:
        handle.write(result.stdout)
        handle.write(result.stderr)
        handle.write(f"\n[exit={result.returncode}]\n")
    return sample_id, shard_index, output, result.returncode, result.stderr[-1200:]


def pending_tasks(args):
    pending = []
    missing_questions = 0
    for sample_id, qpath, cva in samples(args.work):
        ids = question_ids(qpath)
        for shard_index in range(args.shards):
            output, command = task_command(
                args.config, sample_id, qpath, cva, args.output, shard_index, args.shards
            )
            expected = {qid for index, qid in enumerate(ids) if index % args.shards == shard_index}
            missing = expected - completed_ids(output)
            if missing:
                pending.append((sample_id, shard_index, output, command))
                missing_questions += len(missing)
    return pending, missing_questions


def main():
    parser = argparse.ArgumentParser(description="Run incomplete agentic LoCoMo shards with bounded concurrency")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--work", type=Path, default=DEFAULT_WORK)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--shards", type=int, default=20)
    parser.add_argument("--workers", type=int, default=32)
    parser.add_argument("--retry-waves", type=int, default=4)
    args = parser.parse_args()
    if args.shards < 1 or args.workers < 1:
        raise SystemExit("--shards and --workers must be positive")
    if not EXE.exists():
        raise SystemExit(f"missing release runner: {EXE}")

    pending, missing_questions = pending_tasks(args)
    print(
        f"pending_shards={len(pending)} missing_questions={missing_questions} "
        f"workers={args.workers} shards_per_conversation={args.shards}",
        flush=True,
    )

    for wave in range(args.retry_waves + 1):
        if not pending:
            break
        failed = []
        print(f"wave={wave + 1} pending_shards={len(pending)}", flush=True)
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(run_task, task): task for task in pending}
            done = 0
            for future in as_completed(futures):
                sample_id, shard_index, output, code, tail = future.result()
                done += 1
                if code != 0:
                    failed.append(futures[future])
                status = "retry" if code != 0 else "ok"
                print(f"{done}/{len(pending)} {sample_id} shard={shard_index:02d} {status}", flush=True)
                if code != 0 and tail:
                    print(tail.replace("\n", " ")[-500:], flush=True)
        pending = failed

    if pending:
        print(f"FAILED_SHARDS={len(pending)}", file=sys.stderr, flush=True)
        for sample_id, shard_index, output, _ in pending:
            print(f"{sample_id} shard={shard_index:02d} output={output}", file=sys.stderr)
        raise SystemExit(1)
    print("ALL_SHARDS_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
