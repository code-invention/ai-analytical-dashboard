---
key: AIAD-191
type: task
title: Build the client/project mapping screen and the people mapping screen
status: backlog
parent: AIAD-29
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: M
rank: 3010
---
## Goal
Admins see suggestions with reason and confidence, confirm or reject them, link several records of one source to a client, and see unmatched people with a manual override form.

Brief: [docs/tasks/AIAD-191.md](../../tasks/AIAD-191.md) · Requirements: REQ-017, REQ-018 · Sprint: 3 · Branch: `feat/AIAD-191-mapping-screens`

## Areas likely touched
- `frontend/src/routes/admin/mapping.tsx`, `frontend/src/routes/admin/people.tsx`, `frontend/src/features/mapping/*`
- tests next to the components

## Acceptance checks
- Given a suggestion, when the Admin confirms it, then it leaves the list and shows as linked (REQ-017).
- Given an unmatched person, when the Admin sets identities, then the person leaves the unmatched list (REQ-018).
- Keyboard only: all actions work with visible focus (REQ-076).

## Dependencies
- AIAD-157
- AIAD-139
- AIAD-291

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (planner): Brief narrowed for the MOCO scope (Management 2026-11-30): see the Scope note in docs/tasks/AIAD-191.md.
- 2026-12-02 (planner): Must also include the 'create AIAD record' actions from AIAD-291: create an AIAD client or project by name, create one from an unlinked source record, rename and delete (endpoints /api/admin/registry/*, see docs/tasks/AIAD-291.md). Add AIAD-291 as a dependency.
