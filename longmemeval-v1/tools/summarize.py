from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
summary_path = ROOT / "artifacts" / "runs" / "longmemeval-agent-nous-deepseek-v4-flash-0731-full" / "final-cap50" / "final-summary.json"
summary = json.loads(summary_path.read_text(encoding="utf-8"))

print("LongMemEval V1 — Continuity agent-tool run")
for key in (
    "cases", "completed_answers", "mechanical_failures", "semantic_correct",
    "semantic_incorrect", "end_to_end_accuracy", "answered_semantic_accuracy",
):
    if key in summary:
        print(f"{key}: {summary[key]}")

retrieval = summary.get("retrieval", {})
for key, value in retrieval.items():
    print(f"retrieval.{key}: {value}")

grading = summary.get("grading_reliability", {})
for key, value in grading.items():
    print(f"grading_reliability.{key}: {value}")
