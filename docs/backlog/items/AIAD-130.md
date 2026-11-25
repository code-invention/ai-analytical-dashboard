---
key: AIAD-130
type: task
title: "Build the source HTTP client: GET only, rate budgets, 429 handling and a
  call recorder"
status: done
parent: AIAD-23
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1270
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/89
---
## Goal
One `SourceClient` (httpx) that allows only GET (and the documented read-only POST search endpoints listed per source), reads remaining-request headers, slows down under the reserve, uses at most `SOURCE_QUOTA_SHARE` (0.5) of the remaining quota (MOCO max 60 per 2 minutes), waits `Retry-After` on 429 without failing, persists budgets to `app.source_budget`, and a test recorder that fails on any write method.

Brief: [docs/tasks/AIAD-130.md](../../tasks/AIAD-130.md) · Requirements: REQ-011, REQ-067, REQ-002 · Sprint: 1 · Branch: `feat/AIAD-130-source-http-client-budgets`

## Areas likely touched
- `backend/src/aiad/sync/http.py`, `sync/budget.py`
- `backend/migrations/versions/0008_source_budget.py`
- `backend/tests/sync/test_http.py`, `backend/tests/sync/recorder.py`

## Acceptance checks
- Given a 429 with `Retry-After: 3`, when the client gets it, then it waits 3 s and retries, and the run is not failed (REQ-011).
- Given a PUT, PATCH, POST (not allow-listed) or DELETE, when a connector calls it, then the client raises before sending (REQ-067).
- Given MOCO, when backfill and incremental run together, then the client sends at most 60 requests per 2 minutes per tenant.
- Given a base URL `https://10.0.0.1`, when saved, then it is rejected.

## Dependencies
- AIAD-127

## Log
- 2026-11-10 (planner): created
- 2026-11-10 (orchestrator): risk:medium -> risk:high (PR #6 review round 1: data migration, personal data or production config)
- 2026-11-24 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-24: ready -> in_progress
- 2026-11-24 (orchestrator): The caller (connector or sync run) must treat RateLimitedError as 'retry later' and must not fail the run (REQ-011).
- 2026-11-24 (orchestrator): Connector tasks must share one RequestBudget per (tenant, source) across backfill and incremental (build it with budget_for(settings, ...)), and the connector save API must call validate_base_url before it stores a base URL.
- 2026-11-24 (orchestrator): 2026-11-24 Tech Lead: the 400-line limit is waived for this task (718 changed lines, about half tests).
- 2026-11-24 (orchestrator): 2026-11-24 Migration order: AIAD-130 keeps 0009 and merges before AIAD-128 PR-A (0010).
- 2026-11-24 (orchestrator): in_progress -> done
- 2026-11-24 (orchestrator): PR #89: code-reviewer APPROVE on 0fec8ef, CI green. Low findings handled in the close commit; the admin_read policy test on app.source_budget moved to AIAD-131.
