# Retrieval ranking metrics

All figures use the complete 500-case effective final set. Mechanical reader failures remain in the denominator.

For each required source session, its rank is the best position it achieved across all recorded `memory_search` and `memory_overview` calls for that case. These are agentic best-observed metrics across model-selected query reformulations, not a single-query offline retrieval evaluation.

## Ranking scorecard

| K | Ordinary Recall@K (macro) | Source-session Recall@K (micro) | Any-evidence Hit@K | Complete-evidence Recall@K |
|---:|---:|---:|---:|---:|
| 1 | 75.98% | 71.20% (675/948) | 94.80% (474/500) | 56.60% (283/500) |
| 5 | 97.70% | 97.57% (925/948) | 98.80% (494/500) | 96.20% (481/500) |
| 10 | 99.03% | 98.73% (936/948) | 99.80% (499/500) | 98.20% (491/500) |
| 25 | 99.03% | 98.73% (936/948) | 99.80% (499/500) | 98.20% (491/500) |

- Mean reciprocal rank: **0.967043**
- Required evidence sessions: **948**
- Ranked retrieval calls: **2067**
- Maximum recorded result-list length: **10**

## Complete-evidence rank distribution

The complete-evidence rank is the worst best-rank among all required sources for a case. A missing value means at least one required source never appeared in any ranked result.

| Rank bucket | Cases | Rate |
|---|---:|---:|
| 1 | 283 | 56.60% |
| 2-5 | 198 | 39.60% |
| 6-10 | 10 | 2.00% |
| 11-25 | 0 | 0.00% |
| >25 | 0 | 0.00% |
| missing | 9 | 1.80% |

- Mean complete-evidence rank when complete: **1.729124**
- Median complete-evidence rank when complete: **1**
- Maximum complete-evidence rank when complete: **10**
