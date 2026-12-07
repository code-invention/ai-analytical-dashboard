---
key: AIAD-348
type: task
title: "Fix the Clients empty state: registry clients come from an Admin, not
  from a TeamOS sync"
status: done
parent: AIAD-42
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: XS
rank: 324
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/268
---
## Goal
The empty state of the Clients page tells the user how clients get there today. Since AIAD-291, AIAD registry clients are created by an Admin from source records; no sync creates them. The current text "Clients appear after the first TeamOS sync." is wrong (seen on Dev, main session 2026-12-07: the list is empty because no registry client exists yet).

Brief: [docs/tasks/AIAD-348.md](../../tasks/AIAD-348.md) · Requirements: REQ-030 · Sprint: 2 (rank 324) · Branch: `fix/AIAD-348-clients-empty-state`

## Areas likely touched
- `frontend/src/features/client360/strings.ts` (`emptyBody`, line 55), the Clients list component that shows it, and its test (`clients-list.test.tsx`). The role check follows `frontend/src/components/shell/TopBar.tsx:12` (`user.roles.includes('admin')`).

## Acceptance checks
- Given no registry client, when an Admin opens the Clients page, then the empty state says that no clients exist yet and that an Admin creates them from a data source, with no link yet; AIAD-376 adds the link (REQ-030).
- Given no registry client, when a user without the Admin role opens the page, then the empty state says that an Admin must create clients first, with no link to an Admin page.
- The text names no TeamOS sync. The tests carry REQ-030 in the name.

## Dependencies
- none

## Log
- 2026-12-07 (orchestrator): created
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: in sprint 2 (rank 324) as part of the Data sources page; the link comes with AIAD-376.
- 2026-12-07 (planner): backlog -> ready
- 2026-12-07: ready -> in_progress
- 2026-12-07: in_progress -> in_review
- 2026-12-07 (orchestrator): in_review -> done
