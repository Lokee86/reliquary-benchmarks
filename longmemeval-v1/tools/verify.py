from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
RUNS = ROOT / "artifacts" / "runs"
FINAL = RUNS / "longmemeval-agent-nous-deepseek-v4-flash-0731-full" / "final-cap50"
EFFECTIVE = RUNS / "longmemeval-agent-nous-deepseek-v4-flash-0731-effective-cap50-final" / "results"
PUBLISHED = RUNS / "lme-sol-ds4-full500-20260808-consensus"
PREPARED = ROOT / "corpora" / "prepared"
SOURCE = ROOT / "source-snapshot"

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

ranking = json.loads((FINAL / "retrieval-ranking-metrics.json").read_text(encoding="utf-8"))
if ranking.get("scope", {}).get("cases") != 500:
    errors.append("retrieval ranking scope is not 500 cases")
if ranking.get("scope", {}).get("required_evidence_sessions") != 948:
    errors.append("retrieval ranking required-session count is not 948")
if ranking.get("ordinary_recall_at_k", {}).get("5", {}).get("source_hits") != 925:
    errors.append("Recall@5 source-hit count is not 925")
if ranking.get("complete_evidence_recall_at_k", {}).get("5", {}).get("cases") != 481:
    errors.append("complete-evidence Recall@5 case count is not 481")
if abs(ranking.get("mean_reciprocal_rank", 0.0) - 0.9670428571428571) > 1e-12:
    errors.append("retrieval MRR does not match the recorded full-set value")
summary_ranking = summary.get("retrieval_ranking", {})
if abs(summary_ranking.get("mean_reciprocal_rank", 0.0) - 0.9670428571428571) > 1e-12:
    errors.append("final-summary.json is missing the recorded retrieval MRR")

audit = json.loads((FINAL / "grading-audit.json").read_text(encoding="utf-8"))
if audit.get("independently_double_graded") != 59:
    errors.append("double-graded count is not 59")
if audit.get("agreements") != 55 or audit.get("disagreements") != 4:
    errors.append("grading agreement counts do not match 55/59")

published_consensus = json.loads((PUBLISHED / "judges" / "consensus.json").read_text(encoding="utf-8"))
published_summary = published_consensus.get("summary", {})
if published_summary.get("cases") != 500:
    errors.append("published DS4+Sol consensus is not 500 cases")
if published_summary.get("majority_correct") != 460 or abs(published_summary.get("majority_accuracy", 0.0) - 0.92) > 1e-12:
    errors.append("published DS4+Sol majority result is not 460/500 (92.0%)")
if published_summary.get("unanimous_cases") != 490 or published_summary.get("disagreement_cases") != 10:
    errors.append("published DS4+Sol judge agreement does not match 490 unanimous / 10 disagreements")
published_judges = published_summary.get("judges", {})
expected_published_judges = {
    "aster_manual": 460,
    "grok_4_5": 460,
    "qwen3_8_max": 458,
}
for judge, correct in expected_published_judges.items():
    if published_judges.get(judge, {}).get("correct") != correct:
        errors.append(f"published DS4+Sol {judge} correct count is not {correct}")

prepared_dirs = sorted(p.name for p in PREPARED.iterdir() if p.is_dir()) if PREPARED.exists() else []
if len(prepared_dirs) != 14:
    errors.append(f"prepared corpus count: expected 14, got {len(prepared_dirs)}")
authoritative_files = sum(1 for p in (PREPARED / "s-98d7416c").rglob("*") if p.is_file())
if authoritative_files != 2002:
    errors.append(f"authoritative prepared file count: expected 2002, got {authoritative_files}")
source_files = sum(1 for p in SOURCE.rglob("*.go") if p.is_file()) if SOURCE.exists() else 0
if source_files != 30:
    errors.append(f"benchmark Go source count: expected 30, got {source_files}")

banned_extensions = {".cva", ".env", ".db", ".sqlite", ".sqlite3", ".pem", ".key", ".pfx", ".p12", ".dll", ".exe"}
secret_patterns = [
    re.compile(r"sk-nous-[A-Za-z0-9_-]{20,}"),
    re.compile(r"sk-or-v1-[A-Za-z0-9_-]{20,}"),
    re.compile(r"sk-proj-[A-Za-z0-9_-]{20,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{30,}"),
    re.compile(r"ghp_[A-Za-z0-9]{30,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{30,}"),
] 
for path in REPO.rglob("*"):
    if not path.is_file() or ".git" in path.parts:
        continue
    if path.suffix.lower() in banned_extensions:
        errors.append(f"banned file present: {path.relative_to(REPO)}")
    if path.suffix.lower() in {".json", ".jsonl", ".md", ".py", ".go", ".txt", ".toml", ".yaml", ".yml"}:
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if any(pattern.search(text) for pattern in secret_patterns):
            errors.append(f"secret-like value present: {path.relative_to(REPO)}")

if errors:
    print("VERIFY FAILED")
    for error in errors:
        print(f"- {error}")
    sys.exit(1)
print("VERIFY PASSED")
print("published DS4+Sol: 460/500 (92.0%) majority; 490/500 unanimous")
print("direct-reader baseline: 448/500 correct; 99.8% any-source retrieval; 93.22% audited grading agreement")
print("Recall@5 97.70%; complete-evidence Recall@5 96.20%; MRR 0.967043")
print(f"{len(prepared_dirs)} prepared corpora; {authoritative_files} files in the authoritative prepared corpus; {source_files} benchmark source files")
