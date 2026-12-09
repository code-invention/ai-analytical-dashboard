---
key: AIAD-211
type: task
title: Add the tenant onboarding checklist that blocks real connections until complete
status: in_progress
parent: AIAD-97
labels:
  - backend
  - risk:high
  - sprint-3
estimate: M
rank: 3210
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
