---
key: AIAD-202
type: task
title: "Build the Data sources page: Admin sidebar entry, route and one card per
  source"
status: done
parent: AIAD-364
labels:
  - frontend
  - risk:medium
  - sprint-2
estimate: M
rank: 319
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/289
---
## Goal
An Admin opens "Data sources" from the sidebar and sees one card each for MOCO, TeamOS, Jira and HubSpot with the status, the last successful sync, the record counts and the first-import state. A non-Admin sees no entry and gets the no-access page.

Brief: [docs/tasks/AIAD-202.md](../../tasks/AIAD-202.md) · Requirements: REQ-087, REQ-088, REQ-058, REQ-053, REQ-076 · Risk: risk:medium · Estimate: M · Sprint: 2 (rank 319) · Branch: `feat/AIAD-202-data-sources-page` · Approx. lines: 380 · Tokens: ≈1.3M

## Areas likely touched
- `frontend/src/components/shell/nav.ts`
- `frontend/src/routes/admin/data-sources.tsx`
- `frontend/src/components/NoAccessPage.tsx`
- `frontend/src/features/data-sources/`
- `components/ui/card.tsx`

## Acceptance checks
- Given an Admin, then the sidebar shows "Data sources" and it opens the page; given a Management-only user, then no entry shows, and the route shows the no-access page (REQ-087).
- Given the overview fixtures for each status, then each card shows the matching text, icon, last sync and counts (REQ-088).
- Given a scheduled or running first import, then the card says so (REQ-088).
- End-to-end check: `cd frontend && npm test -- src/features/data-sources src/components/shell`

## Dependencies
- AIAD-201

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (planner): Scope note added for the MOCO scope (Management 2026-11-30): see docs/tasks/AIAD-202.md.
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: pulled into sprint 2 (rank 319) and widened to the Data sources page. Planner split: page, sidebar and cards here; dialog, steps, result line, Review clients, standard dashboards and Manage are their own tasks (AIAD-373, AIAD-374, AIAD-376, AIAD-378, AIAD-382).
- 2026-12-08 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-08: ready -> in_progress
- 2026-12-08: in_progress -> in_review
- 2026-12-08 (orchestrator): in_review -> done
