---
key: AIAD-143
type: task
title: Build the metrics screen with definition, version, status and approve action
status: done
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
- Given a draft metric, when a Management user selects "Approve", then the status shows "approved" with name and date. (The approver name moves to AIAD-263, Tech Lead decision "Option A", 2026-11-26; this task shows the approver ID and the date.)
- Given the screen, when axe-core runs, then no serious or critical violation (REQ-076).

## Dependencies
- AIAD-142
- AIAD-126

## Log
- 2026-11-10 (planner): created
- 2026-11-26 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-26: ready -> in_progress
- 2026-11-26 (orchestrator): in_progress -> in_review
- 2026-11-26 (planner): Tech Lead decision Option A (2026-11-26): the 'name' part of acceptance check 1 (status 'approved' with name and date) moves to AIAD-263 (backend returns approverName from app.user_account.display_name; screen shows it). AIAD-143 shows the approver ID and the date; do not tick the name part here.
- 2026-11-26 (orchestrator): in_review -> done
