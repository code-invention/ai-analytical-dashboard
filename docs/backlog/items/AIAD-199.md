---
key: AIAD-199
type: task
title: Build the upload and mapping confirmation screens and the dataset widget source
status: ready
parent: AIAD-58
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: M
rank: 3090
---
## Goal
Management users upload a file, review and edit the proposed column names and types, drop columns, see never-store warnings, confirm, and pick the dataset as a widget source.

Brief: [docs/tasks/AIAD-199.md](../../tasks/AIAD-199.md) · Requirements: REQ-046, REQ-047, REQ-049 · Sprint: 3 · Branch: `feat/AIAD-199-upload-mapping-ui`

## Areas likely touched
- `frontend/src/routes/uploads.tsx`, `frontend/src/features/uploads/*`
- tests next to the components

## Acceptance checks
- Given a too-large file, when chosen, then a clear message shows (REQ-046).
- Given a proposal, when I edit and confirm, then the mapping saves (REQ-047).
- Given a mapped dataset, when adding a widget, then it is selectable (REQ-049).

## Dependencies
- AIAD-197
- AIAD-180

## Log
- 2026-11-10 (planner): created
- 2026-12-09 (planner): brief names the design boards and the accessibility rule under Constraints (sprint-3 planning)
- 2026-12-09: backlog -> ready (dependencies done)
- 2026-12-10 (planner): Tech Lead decision 2026-12-10 (in person): REQ-077. When a user keeps an upload column that is flagged as never-store, the screen shows a warning. AIAD does not refuse the mapping and the screen does not block Confirm (backend: PR #380, `warnings` in the confirm response).
