---
key: AIAD-258
type: task
title: "Docs: run the Entra group-map command with the deployed IMAGE_TAG; group
  naming AIAD-<Tenant>-<Role>"
status: in_progress
parent: AIAD-62
labels:
  - docs
  - risk:low
  - sprint-1
estimate: S
rank: 1535
---
## Goal
The Entra group-map command in `backend/README.md` works when IT Operations runs it by hand, and the docs use the group naming convention `AIAD-<Tenant>-<Role>`. Tech Lead decision 2026-11-24. Brief: [docs/tasks/AIAD-258.md](../../tasks/AIAD-258.md) · Sprint: 1 · Branch: `docs/AIAD-258-group-map-docs`

## Areas likely touched
- `backend/README.md`, `docs/architecture.md` (OQ-11), `docs/tasks/AIAD-225.md`, `docs/backlog/items/AIAD-225.md`, `docs/backlog/items/AIAD-64.md`, `docs/backlog/items/AIAD-124.md`, `docs/tasks/AIAD-124.md`

## Acceptance checks
- The README command sets `IMAGE_TAG` to the deployed SHA and says how to find it on the VM.
- Future-tense docs use `AIAD-<Tenant>-<Role>`; history log lines are unchanged, with a new log line where needed.

## Dependencies
None.

## Log
- 2026-11-24 (orchestrator): created
- 2026-11-24 (orchestrator): backlog -> in_progress
