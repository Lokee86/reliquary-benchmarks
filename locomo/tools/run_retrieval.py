#!/usr/bin/env python3
import argparse
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
BENCHMARKS = HERE.parent
WORKSPACE = BENCHMARKS.parent
RELIQUARY = WORKSPACE / "continuity-memory-v2"
READER = HERE / "reader"
EXE = ".exe" if os.name == "nt" else ""


def run(command, cwd=None):
    print("+", " ".join(map(str, command)), flush=True)
    subprocess.run([str(item) for item in command], cwd=cwd, check=True)


def main():
    parser = argparse.ArgumentParser(description="Run LoCoMo through ordinary Reliquary retrieval")
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--work", type=Path, default=HERE / "work")
    parser.add_argument("--config", type=Path, default=RELIQUARY / "reliquary.cfg")
    parser.add_argument("--sample", action="append", help="sample id; repeat to restrict the run")
    parser.add_argument("--workers", type=int, default=3, help="parallel conversation readers")
    args = parser.parse_args()
    prepared = args.work / "prepared"
    cvas = args.work / "cvas"
    retrieval = args.work / "retrieval"
    cvas.mkdir(parents=True, exist_ok=True)
    retrieval.mkdir(parents=True, exist_ok=True)

    run(["python", HERE / "tools" / "prepare.py", args.dataset, prepared])
    run(["cargo", "build", "--quiet", "--manifest-path", READER / "Cargo.toml"])
    run(["cargo", "build", "--quiet", "--manifest-path", RELIQUARY / "cli" / "Cargo.toml"], cwd=RELIQUARY)
    metadata = json.loads((prepared / "metadata.json").read_text(encoding="utf-8"))
    graphs = sorted((prepared / "graphs").glob("*.jsonl"))
    if args.sample:
        allowed = set(args.sample)
        graphs = [path for path in graphs if path.stem in allowed]
    print(f"prepared {metadata['questions']} questions; running {len(graphs)} conversation(s)")

    cli = RELIQUARY / "cli" / "target" / "debug" / f"reliquary{EXE}"
    reader = READER / "target" / "debug" / f"reliquary-locomo-reader{EXE}"
    samples = []
    for graph in graphs:
        sample_id = graph.stem
        cva = cvas / f"{sample_id}.cva"
        if cva.exists():
            cva.unlink()
        run([
            cli, "--config", args.config, "import", "graph-jsonl", graph, cva,
            "--turns", "8", "--overlap", "2",
        ])
        samples.append((sample_id, cva))

    def retrieve(item):
        sample_id, cva = item
        run([
            reader, "--config", args.config, "--cva", cva,
            "--questions", prepared / "questions" / f"{sample_id}.jsonl",
            "--output", retrieval / f"{sample_id}.jsonl",
        ])
        return sample_id

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {pool.submit(retrieve, item): item[0] for item in samples}
        for future in as_completed(futures):
            sample_id = future.result()
            print(f"completed {sample_id}", flush=True)
    print(f"retrieval output: {retrieval}")


if __name__ == "__main__":
    main()
