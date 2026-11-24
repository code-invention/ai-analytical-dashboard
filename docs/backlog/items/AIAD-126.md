---
key: AIAD-126
type: task
title: Add login redirect, no-access page, tenant switch and sign-out to the frontend
status: done
parent: AIAD-62
labels:
  - frontend
  - risk:high
  - sprint-1
estimate: M
rank: 1230
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/83
---
## Goal
The SPA redirects to `/api/auth/login?returnTo=<path>` on 401, shows a "no access" page for users without a role, shows the active tenant in the header with a switch for multi-tenant users, sends the CSRF header on every state-changing call, and offers sign-out.

Brief: [docs/tasks/AIAD-126.md](../../tasks/AIAD-126.md) · Requirements: REQ-050, REQ-051, REQ-052, REQ-054 · Sprint: 1 · Branch: `feat/AIAD-126-frontend-login-tenant-switch`

## Areas likely touched
- `frontend/src/api/client.ts` (fetch wrapper: 401 handling, CSRF header)
- `frontend/src/routes/no-access.tsx`, `frontend/src/components/TenantSwitch.tsx`
- `frontend/e2e/auth.spec.ts` (mocked API)

## Acceptance checks
- Given a 401 from the API, when any page loads, then the browser goes to the login URL with the current path as `returnTo`.
- Given a user in two tenants, when the user picks the other tenant, then the header shows it and data reloads.

## Dependencies
- AIAD-124
- AIAD-105

## Log
- 2026-11-10 (planner): created
- 2026-11-24 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-24: ready -> in_progress
- 2026-11-24: in_progress -> in_review
- 2026-11-24 (orchestrator): in_review -> done
