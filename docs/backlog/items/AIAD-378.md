---
key: AIAD-378
type: task
title: Show the standard dashboards state with "Try again" on the Data sources page
status: done
parent: AIAD-359
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: S
rank: 330
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/305
---
## Goal
The Data sources page says whether the standard dashboards exist, and offers "Try again" when AIAD could not create them.

Brief: [docs/tasks/AIAD-378.md](../../tasks/AIAD-378.md) · Requirements: REQ-094, REQ-076 · Risk: risk:low · Estimate: S · Sprint: 2 (rank 330) · Branch: `feat/AIAD-378-standard-dashboards-state` · Approx. lines: 120 · Tokens: ≈0.5M

## Areas likely touched
- `docs/api/openapi.yaml`
- `frontend/src/routes/admin/data-sources.tsx`

## Acceptance checks
- Given each state, then the matching text shows; given `failed`, then "Try again" calls retry and the text changes to the pending text (REQ-094).
- End-to-end check: `cd frontend && npm test -- src/features/data-sources`

## Dependencies
- AIAD-377
- AIAD-202

## Log
- 2026-12-07 (planner): created
- 2026-12-08 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-08 (frontend-engineer): ready -> in_review
- 2026-12-09: in_review -> done
