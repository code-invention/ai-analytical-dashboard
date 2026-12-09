---
key: AIAD-203
type: task
title: Build the TeamOS excluded-pages screen
status: done
parent: AIAD-69
labels:
  - frontend
  - risk:medium
  - sprint-3
estimate: S
rank: 3130
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/325
---
## Goal
Admins list, add (page URL or ID) and remove excluded pages; the screen says that existing data goes at the next reconciliation.

Brief: [docs/tasks/AIAD-203.md](../../tasks/AIAD-203.md) · Requirements: REQ-057 · Sprint: 3 · Branch: `feat/AIAD-203-excluded-pages-screen`

## Areas likely touched
- `frontend/src/routes/admin/excluded-pages.tsx`, test file

## Acceptance checks
- Given a page added, when saved, then it appears in the list with the note (REQ-057).

## Dependencies
- AIAD-135
- AIAD-126

## Log
- 2026-11-10 (planner): created
- 2026-12-09 (frontend-engineer): backlog -> in_progress
- 2026-12-09 (frontend-engineer): in_progress -> in_review
- 2026-12-09 (frontend-engineer): PR 325 is about 450 changed lines, over the 400 aim. Code is about 245 lines (ExcludedPages 136, api 51, strings 27, route 20, router and nav 12). Tests are about 205 lines (Vitest 139, Playwright 66). The tests stay. The screen needs the form, the table and the loading, empty and error states in one PR, so I did not split it.
- 2026-12-09 (orchestrator): Size: the PR is about 640 changed lines after two review rounds (about 320 code and strings, about 320 tests), because round 2 added the Remove confirmation. The Orchestrator accepts it as one PR; no split.
- 2026-12-09 (orchestrator): in_review -> done
