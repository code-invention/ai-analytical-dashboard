---
key: AIAD-123
type: task
title: Add logout, session idle and absolute expiry, and CSRF double-submit with
  Origin check
status: done
parent: AIAD-80
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1200
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/72
---
## Goal
`POST /api/auth/logout` deletes the server session; sessions expire after 60 minutes idle and 8 hours absolute (`SESSION_IDLE_MINUTES`, `SESSION_ABSOLUTE_HOURS`); `GET /api/auth/csrf` issues a token signed with `SESSION_SECRET`; every state-changing request needs a matching `X-CSRF-Token` header and an allowed `Origin`.

Brief: [docs/tasks/AIAD-123.md](../../tasks/AIAD-123.md) · Requirements: REQ-050, REQ-068 · Sprint: 1 · Branch: `feat/AIAD-123-logout-expiry-csrf`

## Areas likely touched
- `backend/src/aiad/auth/csrf.py`, `auth/session.py`, `auth/routes.py`
- `backend/tests/auth/test_session.py`, `test_csrf.py`

## Acceptance checks
- Given a signed-in user, when the user signs out, then the session row is gone and the old cookie gets 401 (REQ-050).
- Given a POST, PUT or DELETE without a valid CSRF token or with a foreign Origin, when it reaches the API, then AIAD returns 403 (REQ-068).
- Given 61 idle minutes or 8 hours since login, when the next request arrives, then AIAD returns 401.

## Dependencies
- AIAD-122

## Log
- 2026-11-10 (planner): created
- 2026-11-23 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-23 (backend-engineer): ready -> in_progress
- 2026-11-23 (backend-engineer): in_progress -> in_review
- 2026-11-24 (orchestrator): in_review -> done
