---
key: AIAD-143
type: task
title: Build the metrics screen with definition, version, status and approve action
status: in_review
parent: AIAD-32
labels:
  - frontend
  - risk:low
  - sprint-1
estimate: S
rank: 1400
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/108
---
## Goal
Management users read each metric (text, version, status, approver, date) and approve a draft; Admins create a new draft version.

Brief: [docs/tasks/AIAD-143.md](../../tasks/AIAD-143.md) · Requirements: REQ-020 · Sprint: 1 · Branch: `feat/AIAD-143-metrics-screen`

## Areas likely touched
- `frontend/src/routes/metrics.tsx`, `frontend/src/features/metrics/*`
- `frontend/src/features/metrics/metrics.test.tsx`

## Acceptance checks
- Given a draft metric, when a Management user selects "Approve", then the status shows "approved" with name and date.
- Given the screen, when axe-core runs, then no serious or critical violation (REQ-076).

## Dependencies
- AIAD-142
- AIAD-126

## Log
- 2026-11-10 (planner): created
- 2026-11-26 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-26: ready -> in_progress
- 2026-11-26 (orchestrator): in_progress -> in_review
