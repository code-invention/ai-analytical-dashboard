---
key: AIAD-211
type: task
title: Add the tenant onboarding checklist that blocks real connections until complete
status: done
parent: AIAD-97
labels:
  - backend
  - risk:high
  - sprint-3
estimate: M
rank: 3210
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/408
---
## Goal
`GET/PUT /api/admin/onboarding-checklist` (named contact, connected sources list, Entra groups mapped, excluded-pages list); while incomplete, saving credentials or enabling a connector for that tenant returns 409; completing it sets the tenant status `live`; onboarding needs configuration only.

Brief: [docs/tasks/AIAD-211.md](../../tasks/AIAD-211.md) · Requirements: REQ-085, REQ-051, REQ-066 · Sprint: 3 · Branch: `feat/AIAD-211-tenant-onboarding-checklist`

## Areas likely touched
- `backend/src/aiad/admin/onboarding.py`
- `backend/migrations/versions/<NNNN>_onboarding_checklist.py` (new; `<NNNN>` is the next free revision; `/sprint` gives the number in the delegation message)
- `backend/tests/admin/test_onboarding.py`
- `docs/runbook/onboarding.md` (configuration steps)

## Acceptance checks
- Given a missing checklist item, when an Admin saves credentials for that tenant, then 409 (REQ-085).
- Given a complete checklist, when the tenant onboards, then no code change or release is needed.
- Given the new tenant, when the isolation suite runs, then it includes the tenant and finds no foreign row (REQ-066).

## Dependencies
- AIAD-131
- AIAD-135
- AIAD-169
- AIAD-120
- AIAD-201
- AIAD-370
- AIAD-375
- AIAD-377

## Log
- 2026-11-10 (planner): created
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: Q6 (a): stays in sprint 3. Planner: scope widened with the REQ-085 changes of 2026-12-07 (data steps, live tenant migration).
- 2026-12-09 (planner): fixed migration number replaced with the next free revision; approval wording updated to the code-host merge checklist (ADR-014 as amended) (sprint-3 planning)
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (orchestrator): Decision 2026-12-09 (Orchestrator under the standing instruction): (1) One guard, ensure_onboarded in admin/onboarding.py, returns 409 (problem+json, openItems keys only) while app.tenant.status is not live. Guarded: POST connect, PUT {source} with enabled true, POST resume, Notion OAuth start and callback. Read, pause and remove stay open. The credentials PUT no longer exists. (2) Entra groups item is computed from app.tenant_group_map (Admin and Management group both present); the CLI writes the map. Contact, planned sources and an excluded-pages review flag are stored in app.onboarding_checklist (RLS, Admin only). (3) Completion sets completed_at, calls SECURITY DEFINER app.complete_onboarding() (status live) and writes audit onboarding.completed in the same transaction. (4) The checklist never re-opens: a save that would clear an item answers 422, status stays live, so a live tenant is never locked out. (5) Migration 0056 marks every tenant with a connector row, and every live tenant, complete and live; no tenant is named. (6) Size: about 940 changed lines against the 400 aim, of which about 360 are source and migration, the rest tests and docs; one PR kept.
- 2026-12-10 (orchestrator): in_progress -> in_review
- 2026-12-10 (orchestrator): Branch merged with development (predecessors 197-209 squash-merged; development side taken, AIAD-211 commits reapplied). Migration 0056 on head 0055. Size ~940 lines kept whole (Orchestrator decision, PR #408).
- 2026-12-10 (orchestrator): Amends Orchestrator decision 5: the 0056 backfill sets a tenant live only when it has a connector_credential row (stored access) or is already live. A bare connector row does not count: it holds no access, and REQ-051 says tenants hold no real data before onboarding. A backfilled tenant is live with complete:false until its Admin fills the four items, and connect works for it. Brief and code now agree.
- 2026-12-10 (orchestrator): Close (#408): review 4 APPROVE on 5ec5b6c6. Follow-ups for the planner: completed_at is committed when complete_onboarding() returns false, so a tenant can stay onboarding (retry completion while not live); architecture.md aiad_app row should name EXECUTE app.complete_onboarding(); reviewClients href (AIAD-212 maps keys to routes); first-save lock when no row; NUL chars in contact fields give 500; upload route not guarded (REQ-051).
- 2026-12-10 (orchestrator): in_review -> done
