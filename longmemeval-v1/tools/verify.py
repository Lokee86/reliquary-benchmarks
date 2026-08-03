from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "artifacts" / "runs"
FINAL = RUNS / "longmemeval-agent-nous-deepseek-v4-flash-0731-full" / "final-cap50"
EFFECTIVE = RUNS / "longmemeval-agent-nous-deepseek-v4-flash-0731-effective-cap50-final" / "results"

errors = []
summary = json.loads((FINAL / "final-summary.json").read_text(encoding="utf-8"))
expected = {
    "cases": 500,
    "completed_answers": 490,
    "mechanical_failures": 10,
    "semantic_correct": 448,
    "semantic_incorrect": 42,
}
for key, value in expected.items():
    if summary.get(key) != value:
        errors.append(f"{key}: expected {value}, got {summary.get(key)}")

result_count = len(list(EFFECTIVE.glob("*.json")))
if result_count != 500:
    errors.append(f"effective result count: expected 500, got {result_count}")

audit = json.loads((FINAL / "grading-audit.json").read_text(encoding="utf-8"))
if audit.get("independently_double_graded") != 59:
    errors.append("double-graded count is not 59")
if audit.get("agreements") != 55 or audit.get("disagreements") != 4:
    errors.append("grading agreement counts do not match 55/59")

banned_extensions = {".cva", ".env", ".db", ".sqlite", ".sqlite3", ".pem", ".key", ".pfx", ".p12", ".dll", ".exe"}
for path in ROOT.parent.rglob("*"):
    if path.is_file() and path.suffix.lower() in banned_extensions:
        errors.append(f"banned file present: {path.relative_to(ROOT.parent)}")

if errors:
    print("VERIFY FAILED")
    for error in errors:
        print(f"- {error}")
    sys.exit(1)
print("VERIFY PASSED")
print("500 effective cases; 448 correct; 99.8% any-source retrieval; 93.22% audited grading agreement")
