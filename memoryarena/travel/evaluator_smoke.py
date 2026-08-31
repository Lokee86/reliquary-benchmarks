import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASK_PATH = HERE / "travel_task_1.json"
DEFAULT_ARENA = HERE.parents[3] / "benchmarks" / "MemoryArena"
ARENA = Path(os.environ.get("MEMORYARENA_ROOT", DEFAULT_ARENA)).resolve()


def main() -> None:
    sys.path.insert(0, str(ARENA))
    from env.env_systems.travel_planner_env.eval import evaluate

    task = json.loads(TASK_PATH.read_text(encoding="utf-8"))
    persons = [
        {"person_idx": idx, "plan": plan}
        for idx, plan in enumerate(task["answers"], start=1)
    ]
    row = {"id": task["id"], "persons": persons}

    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", encoding="utf-8", delete=False) as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
        submission = f.name

    try:
        result = evaluate(submission, model_name="ground-truth-smoke", memory_system="warlock-native")
    finally:
        Path(submission).unlink(missing_ok=True)

    assert result == {"ps": 100.0, "sps": 100.0, "sr": 100.0}, result
    print("travel_evaluator_smoke=PASS")


if __name__ == "__main__":
    main()
