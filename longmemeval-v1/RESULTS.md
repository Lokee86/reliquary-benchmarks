# LongMemEval V1 results

## Primary scorecard

| Metric | Result |
|---|---:|
| Cases | 500 |
| Correct source retrieved | **499/500 — 99.8%** |
| All required sources retrieved | **491/500 — 98.2%** |
| Any required source read | **492/500 — 98.4%** |
| All required sources read | **456/500 — 91.2%** |
| Tool execution success | **3,397/3,405 — 99.77%** |
| Completed answers | 490 |
| Semantic correct | 448 |
| Semantic incorrect | 42 |
| Mechanical reader failures | 10 |
| End-to-end accuracy | **89.6%** |
| Answered semantic accuracy | **91.43%** |

## Grading reliability

- Independently double-graded: **59/490 — 12.04%** of completed answers.
- Independent-pass agreement: **55/59 — 93.22%**.
- Four disagreements were explicitly adjudicated before final aggregation.
- The audited subset was challenge-selected rather than random, so 93.22% is reported only as agreement on that audited subset.

## Attribution of remaining failures

- Reader reasoning failures: 28
- Reader evidence-selection failures: 14
- Mechanical reader failures: 10
- Completed semantic misses caused by retrieval coverage failure: 0

The complete calculations and per-case records are under `artifacts/runs/`.
