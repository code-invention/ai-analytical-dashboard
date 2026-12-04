---
key: AIAD-326
type: task
title: "Turn Home into a landing page: freshness, start cards, recent dashboards
  and conversations"
status: done
parent: AIAD-95
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: S
rank: 2132
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/241
---
## Goal
Home is a useful start page: a greeting header with the tenant name, three start cards (Management Overview, Dashboards, Ask AI), a data freshness card per source, recent dashboards and recent conversations. Today Home shows "Welcome to AIAD" and a database check line from the walking skeleton.

Brief: [docs/tasks/AIAD-326.md](../../tasks/AIAD-326.md) · Requirements: REQ-083, REQ-013, REQ-076 · Sprint: 2 · Branch: `feat/AIAD-326-home-landing`

## Areas likely touched
- `frontend/src/routes/index.tsx`, new `frontend/src/features/home/HomePage.tsx` and `frontend/src/features/home/strings.ts` (new strings here, not in `src/strings.ts`), new `frontend/src/features/home/home.test.tsx`, `frontend/e2e/shell.spec.ts` and `frontend/e2e/skeleton.spec.ts` (only if the heading or status text moves), new `frontend/e2e/screens/aiad-326.spec.ts`.

## Acceptance checks
- Given a Management user with dashboards and conversations, when Home opens, then it shows the greeting, the three start cards, the freshness card and the two recent lists with links (REQ-083, REQ-013).
- Given a user who is not Management or Admin, when Home opens, then it shows no Management Overview card and no freshness card.
- Given no dashboards and no conversations, when Home opens, then each list shows its compact empty state with an action.
- Given the walking-skeleton E2E, when it runs, then it still proves the web → API → database path.

## Dependencies
- AIAD-313
- AIAD-314

## Log
- 2026-12-04 (planner): created (Tech Lead request 2026-12-04: UI from the design boards and real data on Dev, docs/plan.md §13)
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (planner): brief updated: board screenshot files in docs/design/boards/ for the screenshot check (Tech Lead, docs/plan.md §13)
- 2026-12-04 (frontend-engineer): ready -> in_progress
- 2026-12-04 (frontend-engineer): in_progress -> in_review
- 2026-12-04: Follow-up: deep link from a recent conversation row to that conversation (chat page has no per-session route yet); rows are plain text until then.
- 2026-12-04 (orchestrator): in_review -> done
