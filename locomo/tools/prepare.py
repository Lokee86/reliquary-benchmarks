#!/usr/bin/env python3
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def session_numbers(conversation):
    return sorted(
        int(key.split("_")[-1])
        for key in conversation
        if key.startswith("session_") and not key.endswith("_date_time")
    )


def timestamp_ns(value, offset):
    dt = datetime.strptime(value, "%I:%M %p on %d %B, %Y").replace(tzinfo=timezone.utc)
    return int(dt.timestamp() * 1_000_000_000) + offset


def caption_text(value):
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        return "; ".join(str(item).strip() for item in value if str(item).strip())
    return ""


def turn_content(date_time, turn):
    text = f"({date_time}) {turn['speaker']}: {turn['text']}"
    caption = caption_text(turn.get("blip_caption"))
    if caption:
        text += f" [shares {caption}]"
    return text


def prepare_sample(sample, output):
    sample_id = sample["sample_id"]
    conversation = sample["conversation"]
    graph_path = output / "graphs" / f"{sample_id}.jsonl"
    qa_path = output / "questions" / f"{sample_id}.jsonl"
    graph_path.parent.mkdir(parents=True, exist_ok=True)
    qa_path.parent.mkdir(parents=True, exist_ok=True)

    parent = None
    turns = 0
    with graph_path.open("w", encoding="utf-8", newline="\n") as graph:
        for session_no in session_numbers(conversation):
            date_time = conversation[f"session_{session_no}_date_time"]
            for offset, turn in enumerate(conversation[f"session_{session_no}"]):
                node_id = turn["dia_id"]
                record = {
                    "kind": "node",
                    "id": node_id,
                    "conversation_id": sample_id,
                    "parent_id": parent,
                    "role": "user" if turn["speaker"] == conversation["speaker_a"] else "assistant",
                    "timestamp_ns": timestamp_ns(date_time, offset),
                    "content": turn_content(date_time, turn),
                }
                graph.write(json.dumps(record, ensure_ascii=False) + "\n")
                parent = node_id
                turns += 1
        graph.write(json.dumps({
            "kind": "branch", "id": "main", "conversation_id": sample_id,
            "leaf_node_id": parent, "canonical": True,
        }) + "\n")

    with qa_path.open("w", encoding="utf-8", newline="\n") as questions:
        for index, qa in enumerate(sample["qa"]):
            questions.write(json.dumps({
                "id": f"{sample_id}:q{index + 1:04d}",
                "sample_id": sample_id,
                "question_index": index,
                "question": qa["question"],
                "answer": str(qa.get("answer", qa.get("adversarial_answer", ""))),
                "category": qa["category"],
                "evidence": qa.get("evidence", []),
            }, ensure_ascii=False) + "\n")
    return turns, len(sample["qa"])


def main():
    parser = argparse.ArgumentParser(description="Prepare LoCoMo for Reliquary baseline retrieval")
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    raw = args.dataset.read_bytes()
    samples = json.loads(raw.decode("utf-8"))
    totals = {"samples": len(samples), "turns": 0, "questions": 0}
    for sample in samples:
        turns, questions = prepare_sample(sample, args.output)
        totals["turns"] += turns
        totals["questions"] += questions
    metadata = {
        **totals,
        "dataset_sha256": hashlib.sha256(raw).hexdigest(),
        "format": "locomo-reliquary-v1",
    }
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(metadata))


if __name__ == "__main__":
    main()
