---
key: AIAD-131
type: task
title: Store source credentials encrypted and add the Admin credential and
  test-connection API
status: done
parent: AIAD-14
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1280
---
## Goal
`PUT /api/admin/connectors/{source}/credentials` stores credentials AES-256-GCM encrypted with `CREDENTIALS_ENCRYPTION_KEY` in `app.connector_credential` for the active tenant only; `POST /api/admin/connectors/{source}/test` runs `test_connection()`; `GET /api/admin/connectors` never returns a secret.

Brief: [docs/tasks/AIAD-131.md](../../tasks/AIAD-131.md) · Requirements: REQ-002, REQ-070 · Sprint: 1 · Branch: `feat/AIAD-131-connector-credentials-api`

## Areas likely touched
- `backend/src/aiad/admin/connectors.py`, `backend/src/aiad/sync/credentials.py`
- `backend/migrations/versions/0009_connector_credential.py`
- `backend/tests/admin/test_credentials.py`

## Acceptance checks
- Given an Admin of tenant A saves credentials, when an Admin of tenant B lists connectors, then B sees none of A's (REQ-002).
- Given saved credentials, when any API returns the connector, then the secret value is absent (REQ-002, REQ-070).
- Given a failing test connection, when the result returns, then it shows a clear error without the secret.

## Dependencies
- AIAD-130
- AIAD-125

## Log
- 2026-11-10 (planner): created
- 2026-11-24 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-24 (orchestrator): From AIAD-130 (PR #89): SourceClient raises RateLimitedError after MAX_RETRIES 429 answers; treat it as 'retry later' and never fail the run (REQ-011). Share one RequestBudget per (tenant, source) across backfill and incremental, built with budget_for(settings, ...). The connector save API must call validate_base_url before it stores a base URL. Also add the missing database test for the admin_read policy on app.source_budget (migration 0009): a non-Admin aiad_app session sees zero rows, an Admin sees only its own tenant's rows (PR #89 review finding 3).
- 2026-11-25 (backend-engineer): ready -> in_progress
- 2026-11-25 (orchestrator): Pre-push review round 1 finding 4: the admin_read policy on app.source_budget (0009) allows Admin and Management by design; the test asserts that. Migration order: 0011 chains on 0010 (AIAD-128 PR-A) after PR-A merges. Open: deploy/.env.example CREDENTIALS_ENCRYPTION_KEY comment (agent deny rule; Tech Lead). Size 825 lines (about half tests): Tech Lead decides waive or split.
- 2026-11-25: 2026-11-25 Tech Lead: size limit waived (825 changed lines, about half tests); no split.
- 2026-11-25 (orchestrator): Pre-push review: code-reviewer APPROVE (round 2 and the merge/rechain check on 08996b0). Full suite against pg16: 761 passed, 3 skipped, coverage 98%.
- 2026-11-25 (orchestrator): in_progress -> done
