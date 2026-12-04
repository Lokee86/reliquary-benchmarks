#!/usr/bin/env python3
import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from nous_client import complete

DEFAULT_ENDPOINT = "https://inference-api.nousresearch.com/v1/chat/completions"
SYSTEM = """Answer the question using only the supplied retrieved conversation evidence.
Return only the concise answer, with no explanation. Preserve names, dates, quantities, and lists when relevant.
If the evidence does not contain enough information to answer, say exactly: No information available."""


def dossier(row):
    seen = set()
    lines = []
    for hit in row["hits"]:
        for turn in hit["turns"]:
            if turn["node_id"] in seen:
                continue
            seen.add(turn["node_id"])
            lines.append(f"[{turn['node_id']}] {turn['content']}")
    return "QUESTION:\n" + row["question"] + "\n\nRETRIEVED CONVERSATION EVIDENCE:\n" + "\n".join(lines)


def answer_one(row, args, api_key):
    prediction = complete(args.endpoint, api_key, args.model, SYSTEM, dossier(row), args.timeout, args.retries)
    return {**row, "prediction": prediction, "answer_model": args.model}


def main():
    parser = argparse.ArgumentParser(description="Answer retrieved LoCoMo questions with Ox Alpha")
    parser.add_argument("input", type=Path, help="retrieval JSONL file or directory")
    parser.add_argument("output", type=Path)
    parser.add_argument("--model", default="stealth/ox-alpha")
    parser.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--retries", type=int, default=3)
    args = parser.parse_args()
    api_key = os.environ.get("NOUS_API_KEY")
    if not api_key:
        raise SystemExit("NOUS_API_KEY is not set")
    files = sorted(args.input.glob("*.jsonl")) if args.input.is_dir() else [args.input]
    rows = []
    for path in files:
        with path.open(encoding="utf-8") as handle:
            rows.extend(json.loads(line) for line in handle if line.strip())
    if args.limit is not None:
        rows = rows[:args.limit]
    answers = [None] * len(rows)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = {pool.submit(answer_one, row, args, api_key): index for index, row in enumerate(rows)}
        for future in as_completed(pending):
            index = pending[future]
            answers[index] = future.result()
            print(f"answered {sum(item is not None for item in answers)}/{len(answers)}", flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        for row in answers:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
