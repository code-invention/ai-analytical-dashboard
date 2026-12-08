---
key: AIAD-368
type: task
title: Test each entity type of a source and explain the result in plain
  language (failure classes, one message list, 20 s limit)
status: done
parent: AIAD-355
labels:
  - backend
  - risk:medium
  - sprint-2
estimate: M
rank: 315
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/275
---
## Goal
The access test checks that the source accepts the access and that the access can read each entity type that AIAD syncs, and it returns one result with a failure class and a plain-language message from one reviewed list.

Brief: [docs/tasks/AIAD-368.md](../../tasks/AIAD-368.md) · Requirements: REQ-090, REQ-002, REQ-067, REQ-070 · Risk: risk:medium · Estimate: M · Sprint: 2 (rank 315) · Branch: `feat/AIAD-368-access-test-messages` · Approx. lines: 380 · Tokens: ≈1M

## Areas likely touched
- `backend/src/aiad/connectors/{moco,teamos,jira,hubspot}/connector.py`
- `backend/src/aiad/sync/contract.py`
- `backend/src/aiad/admin/connectors.py`
- `backend/src/aiad/sync/access_check.py`
- `backend/src/aiad/admin/access_messages.py`
- `docs/api/openapi.yaml`

## Acceptance checks
- Given a fake transport per failure class (httpx `MockTransport`), when the test runs, then the result has that class and the message of that class from `access_messages.py` (REQ-090).
- Given a MOCO key that reads users but gets 403 on time entries, then `failureClass = permission_missing`, `entity = time entries`, and the message names time entries (REQ-090).
- Given a fake that answers after the limit (patch the constant to 0.1 s in the test), then the class is `timeout` and the message says that the source did not answer in time and that the Admin can try again in a few minutes (REQ-090).
- End-to-end check: `cd backend && uv run pytest -q tests/admin tests/connectors`

## Dependencies
- AIAD-349

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-08: ready -> in_progress
- 2026-12-08: in_progress -> in_review
- 2026-12-08: Known behaviour (PR 275 review): a stored credential that cannot be decrypted answers access_rejected (message: copy the key again). A 404 on the first read of a source answers address_not_found, also when the account lacks access to that first entity. The shared client retries 429 up to 5 times and then raises RateLimitedError, so rate_limited is reached; if the retries outlast the 20 s limit, the class is timeout.
- 2026-12-08 (orchestrator): in_review -> done
