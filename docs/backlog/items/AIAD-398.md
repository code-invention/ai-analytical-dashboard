---
key: AIAD-398
type: task
title: Show the project overview and the team table per TeamOS project on Client 360
status: backlog
parent: AIAD-42
labels:
  - backend
  - frontend
  - risk:high
  - sprint-3
estimate: M
rank: 4060
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/276
---
## Goal
The TeamOS sync stores a short Project Overview and the Team table (role, name, responsibilities) of each project page, and Client 360 shows them per project. No contact email is stored or shown.

Brief: [docs/tasks/AIAD-398.md](../../tasks/AIAD-398.md) · Requirements: REQ-005, REQ-030, REQ-077 · Risk: risk:high · Estimate: M · Sprint: 3 (rank 4060) · Branch: `feat/AIAD-398-teamos-overview-team` · Approx. lines: 380 · Tokens: ≈1.4M

## Areas likely touched
- `backend/src/aiad/connectors/teamos/connector.py`, `mapping.py`, `core_mapping.py`
- `backend/src/aiad/model/core.py` (`Project`)
- new Alembic revision (next free; expected 0040)
- `backend/src/aiad/dashboards/client360.py`, `docs/api/openapi.yaml`
- `frontend/src/features/client360/`
- `docs/architecture.md` §9 PII inventory, `backend/tests/compliance/pii_columns.yaml`

## Acceptance checks
- Given a project page with a "Project Overview" heading and paragraphs, when the sync runs, then `core.project.overview` holds that text cut to 300 characters (REQ-005).
- Given a "Team" table with the columns Role, Name, Responsibilities and Contact email, then AIAD stores role, name and responsibilities per row and no email anywhere in `raw`, `core` or the logs (REQ-005, REQ-077).
- Given Client 360, then each project shows the overview and a team table with three columns (REQ-030).
- End-to-end check: `cd backend && uv run pytest -q tests/connectors/teamos tests/api/test_client360.py tests/compliance && cd ../frontend && npx vitest run src/features/client360`

## Dependencies
- AIAD-397

## Log
- 2026-12-08 (planner): created
