---
key: AIAD-348
type: task
title: "Fix the Clients empty state: registry clients come from an Admin, not
  from a TeamOS sync"
status: backlog
parent: AIAD-42
labels:
  - frontend
  - risk:low
estimate: XS
rank: 4050
---
## Goal
The empty state of the Clients page tells the user how clients get there today. Since AIAD-291, AIAD registry clients are created by an Admin from source records; no sync creates them. The current text "Clients appear after the first TeamOS sync." is wrong (seen on Dev, main session 2026-12-07: the list is empty because no registry client exists yet).

Brief: [docs/tasks/AIAD-348.md](../../tasks/AIAD-348.md) · Requirements: REQ-030 · Sprint: not planned (the Tech Lead assigns it) · Branch: `fix/AIAD-348-clients-empty-state`

## Areas likely touched
- `frontend/src/features/client360/strings.ts` (`emptyBody`, line 55), the Clients list component that shows it, and its test (`clients-list.test.tsx`). The role check follows `frontend/src/components/shell/TopBar.tsx:12` (`user.roles.includes('admin')`).

## Acceptance checks
- Given no registry client, when an Admin opens the Clients page, then the empty state says that an Admin creates clients from source records through the Admin registry API until the mapping screen (AIAD-191) ships, with no link: the frontend has no `/unlinked-records` route (REQ-030).
- Given no registry client, when a user without the Admin role opens the page, then the empty state says that an Admin must create clients first, with no link to an Admin page.
- The text names no TeamOS sync. The tests carry REQ-030 in the name.

## Dependencies
- none

## Log
- 2026-12-07 (orchestrator): created
