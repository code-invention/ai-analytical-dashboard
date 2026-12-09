---
key: AIAD-203
type: task
title: Build the TeamOS excluded-pages screen
status: in_progress
parent: AIAD-69
labels:
  - frontend
  - risk:medium
  - sprint-3
estimate: S
rank: 3130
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
