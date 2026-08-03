# LongMemEval Full Run

- Cases: 500
- Completed answers: 490
- Mechanical failures: 10
- Semantic correct: 448
- Semantic incorrect: 42
- End-to-end accuracy: 89.60%
- Answered semantic accuracy: 91.43%
- Recovered by retry: 108

## Grading reliability audit
- Independently double-graded: 59/490 completed answers (12.04%)
- Coverage across all benchmark cases: 59/500 (11.80%)
- Independent grading-pass agreement: 55/59 (93.22%)
- Disagreements: 4 cases (93, 163, 366, 442)
- All four disagreements were resolved before the final score: three by explicit manual review or override, and one by accepting the independent second-pass rationale.
- Audit composition: 35 deliberately difficult cases initially marked incorrect, plus the complete 24-case cap-50 recovered batch.
- Because the audited subset was challenge-selected rather than random, 93.22% is reported as agreement on the audited subset, not as an estimated error rate for all grading.

Subset breakdown:
- Original semantic-miss audit: 21/22 agreement (95.45%)
- Recovered retry-2 miss audit: 12/13 agreement (92.31%)
- Cap-50 recovered-answer audit: 22/24 agreement (91.67%)

## Tool execution success
- Effective selected attempts: 99.77% (3397/3405)
- All logged attempts: 99.82% (5603/5613)
- memory_overview: 99.61% execution, 95.29% nonempty, 81.96% expected-source hit/call
- memory_read: 99.47% execution, 99.47% nonempty, 89.37% expected-source hit/call
- memory_search: 100.00% execution, 99.51% nonempty, 95.74% expected-source hit/call

## Retrieval success
- Any expected source returned, all cases: 99.80%
- All expected sources returned, all cases: 98.20%
- Any expected source read, all cases: 98.40%
- All expected sources read, all cases: 91.20%
- Expected session return coverage: 98.73%
- Expected session read coverage: 93.99%

## Retrieval ranking
- Ordinary Recall@1/5/10/25: 75.98% / 97.70% / 99.03% / 99.03%
- Any-evidence Hit@1/5/10/25: 94.80% / 98.80% / 99.80% / 99.80%
- Complete-evidence Recall@1/5/10/25: 56.60% / 96.20% / 98.20% / 98.20%
- Mean reciprocal rank: 0.967043
- Complete-evidence rank distribution: rank 1 = 283; ranks 2-5 = 198; ranks 6-10 = 10; missing = 9
- All 500 cases and all 948 required evidence sessions are included. Mechanical failures remain in the denominator.
- Ranks are best-observed positions across the reader's recorded search and overview calls; this is an agentic ranking diagnostic, not a single-query offline retriever metric.

## Failure classification
- correct: 448
- mechanical_failure: 10
- reader_evidence_selection_failure: 14
- reader_reasoning_failure: 28

## Semantic misses
- 71: reader_evidence_selection_failure — How many items of clothing do I need to pick up or return from a store?
- 76: reader_reasoning_failure — How many plants did I acquire in the last month?
- 84: reader_reasoning_failure — How many tanks do I currently have, including the one I set up for my friend's kid?
- 93: reader_evidence_selection_failure — How many properties did I view before making an offer on the townhouse in the Brookside neighborhood?
- 95: reader_reasoning_failure — How many hours of jogging and yoga did I do last week?
- 97: reader_reasoning_failure — Which grocery store did I spend the most money at in the past month?
- 103: reader_evidence_selection_failure — How many health-related devices do I use in a day?
- 112: reader_reasoning_failure — How much money did I raise for charity in total?
- 114: reader_reasoning_failure — How many kitchen items did I replace or fix?
- 116: reader_reasoning_failure — How much total money did I spend on attending workshops in the last four months?
- 119: reader_reasoning_failure — How many rare items do I have in total?
- 123: reader_reasoning_failure — How many music albums or EPs have I purchased or downloaded?
- 127: reader_evidence_selection_failure — How many times did I bake egg tarts in the past two weeks?
- 138: reader_evidence_selection_failure — Can you recommend a show or movie for me to watch tonight?
- 146: reader_evidence_selection_failure — I've been having trouble with the battery life on my phone lately. Any tips?
- 166: reader_evidence_selection_failure — What was the approximate increase in Instagram followers I experienced in two weeks?
- 187: reader_reasoning_failure — How many points do I need to earn to redeem a free skincare product at Sephora?
- 211: reader_reasoning_failure — How much will I save by taking the train from the airport to my hotel instead of a taxi?
- 217: reader_evidence_selection_failure — How many days a week do I attend fitness classes?
- 222: reader_reasoning_failure — What was the page count of the two novels I finished in January and March?
- 233: reader_reasoning_failure — How much will I save by taking the bus from the airport to my hotel instead of a taxi?
- 243: reader_reasoning_failure — How many days ago did I attend a baking class at a local culinary school when I made my friend's birthday cake?
- 245: reader_reasoning_failure — How many weeks ago did I start using the cashback app 'Ibotta'?
- 264: reader_reasoning_failure — How many weeks had passed since I recovered from the flu when I went on my 10th jog outdoors?
- 265: reader_reasoning_failure — What is the order of the concerts and musical events I attended in the past two months, starting from the earliest?
- 269: reader_reasoning_failure — How many days ago did I attend a networking event?
- 281: reader_reasoning_failure — How many weeks ago did I attend the 'Summer Nights' festival at Universal Studios Hollywood?
- 293: reader_evidence_selection_failure — What was the airline that I flied with on Valentine's day?
- 294: reader_evidence_selection_failure — I mentioned that I participated in an art-related event two weeks ago. Where was that event held at?
- 302: reader_reasoning_failure — I mentioned visiting a museum two months ago. Did I visit with a friend or not?
- 323: reader_evidence_selection_failure — How long have I been working before I started my current job at NovaTech?
- 359: reader_reasoning_failure — Who became a parent first, Rachel or Alex?
- 361: reader_reasoning_failure — Which task did I complete first, fixing the fence or purchasing three cows from Peter?
- 366: reader_reasoning_failure — Who became a parent first, Tom or Alex?
- 370: reader_reasoning_failure — What was the amount I was pre-approved for when I got my mortgage from Wells Fargo?
- 382: reader_reasoning_failure — How many stars do I need to reach the gold level on my Starbucks Rewards app?
- 384: reader_reasoning_failure — How many sessions of the bereavement support group did I attend?
- 435: reader_evidence_selection_failure — How many trips have I taken my Canon EOS 80D camera on?
- 437: reader_evidence_selection_failure — How many Italian restaurants have I tried in my city?
- 438: reader_reasoning_failure — How many engineers do I lead when I just started my new role as Software Engineer Manager?
- 441: reader_reasoning_failure — How many autographed football have I added to my collection in the first three months of collection?
- 444: reader_evidence_selection_failure — Where do I currently keep my old sneakers?

## Mechanical failures
- 72: benchmarkagent: reader returned neither an answer nor a tool call
- 87: benchmarkagent: reader returned neither an answer nor a tool call
- 90: benchmarkagent: reader returned neither an answer nor a tool call
- 131: benchmarkagent: reader exceeded 50 tool calls
- 135: benchmarkagent: reader returned neither an answer nor a tool call
- 248: benchmarkagent: reader returned neither an answer nor a tool call
- 255: benchmarkagent: reader returned neither an answer nor a tool call
- 256: benchmarkagent: reader returned neither an answer nor a tool call
- 298: benchmarkagent: reader returned neither an answer nor a tool call
- 364: benchmarkagent: reader exceeded 50 tool calls
