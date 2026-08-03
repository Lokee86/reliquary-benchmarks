from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter
from pathlib import Path
from typing import Any

K_VALUES = (1, 5, 10, 25)


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def safe_rate(numerator: int | float, denominator: int | float) -> float:
    return numerator / denominator if denominator else 0.0


def result_items(call: dict[str, Any]) -> list[dict[str, Any]]:
    if call.get("name") not in {"memory_search", "memory_overview"}:
        return []
    payload = call.get("result")
    if not isinstance(payload, dict):
        return []
    key = "results" if call.get("name") == "memory_search" else "memories"
    items = payload.get(key)
    return items if isinstance(items, list) else []


def best_expected_ranks(
    result: dict[str, Any],
    expected_sources: set[str],
    source_by_conversation: dict[str, str],
) -> tuple[dict[str, int], int, int]:
    best: dict[str, int] = {}
    ranked_calls = 0
    max_result_list_length = 0

    for call in result.get("tool_calls", []):
        items = result_items(call)
        if not items:
            continue
        ranked_calls += 1
        max_result_list_length = max(max_result_list_length, len(items))
        seen_in_call: set[str] = set()
        for rank, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                continue
            source = source_by_conversation.get(str(item.get("conversation_id", "")))
            if source not in expected_sources or source in seen_in_call:
                continue
            seen_in_call.add(source)
            previous = best.get(source)
            if previous is None or rank < previous:
                best[source] = rank

    return best, ranked_calls, max_result_list_length


