---
key: AIAD-124
type: task
title: Map Entra groups to tenant roles, add GET /api/me, tenant switch and the
  group-map CLI
status: done
parent: AIAD-64
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1210
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/79
---
## Goal
At each login the `groups` claim maps through `app.tenant_group_map` to (tenant, role); users with no AIAD group get "no access"; `GET /api/me` returns the user, tenants, roles and active tenant; `PUT /api/me/active-tenant` switches tenant and rotates the session ID; `aiad tenant-groups set <tenant> <role> <group-object-id>` (server CLI, owner role) maintains the map.

Brief: [docs/tasks/AIAD-124.md](../../tasks/AIAD-124.md) · Requirements: REQ-052, REQ-051 · Sprint: 1 · Branch: `feat/AIAD-124-roles-from-entra-groups`

## Areas likely touched
- `backend/src/aiad/auth/roles.py`, `backend/src/aiad/api/me.py`, `backend/src/aiad/cli.py`
- `backend/tests/auth/test_roles.py`

## Acceptance checks
- Given a member of "AIAD Management – Code Invention", when the user signs in, then `/api/me` shows Management in Code Invention only (REQ-052).
- Given a user in no AIAD group, when the user signs in, then `/api/me` returns `{"access":"none"}` and data APIs return 403.
- Given a user in two tenants, when the user switches tenant, then the old session ID is invalid and the new one has the new active tenant (REQ-051).
- Given a group removed in Entra, when the user signs in again, then the role is gone.

## Dependencies
- AIAD-122

## Log
- 2026-11-10 (planner): created
- 2026-11-17 (orchestrator): Tech Lead decision 2026-11-17 (PR #47): read tenant_group_map at login before a tenant is set through a narrow SECURITY DEFINER function. It returns only the minimum columns, uses a fixed search_path, and grants EXECUTE only to the app role. Keep every tenant RLS policy strict; add no pre-login policy.
- 2026-11-23 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-24 (backend-engineer): ready -> in_review
- 2026-11-24 (orchestrator): 2026-11-24 Tech Lead: option (b) for the no-access case. The callback creates no session and sets a signed 10-minute __Host-aiad_noaccess cookie; GET /api/me then returns 200 {access: none}, data APIs return 403, signed-out stays 401. No schema change.
- 2026-11-24 (orchestrator): 2026-11-24 review: PR size 683 changed lines accepted by the reviewer (migration, guard and tests share one change). Open minor follow-ups from the APPROVE review: typed signed cookies (login vs no-access), logout clears the no-access mark, deterministic forged-MAC test plus tests for an expired mark and for login clearing the mark.
- 2026-11-24 (orchestrator): in_review -> done
