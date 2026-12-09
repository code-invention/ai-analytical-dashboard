---
key: AIAD-188
type: task
title: "External: Tech Lead decides after Sprint 1 whether the Claude and GitHub
  connectors ship"
status: ready
parent: AIAD-56
labels:
  - backend
  - risk:low
  - sprint-2
  - external
estimate: S
rank: 2380
---
## Goal
The Tech Lead decides go or no-go for REQ-044 and REQ-045 (Could) and the data grain and fields (OQ-29); access must exist by Sprint 2.

Brief: [docs/tasks/AIAD-188.md](../../tasks/AIAD-188.md) · Requirements: REQ-044, REQ-045 · Sprint: 2 · Owner: Tech Lead (external)

## Areas likely touched
- Decision recorded as a comment on this item and in `docs/open-questions.md` OQ-29

## Acceptance checks
- Go: the two connector tasks move to `ready`. No-go: they stay in backlog and a change request moves the criteria to "Deferred".

## Dependencies
- None.

## Log
- 2026-11-10 (planner): created
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (orchestrator): Tech Lead 2026-12-09: the Claude and GitHub connectors are not needed now (no-go for now). AIAD-189 and AIAD-190 leave sprint 3 and stay in the backlog. This item stays open until the Tech Lead decides go or a change request defers REQ-044 and REQ-045.
