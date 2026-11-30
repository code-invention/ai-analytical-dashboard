---
key: AIAD-149
type: task
title: "External: IT Operations memory review after the first Sprint 1 backfill
  (Gate 2 decision 1)"
status: ready
parent: AIAD-96
labels:
  - devops
  - risk:high
  - sprint-1
  - external
estimate: S
rank: 1460
---
## Goal
IT Operations reviews CPU and memory of the shared VM after the first real backfill and decides whether Production stays on the shared VM with its memory reservation or moves to its own VM before go-live.

Brief: [docs/tasks/AIAD-149.md](../../tasks/AIAD-149.md) · Requirements: REQ-084, REQ-073 · Sprint: 1 · Owner: IT Operations (external)

## Areas likely touched
- VM metrics; result recorded as a comment on this item and, if the limits change, in `deploy/README.md`

## Acceptance checks
- The decision and the new limits (if any) are recorded before Sprint 3 starts.

## Dependencies
- AIAD-137

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (orchestrator): backlog -> ready (dependencies done)
