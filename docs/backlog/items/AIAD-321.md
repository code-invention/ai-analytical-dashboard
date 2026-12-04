---
key: AIAD-321
type: task
title: Add a Clients list page that opens Client 360, with a Clients item in the
  sidebar
status: done
parent: AIAD-42
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: S
rank: 2121
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/227
---
## Goal
Management users reach Client 360 from the sidebar: a "Clients" nav item opens `/clients`, a searchable table of the tenant's clients; a row opens `/clients/<id>`. Today Client 360 has no entry point in the UI.

Brief: [docs/tasks/AIAD-321.md](../../tasks/AIAD-321.md) · Requirements: REQ-030, REQ-076 · Sprint: 2 · Branch: `feat/AIAD-321-clients-list`

## Areas likely touched
- new `frontend/src/routes/clients/index.tsx`, `frontend/src/router.tsx` (route tree), `frontend/src/features/client360/api.ts` (a `useClientList(q)` hook), `frontend/src/features/client360/strings.ts`, `frontend/src/components/shell/nav.ts`, new `frontend/src/features/client360/clients-list.test.tsx`, new `frontend/e2e/screens/aiad-321.spec.ts`.

## Acceptance checks
- Given a Management user, when they open "Clients" in the sidebar, then `/clients` lists the clients of the active tenant and a row opens Client 360 (REQ-030).
- Given a search text, when the user types, then the list shows only the matching clients (server `q`).
- Given a non-Management user, when the sidebar renders, then it has no "Clients" item.

## Dependencies
- AIAD-313
- AIAD-314
- AIAD-318

## Log
- 2026-12-04 (planner): created (Tech Lead request 2026-12-04: UI from the design boards and real data on Dev, docs/plan.md §13)
- 2026-12-04 (planner): brief updated: board screenshot files in docs/design/boards/ for the screenshot check (Tech Lead, docs/plan.md §13)
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (frontend-engineer): ready -> in_progress
- 2026-12-04 (frontend-engineer): in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
