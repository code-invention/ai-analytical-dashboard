---
key: AIAD-407
type: bug
title: Show the provider error type and HTTP status when an evaluation case
  fails with ModelProviderError
status: done
parent: AIAD-53
labels:
  - backend
  - risk:low
  - sprint-2
estimate: S
rank: 320.5
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/290
---
Environment: dev; commit 2ff9ec3 (Dev deploy run 48064987332, two attempts)

## Steps to reproduce
1. Deploy a commit to Dev while the model provider rejects the calls of the Dev project.
2. Read the evaluation lines of the deploy job log.

## Expected / Actual
Expected: each failed case line shows the provider error type and the HTTP status (for example `AuthenticationError 401` or `RateLimitError 429`), so that the reader can tell a rejected key from a spent quota or an outage. The line shows no prompt text, no response text and no secret (REQ-077).
Actual: both attempts scored 0/10 (median latency 1.6 s). Each line says only `evaluation case <id> failed: ModelProviderError` (`backend/src/aiad/eval/runner.py:128`, and the judge line in `eval/grading.py:128`). `ModelProviderError` carries `status_code` as an attribute, but the SDK error type only inside its message (`_wrap` in `backend/src/aiad/ai_provider/base.py`, about lines 25-28), and `eval/runner.py` (about line 126) catches any `Exception` and logs only the class name. The cause on Dev could not be found from the log.

Facts for the Dev failure itself (a check for the Tech Lead or IT Ops, not a code change):
- The last green evaluation was at 11:59 UTC on 41b4673. The first failure was at about 13:02 UTC on 2ff9ec3.
- 2ff9ec3 (PR #283) changed no file under `ai_provider/`, `eval/`, `chat/` or `deploy/`.
- The provider status page listed no API incident for that time.
- Pull, migrate, up and health were ok, so the new version runs on Dev.
- To check: the usage limit and the key of the provider project that Dev uses, and whether the provider values in the Dev `.env` changed after 12:00 UTC.

Cause found on 2026-12-08 (confirmed by IT Ops): the prepaid credit balance of the provider account reached zero, because the automatic reload had reached its monthly limit. From then on the provider answered every call with a quota error of the 429 type. The log did not show this, which is the bug.

Fix direction:
- `_wrap` stores the SDK error type in its own attribute of `ModelProviderError` (for example `error_type`, the SDK class name such as `RateLimitError`), next to `status_code`. The message text stays as it is.
- The case line in `eval/runner.py` and the judge line in `eval/grading.py` read `status_code` and `error_type` only when the error is a `ModelProviderError`. For any other exception they keep the class name only. They never print the exception message (it can carry question or answer data).
- The "failed cases" summary shows the same two values per failed case, when they exist.
- Tests: a `ModelProviderError` with `error_type="RateLimitError"` and `status_code=429` gives a line with both values and no message text; any other exception gives the class name only.

Severity: major

Linked story: AIAD-53, requirements: REQ-041, REQ-077

Brief: [docs/tasks/AIAD-407.md](../../tasks/AIAD-407.md) · Risk: risk:low · Estimate: S · Sprint: 2 (rank 320.5, Tech Lead 2026-12-08, main session) · Tokens: ≈0.5M

## Log
- 2026-12-08 (orchestrator): created
- 2026-12-08 (planner): Tech Lead 2026-12-08 (main session): sprint 2, rank 320.5 (right after the open backend tasks AIAD-403 and AIAD-371), because the Dev evaluation diagnosis depends on it; fix direction made exact (PR #287 review finding 5); cause recorded; brief added
- 2026-12-08 (planner): backlog -> ready
- 2026-12-08: ready -> in_progress
- 2026-12-08: in_progress -> in_review
- 2026-12-08 (orchestrator): in_review -> done
