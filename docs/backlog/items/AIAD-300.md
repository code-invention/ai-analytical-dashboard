---
key: AIAD-300
type: task
title: Replace the client UUID field in the dashboard filter bar with an
  accessible client select
status: done
parent: AIAD-39
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 2430
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/259
---
## Goal
The dashboard filter bar lets the user pick one or more clients by name from `GET /api/clients` in an accessible select (WCAG 2.1 AA, REQ-076), in place of the free-text client UUID field from AIAD-181 (PR #186). The filter still sends client IDs to `POST /api/query` (REQ-027).

Brief: [docs/tasks/AIAD-300.md](../../tasks/AIAD-300.md) · Requirements: REQ-027, REQ-076 · Sprint: 2 · Branch: `feat/AIAD-300-client-filter-select`

## Areas likely touched
- `frontend/src/features/dashboards/FilterBar.tsx`, `FilterBar.test.tsx`, `strings.ts`
- `frontend/src/features/dashboards/api.ts` (or a new `clients` query hook)

## Acceptance checks
- Given the client list from `GET /api/clients`, when I pick clients by name and apply, then every widget that supports the client dimension applies the filter with their IDs (REQ-027).
- Given only a keyboard and a screen reader, when I use the client select, then I can open it, search, pick and remove clients, and hear the selection (REQ-076).

## Dependencies
- AIAD-181
- AIAD-182
- AIAD-322

## Log
- 2026-12-03 (planner): created (sprint-2 review 2026-12-03 of AIAD-181, PR #186)
- 2026-12-03 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (planner): depends on AIAD-322 (Tech Lead 2026-12-04: UI design tasks go first; AIAD-322 restyles `FilterBar.tsx` first); ready -> backlog until they are done
- 2026-12-04 (planner): ready -> backlog
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-07 (frontend-engineer): ready -> in_progress
- 2026-12-07 (frontend-engineer): in_progress -> in_review
- 2026-12-07 (frontend-engineer): Out of scope note: filter not saved in URL or per user.
- 2026-12-07 (orchestrator): in_review -> done
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: the hand-built ARIA combobox (in place of the shadcn Popover and Command components) is accepted. The reuse of useClientList is accepted. The item stays done.
