---
key: AIAD-396
type: task
title: Show every TeamOS project of a client on Client 360, with a clear empty state
status: done
parent: AIAD-42
labels:
  - backend
  - frontend
  - risk:high
  - sprint-2
estimate: M
rank: 321.5
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/281
---
## Goal
Client 360 lists every TeamOS project whose Client property names the client (name, status, last-edited date, link to the project page), and the TeamOS card has a clear empty state.

Brief: [docs/tasks/AIAD-396.md](../../tasks/AIAD-396.md) · Requirements: REQ-030, REQ-005, REQ-077 · Risk: risk:high · Estimate: M · Sprint: 2 (rank 321.5, right after AIAD-372) · Branch: `fix/AIAD-396-client360-teamos-projects` · Approx. lines: 220 · Tokens: ≈1.3M

## Areas likely touched
- new Alembic revision `<rev>_v_client_360_teamos_projects.py` (the next free revision on `development` at build time; AIAD-201 and AIAD-377 also add migrations; one head only)
- `backend/src/aiad/dashboards/client360.py`
- `docs/api/openapi.yaml` (`Client360`)
- `frontend/src/features/client360/` (`api.ts`, `Client360View.tsx`, `strings.ts`, tests)
- `backend/tests/compliance/pii_columns.yaml`

## Acceptance checks
- Given an AIAD client linked to a TeamOS client that two project rows name, when Client 360 opens, then the TeamOS card lists both projects with name, status, last-edited date and a link to each project page (REQ-030).
- Given a linked TeamOS client that no project row names, then the card says that no TeamOS project names this client yet (REQ-030).
- Given a project of another client, then it does not show (REQ-030).
- End-to-end check: `cd backend && uv run pytest -q tests/api/test_client360.py tests/compliance && cd ../frontend && npx vitest run src/features/client360`

## Dependencies
- none

## Log
- 2026-12-08 (planner): created
- 2026-12-08 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-08: ready -> in_progress
- 2026-12-08: in_progress -> in_review
- 2026-12-08 (orchestrator): in_review -> done
