---
key: AIAD-150
type: task
title: "External: management delivers the question set and approves the metric
  definitions by the end of Sprint 1"
status: ready
parent: AIAD-32
labels:
  - qa
  - risk:low
  - sprint-1
  - external
estimate: S
rank: 1470
---
## Goal
The COO delivers the Code Invention question set with expected answers (stored only in the Staging database, ADR-013) and approves the metric definitions in scope (billable ratio, pipeline, delivery health) in the metrics screen.

Brief: [docs/tasks/AIAD-150.md](../../tasks/AIAD-150.md) · Requirements: REQ-020, REQ-080 · Sprint: 1 · Owner: Management (COO) (external)

## Areas likely touched
- AIAD metrics screen (Staging); `app.eval_case` on Staging (management set task)

## Acceptance checks
- The question set exists by the end of Sprint 1.
- Each metric has an approved version or a recorded "draft" decision.

## Dependencies
- None.

## Log
- 2026-11-10 (planner): created
- 2026-11-17 (claude-code): backlog -> ready (dependencies done)
- 2026-11-30 (planner): Brief narrowed for the MOCO scope (Management 2026-11-30): see the Scope note in docs/tasks/AIAD-150.md.
