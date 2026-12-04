# Processing issues

## 2026-12-04: BEAM 100k answer and judge run

Run: `sol-6.1-luna-5.6-20261204T060308Z` (400 probes).

### Findings

- The first attempt had 400 receipt files but only 225 answers. All 175 unanswered receipts were HTTP 401s from `codex-alt`. The runner counted receipt files as completed and incorrectly wrote `finished`.
- After reauthenticating as `codex`, 398 answers succeeded. Two requests returned generic HTTP 401 errors; refreshing the saved Codex credential made both retries succeed.
- The official judge stopped at 68/400 and again at 204/400 on HTTP 401. Its long-lived transport cached the credential and stopped the worker group without refreshing it. The provider returned only a generic 401 status, so token expiry is the likely cause, but the response did not confirm why the credential was rejected.

### Recovery and safeguards

- Archived failed receipts and resumed from checkpoints; all 400 answers and all 400 official judgments completed. Final BEAM score: **64.8030925%**.
- Added a completion guard in `run_batch.py`. A batch with any unanswered probe now enters `held` and cannot be scored as finished.
- Added bounded Codex refresh-and-transport-restart handling to the judge runner, using Reliquary's `refresh-codex` command. The final judge pass did not trigger this path because the token was refreshed before restart.

### Token usage

| Phase | Model stage | Input | Output | Usage receipts | HTTP rejections |
| --- | --- | ---: | ---: | ---: | ---: |
| Preflight | Answers | 3,031 | 220 | 4 | 0 |
| Preflight | Judge | 3,907 | 529 | 7 | 0 |
| Main run | Answers | 791,712 | 75,170 | 807 | 264 |
| Main run | Judge | 1,169,767 | 116,701 | 1,939 | 2 |

### Follow-up

- The answer runner still requires manual refresh and requeue after an HTTP 401. Extend the bounded refresh-and-retry behavior to answer generation so the two stages recover consistently.
- Verify the judge auto-refresh path on a controlled credential-expiry simulation before relying on it as a general recovery mechanism.
