---
key: AIAD-493
type: task
title: Refresh an OAuth access before it expires and more than one time in a run
status: done
parent: AIAD-362
labels:
  - backend
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/431
---
## Goal
A worker run with an OAuth access does not fail because an access token ended. The source client refreshes before `expires_at`, and it can refresh more than one time in a run.

Brief: [docs/tasks/AIAD-493.md](../../tasks/AIAD-493.md) · Requirements: REQ-097, REQ-099, REQ-096, REQ-007 · Risk: risk:high · Estimate: M · Branch: `feat/AIAD-493-oauth-refresh-before-expiry` · Approx. lines: 300

## Areas likely touched
- `backend/src/aiad/sync/http.py`, `backend/src/aiad/sync/oauth_tokens.py`, `backend/src/aiad/sync/factories.py`, `backend/tests/sync/test_http.py`, `backend/tests/sync/test_factories.py`.

## Acceptance checks
- Given an access whose `expires_at` is less than 5 minutes away, when the client sends a request, then it refreshes first under the lock and sends the request with the new token (REQ-097, REQ-099).
- Given a run in which the provider refuses the token at two different moments, when each refresh works, then the client refreshes two times and the run goes on (REQ-007).
- Given a 401 on a token that a refresh just returned, then the run ends with `SourceAccessEnded` and the overview shows the ended-access text (REQ-096).
- Given an access without `expires_at` (Notion), then the client refreshes on a 401 only, as today (REQ-096).
- Given an API key access, then no refresh code runs and the behaviour does not change.
- Given two workers of one tenant and one source near the expiry, then one refresh call goes to the provider and both use its token.
- Given a refresh in a request, then it uses none of the 429 attempts.
- End-to-end check: `cd backend && uv run pytest -q tests/sync/test_http.py tests/sync/test_factories.py`

## Dependencies
- AIAD-491

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (main-session): backlog -> in_progress
- 2026-12-17 (main-session): in_progress -> in_review
- 2026-12-17 (main-session): in_review -> done
- 2026-12-17 (main-session): done -> in_review
- 2026-12-17 (main-session): Batch approval: on 2026-12-17 the Tech Lead approved one batch pull request for AIAD-491, 492, 493, 468 and 469 (one commit for each task, PR 431), so the 400-line aim and the one-branch-per-task rule do not apply to this pull request.
- 2026-12-17 (main-session): in_review -> done
