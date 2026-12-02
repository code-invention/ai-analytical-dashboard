---
key: AIAD-169
type: task
title: Enforce monthly AI token and cost caps per tenant in the guard node and
  add the caps API
status: done
parent: AIAD-72
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2190
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/173
---
## Goal
`app.ai_cap` per tenant; `GET/PUT /api/admin/ai-caps`; the `guard` node reads month-to-date tokens and cost from `app.audit_event` (cached for one minute); at 80% Admins see a warning flag; at 100% the API returns 429 problem details and does not call the provider.

Brief: [docs/tasks/AIAD-169.md](../../tasks/AIAD-169.md) · Requirements: REQ-060, REQ-081 · Sprint: 2 · Branch: `feat/AIAD-169-ai-caps-guard`

## Areas likely touched
- `backend/src/aiad/agent/guard.py`, `backend/src/aiad/admin/ai_caps.py`
- `backend/migrations/versions/0020_ai_cap.py`
- `backend/tests/agent/test_caps.py`

## Acceptance checks
- Given a tenant at its cap, when a user asks, then AIAD returns 429 with a clear "monthly limit reached" message and the provider mock gets no call (REQ-060, REQ-081).
- Given a new cap, when saved, then the next question uses it.

## Dependencies
- AIAD-161
- AIAD-160

## Log
- 2026-11-10 (planner): created
- 2026-11-10 (orchestrator): risk:medium -> risk:high (PR #6 review round 1: data migration, personal data or production config)
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02 (backend-engineer): ready -> in_progress
- 2026-12-02 (backend-engineer): in_progress -> in_review
- 2026-12-02 (orchestrator): in_review -> done
