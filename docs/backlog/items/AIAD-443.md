---
key: AIAD-443
type: bug
title: Share the standard dashboards at a tenant switch too, and delete only own
  rows in the share test teardown
status: done
parent: AIAD-359
labels:
  - backend
  - risk:high
  - sprint-3
estimate: S
rank: 2908.7
pr: "355"
---
Environment: dev; `development` at 0f056c97 (AIAD-386 merged in PR #332)

## Steps to reproduce
1. Use a synthetic user who is in two mapped tenants and has the `management` role in both. Both tenants have the standard dashboards.
2. Sign in. The session starts in tenant A.
3. Switch to tenant B (`PUT /api/me/active-tenant`, `switch_tenant` in `backend/src/aiad/auth/roles.py`).
4. Open the dashboards list.

## Expected / Actual
Expected: the user sees the standard dashboards of tenant B as shared, as in tenant A (REQ-094).
Actual: the share runs only in `create_login_session` (`backend/src/aiad/auth/session.py`, line 161), for the tenant of the sign-in. `switch_tenant` does not call `app.share_prebuilt_dashboards()`, so the user never gets the dashboards of tenant B.

Also (test hygiene): the fixture teardown of `backend/tests/auth/test_share_prebuilt.py` (line 92) deletes every user with `entra_object_id LIKE 'system:%'` in every tenant, and through the cascade their dashboards. Other modules that use the same database (`tests/dashboards/test_prebuilt.py`, `tests/admin/test_prebuilt_dashboards.py`) can then fail when the test order changes.

Severity: major (a Management user of a second tenant has no standard dashboards there; REQ-094 is not met for that tenant)

Linked story: AIAD-359, requirements: REQ-094, REQ-052, REQ-051

Source: PR #332 review (APPROVE on 4bbb43dd), finding 1 (and its `Tech Lead check:` line) and finding 2.

Brief: [docs/tasks/AIAD-443.md](../../tasks/AIAD-443.md) · Risk: risk:high (tenant switch and sharing by role: auth) · Estimate: S (≈150 lines, ≈0.6M tokens) · Sprint: 3 (rank 2908.7)

## Areas likely touched
- `backend/src/aiad/auth/session.py`, `backend/src/aiad/auth/roles.py`
- `backend/tests/auth/test_share_prebuilt.py`

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created from the PR #332 review
- 2026-12-09 (planner): backlog -> ready
- 2026-12-09 (planner): backlog -> ready by hand: a bug with a brief and no open dependency; promote moves only tasks.
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (backend-engineer): in_progress -> in_review
- 2026-12-09 (orchestrator): in_review -> done
