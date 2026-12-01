---
key: AIAD-267
type: task
title: Add the aiad moco-areas CLI to show and set the per-tenant MOCO area config
status: done
parent: AIAD-264
labels:
  - backend
  - risk:high
  - sprint-1
estimate: S
rank: 1060
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/127
---
## Goal
`aiad moco-areas show <tenant>` lists every MOCO area with on or off; `aiad moco-areas set <tenant> --on ... --off ...` changes the area config of one tenant as `aiad_owner`.

Brief: [docs/tasks/AIAD-267.md](../../tasks/AIAD-267.md) · Requirements: REQ-086 · Sprint: 1 · Branch: `feat/AIAD-267-moco-areas-cli`

## Areas likely touched
- `backend/src/aiad/cli.py`, `backend/src/aiad/connectors/moco/areas.py`
- `backend/tests/connectors/moco/test_areas_cli.py`

## Acceptance checks
- Given no config, when `show` runs, then users, absences and time entries are on and the other six areas are off (REQ-086).
- Given `set` for one tenant, when another tenant's config is read, then it did not change.

## Dependencies
- AIAD-266

## Log
- 2026-11-30 (planner): created
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-01: ready -> in_progress
- 2026-12-01 (orchestrator): in_progress -> in_review
- 2026-12-01 (orchestrator): in_review -> done