def distribution_bucket(rank: int | None) -> str:
    if rank is None:
        return "missing"
    if rank == 1:
        return "1"
    if rank <= 5:
        return "2-5"
    if rank <= 10:
        return "6-10"
    if rank <= 25:
        return "11-25"
    return ">25"


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(
        description="Compute retrieval ranking metrics from the retained 500-case effective LongMemEval traces."
    )
    parser.add_argument(
        "--prepared",
        type=Path,
        default=root / "corpora" / "prepared" / "s-98d7416c",
    )
    parser.add_argument(
        "--results",
        type=Path,
        default=root
        / "artifacts"
        / "runs"
        / "longmemeval-agent-nous-deepseek-v4-flash-0731-effective-cap50-final"
        / "results",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=root
        / "artifacts"
        / "runs"
        / "longmemeval-agent-nous-deepseek-v4-flash-0731-full"
        / "final-cap50",
    )
    args = parser.parse_args()

    cases: list[dict[str, Any]] = []
    total_required_sources = 0
    ranked_call_count = 0
    max_result_list_length = 0

    for ordinal in range(1, 501):
        key = f"{ordinal:06d}"
        case_path = args.prepared / "private" / key / "case.json"
        provenance_path = args.prepared / "private" / key / "provenance.json"
        result_path = args.results / f"{key}.json"
        if not case_path.exists() or not provenance_path.exists() or not result_path.exists():
            raise SystemExit(f"missing required artifact for case {key}")

        case = load_json(case_path)
        provenance = load_json(provenance_path)
        result = load_json(result_path)
        expected_sources = set(case.get("answer_session_ids", []))
        if not expected_sources:
            raise SystemExit(f"case {key} has no expected evidence sessions")
        source_by_conversation = {
            str(item["conversation_id"]): str(item["source_session_id"])
            for item in provenance
        }
        ranks, ranked_calls, case_max_list = best_expected_ranks(
            result,
            expected_sources,
            source_by_conversation,
        )
        ranked_call_count += ranked_calls
        max_result_list_length = max(max_result_list_length, case_max_list)
        total_required_sources += len(expected_sources)

        first_relevant_rank = min(ranks.values()) if ranks else None
        complete_evidence_rank = (
            max(ranks[source] for source in expected_sources)
            if expected_sources.issubset(ranks)
            else None
        )
        cases.append(
            {
                "ordinal": ordinal,
                "question_id": case["question_id"],
                "status": result.get("status", ""),
                "expected_source_count": len(expected_sources),
                "ranked_expected_source_count": len(ranks),
                "best_rank_by_expected_source": dict(sorted(ranks.items())),
                "first_relevant_rank": first_relevant_rank,
                "complete_evidence_rank": complete_evidence_rank,
                "recall_at_k": {
                    str(k): safe_rate(
                        sum(rank <= k for rank in ranks.values()),
                        len(expected_sources),
                    )
                    for k in K_VALUES
                },
                "complete_evidence_at_k": {
                    str(k): expected_sources.issubset(
                        {source for source, rank in ranks.items() if rank <= k}
                    )
                    for k in K_VALUES
                },
            }
        )

    if len(cases) != 500:
        raise SystemExit(f"expected 500 cases, found {len(cases)}")

    ordinary: dict[str, Any] = {}
    complete: dict[str, Any] = {}
    any_hit: dict[str, Any] = {}
    for k in K_VALUES:
        source_hits = sum(
            sum(rank <= k for rank in case["best_rank_by_expected_source"].values())
            for case in cases
        )
        macro = statistics.mean(case["recall_at_k"][str(k)] for case in cases)
        complete_cases = sum(case["complete_evidence_at_k"][str(k)] for case in cases)
        any_cases = sum(
            any(rank <= k for rank in case["best_rank_by_expected_source"].values())
            for case in cases
        )
        ordinary[str(k)] = {
            "macro_average": macro,
            "micro_source_recall": safe_rate(source_hits, total_required_sources),
            "source_hits": source_hits,
            "required_sources": total_required_sources,
        }
        complete[str(k)] = {
            "cases": complete_cases,
            "total_cases": len(cases),
            "rate": safe_rate(complete_cases, len(cases)),
        }
        any_hit[str(k)] = {
            "cases": any_cases,
            "total_cases": len(cases),
            "rate": safe_rate(any_cases, len(cases)),
        }

    reciprocal_ranks = [
        1.0 / case["first_relevant_rank"] if case["first_relevant_rank"] else 0.0
        for case in cases
    ]
    complete_ranks = [case["complete_evidence_rank"] for case in cases]
    exact_distribution = Counter(str(rank) if rank is not None else "missing" for rank in complete_ranks)
    bucket_distribution = Counter(distribution_bucket(rank) for rank in complete_ranks)

    output = {
        "schema_version": 1,
        "scope": {
            "cases": len(cases),
            "completed_answers": sum(case["status"] == "completed" for case in cases),
            "mechanical_failures": sum(case["status"] != "completed" for case in cases),
            "required_evidence_sessions": total_required_sources,
            "ranked_retrieval_calls": ranked_call_count,
            "maximum_recorded_result_list_length": max_result_list_length,
        },
        "definition": {
            "rank_unit": "Position within an individual memory_search or memory_overview result list.",
            "source_rank": "For each required source session, the minimum recorded rank across every ranked retrieval call made in that case.",
            "ordinary_recall_at_k": "Macro-average across 500 cases of the fraction of each case's required source sessions whose best recorded rank is <= K. Micro source-session recall is also supplied.",
            "complete_evidence_recall_at_k": "Fraction of all 500 cases for which every required source session has a best recorded rank <= K.",
            "mrr": "Mean reciprocal rank across all 500 cases using the best rank of the first required source; cases with no required source returned contribute zero.",
            "mechanical_failures": "Included in every denominator and scored from their retained retrieval traces.",
            "important_limitation": "These are agentic best-observed ranking metrics across model-selected query reformulations, not single-query offline retriever metrics.",
        },
        "ordinary_recall_at_k": ordinary,
        "any_evidence_hit_at_k": any_hit,
        "complete_evidence_recall_at_k": complete,
        "mean_reciprocal_rank": statistics.mean(reciprocal_ranks),
        "complete_evidence_rank_distribution": {
            "exact": dict(sorted(exact_distribution.items(), key=lambda item: (item[0] == "missing", int(item[0]) if item[0].isdigit() else 10**9))),
            "buckets": {key: bucket_distribution.get(key, 0) for key in ("1", "2-5", "6-10", "11-25", ">25", "missing")},
            "fully_ranked_cases": sum(rank is not None for rank in complete_ranks),
            "missing_complete_evidence_cases": sum(rank is None for rank in complete_ranks),
            "mean_rank_when_complete": statistics.mean(rank for rank in complete_ranks if rank is not None),
            "median_rank_when_complete": statistics.median(rank for rank in complete_ranks if rank is not None),
            "maximum_rank_when_complete": max(rank for rank in complete_ranks if rank is not None),
        },
        "cases": cases,
    }

    args.output.mkdir(parents=True, exist_ok=True)
    json_path = args.output / "retrieval-ranking-metrics.json"
    report_path = args.output / "RETRIEVAL_RANKING.md"
    json_path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    final_summary_path = args.output / "final-summary.json"
    if final_summary_path.exists():
        final_summary = load_json(final_summary_path)
        final_summary["retrieval_ranking"] = {
            "definition": "Agentic best-observed rank across all recorded search and overview calls; all 500 cases included.",
            "ordinary_recall_at_k": ordinary,
            "any_evidence_hit_at_k": any_hit,
            "complete_evidence_recall_at_k": complete,
            "mean_reciprocal_rank": output["mean_reciprocal_rank"],
            "complete_evidence_rank_distribution": output["complete_evidence_rank_distribution"],
            "detailed_artifact": "retrieval-ranking-metrics.json",
        }
        final_summary_path.write_text(
            json.dumps(final_summary, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    lines = [
        "# Retrieval ranking metrics",
        "",
        "All figures use the complete 500-case effective final set. Mechanical reader failures remain in the denominator.",
        "",
        "For each required source session, its rank is the best position it achieved across all recorded `memory_search` and `memory_overview` calls for that case. These are agentic best-observed metrics across model-selected query reformulations, not a single-query offline retrieval evaluation.",
        "",
        "## Ranking scorecard",
        "",
        "| K | Ordinary Recall@K (macro) | Source-session Recall@K (micro) | Any-evidence Hit@K | Complete-evidence Recall@K |",
        "|---:|---:|---:|---:|---:|",
    ]
    for k in K_VALUES:
        lines.append(
            f"| {k} | {ordinary[str(k)]['macro_average']:.2%} | "
            f"{ordinary[str(k)]['micro_source_recall']:.2%} "
            f"({ordinary[str(k)]['source_hits']}/{total_required_sources}) | "
            f"{any_hit[str(k)]['rate']:.2%} ({any_hit[str(k)]['cases']}/500) | "
            f"{complete[str(k)]['rate']:.2%} ({complete[str(k)]['cases']}/500) |"
        )
    lines.extend(
        [
            "",
            f"- Mean reciprocal rank: **{output['mean_reciprocal_rank']:.6f}**",
            f"- Required evidence sessions: **{total_required_sources}**",
            f"- Ranked retrieval calls: **{ranked_call_count}**",
            f"- Maximum recorded result-list length: **{max_result_list_length}**",
            "",
            "## Complete-evidence rank distribution",
            "",
            "The complete-evidence rank is the worst best-rank among all required sources for a case. A missing value means at least one required source never appeared in any ranked result.",
            "",
            "| Rank bucket | Cases | Rate |",
            "|---|---:|---:|",
        ]
    )
    for bucket in ("1", "2-5", "6-10", "11-25", ">25", "missing"):
        count = bucket_distribution.get(bucket, 0)
        lines.append(f"| {bucket} | {count} | {count / 500:.2%} |")
    lines.extend(
        [
            "",
            f"- Mean complete-evidence rank when complete: **{output['complete_evidence_rank_distribution']['mean_rank_when_complete']:.6f}**",
            f"- Median complete-evidence rank when complete: **{output['complete_evidence_rank_distribution']['median_rank_when_complete']}**",
            f"- Maximum complete-evidence rank when complete: **{output['complete_evidence_rank_distribution']['maximum_rank_when_complete']}**",
            "",
        ]
    )
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({key: value for key, value in output.items() if key != "cases"}, indent=2))


if __name__ == "__main__":
    main()
