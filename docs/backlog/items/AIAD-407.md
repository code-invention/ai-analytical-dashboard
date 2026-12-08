---
key: AIAD-407
type: bug
title: Show the provider error type and HTTP status when an evaluation case
  fails with ModelProviderError
status: backlog
parent: AIAD-53
labels:
  - backend
  - risk:low
estimate: S
rank: 2905.6
---
Environment: dev; commit 2ff9ec3 (Dev deploy run 48064987332, two attempts)

## Steps to reproduce
1. Deploy a commit to Dev while the model provider rejects the calls of the Dev project.
2. Read the evaluation lines of the deploy job log.

## Expected / Actual
Expected: each failed case line shows the provider error type and the HTTP status (for example `AuthenticationError 401` or `RateLimitError 429`), so that the reader can tell a rejected key from a spent quota or an outage. The line shows no prompt text, no response text and no secret (REQ-077).
Actual: both attempts scored 0/10 (median latency 1.6 s). Each line says only `evaluation case <id> failed: ModelProviderError` (`backend/src/aiad/eval/runner.py:128`, and the judge line in `eval/grading.py:128`). `ModelProviderError` already carries `status_code` and the SDK error type in its message (`ai_provider/base.py`), but the log prints only the class name. The cause on Dev could not be found from the log.

Facts for the Dev failure itself (a check for the Tech Lead or IT Ops, not a code change):
- The last green evaluation was at 11:59 UTC on 41b4673. The first failure was at about 13:02 UTC on 2ff9ec3.
- 2ff9ec3 (PR #283) changed no file under `ai_provider/`, `eval/`, `chat/` or `deploy/`.
- The provider status page listed no API incident for that time.
- Pull, migrate, up and health were ok, so the new version runs on Dev.
- To check: the usage limit and the key of the provider project that Dev uses, and whether the provider values in the Dev `.env` changed after 12:00 UTC.

Fix direction: print the SDK error type and `status_code` in both log lines, and add the same two values to the "failed cases" summary. Add a test that the line holds the type and the status and no message text.

Severity: major

Linked story: AIAD-53, requirements: REQ-041, REQ-077

## Log
- 2026-12-08 (orchestrator): created
