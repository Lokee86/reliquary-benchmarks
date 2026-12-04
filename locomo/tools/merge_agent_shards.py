#!/usr/bin/env python3
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Merge completed LoCoMo agent-runner shard JSONL files")
    parser.add_argument("output", type=Path)
    parser.add_argument("inputs", type=Path, nargs="+")
    args = parser.parse_args()

    rows = {}
    for path in args.inputs:
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            row = json.loads(line)
            row_id = row["id"]
            if row_id in rows:
                raise SystemExit(f"duplicate result id {row_id} in {path}:{line_no}")
            rows[row_id] = row

    ordered = sorted(rows.values(), key=lambda row: (row["sample_id"], row["question_index"]))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as output:
        for row in ordered:
            output.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps({"inputs": len(args.inputs), "rows": len(ordered), "output": str(args.output)}))


if __name__ == "__main__":
    main()
