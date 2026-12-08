---
key: AIAD-191
type: task
title: "Build the client mapping screen, part 1: link suggestions with confirm
  and reject"
status: done
parent: AIAD-29
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 331
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/284
---
## Goal
An Admin opens the client mapping screen, sees the client link suggestions with reason and confidence, and confirms or rejects them. Part 1 of 2 (Tech Lead 2026-12-08: the task is too large for one PR). Part 2 is AIAD-402 (the AIAD clients table and "Create client" from an unlinked record) and AIAD-406 (the rename and delete dialogs).

Brief: [docs/tasks/AIAD-191.md](../../tasks/AIAD-191.md) · Requirements: REQ-017, REQ-076 · Risk: risk:low · Estimate: M · Sprint: 2 (rank 331) · Branch: `feat/AIAD-191-client-mapping-screen` · Approx. lines: 380 · Tokens: ≈1.3M

**Scope (part 1, Tech Lead 2026-12-08):** the route, the API hooks, the suggestions table with Confirm and Reject, the Admin guard, and the axe route entry. The registry client actions moved to AIAD-402 and AIAD-406.

## Areas likely touched
- `frontend/src/routes/admin/mapping/clients.tsx` (new route, Admin guard)
- `frontend/src/router.tsx`
- `frontend/src/features/mapping/` (`api.ts` hooks, `ClientMapping.tsx`, `strings.ts`, `mapping.test.tsx`)
- `frontend/e2e/a11y.spec.ts` (route entry)
- APIs used (no change): `backend/src/aiad/admin/links.py` (AIAD-157), `backend/src/aiad/admin/registry.py` (AIAD-291), `docs/api/openapi.yaml`

## Acceptance checks
- Given a signed-in Admin, when they open `/admin/mapping/clients`, then the screen shows the client link suggestions with the AIAD record, the source record, the reason and the confidence (REQ-017).
- Given a user without the Admin role, when they open the route, then the screen shows the "Only Admins" message, sends no `/api/admin` request and shows no suggestions (REQ-017).
- Given a suggestion, when the Admin confirms it, then it leaves the list and a message says that the record is linked to the client; a rejected one leaves the list (REQ-017).
- Given two suggestions that link two records of one source to one client, when the Admin confirms both, then both links are stored (REQ-017, many-to-many).
- Given a confirm or reject that answers 404 or 409, then the list reloads and a plain message explains it.
- The route is in the axe-core suite of AIAD-187 (Chromium and Firefox) with 0 serious or critical violations, and a keyboard-only walk through every new control passes (REQ-076).
- End-to-end check: `cd frontend && npm test -- src/features/mapping && npx playwright test e2e/a11y.spec.ts`

## Dependencies
- AIAD-157
- AIAD-139
- AIAD-291

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (planner): Brief narrowed for the MOCO scope (Management 2026-11-30): see the Scope note in docs/tasks/AIAD-191.md.
- 2026-12-02 (planner): Must also include the 'create AIAD record' actions from AIAD-291: create an AIAD client or project by name, create one from an unlinked source record, rename and delete (endpoints /api/admin/registry/*, see docs/tasks/AIAD-291.md). Add AIAD-291 as a dependency.
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: pulled into sprint 2 (rank 331, after the cut line at rank 328), at least the clients part. Planner split: clients here; projects AIAD-387 and people AIAD-388 in sprint 3.
- 2026-12-07 (planner): backlog -> ready
- 2026-12-08 (frontend-engineer): ready -> in_progress
- 2026-12-08 (frontend-engineer): in_progress -> in_review
- 2026-12-08 (orchestrator): in_review -> done
