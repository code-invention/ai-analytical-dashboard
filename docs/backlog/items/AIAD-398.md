---
key: AIAD-398
type: task
title: Show the overview, success criteria and business value per TeamOS project
  on Client 360
status: backlog
parent: AIAD-42
labels:
  - backend
  - frontend
  - risk:high
  - sprint-3
estimate: M
rank: 4060
---
## Goal
The TeamOS sync stores the "Project Overview", "Success Criteria" and "Business Value / Why This Project Exists" sections of each project page, and Client 360 shows them per project.

Brief: [docs/tasks/AIAD-398.md](../../tasks/AIAD-398.md) · Requirements: REQ-005, REQ-030, REQ-076, REQ-077 · Risk: risk:high · Estimate: M · Sprint: 3 (rank 4060) · Branch: `feat/AIAD-398-teamos-page-sections` · Approx. lines: 340 · Tokens: ≈1.3M

## Areas likely touched
- `backend/src/aiad/connectors/teamos/connector.py`, `mapping.py`, `core_mapping.py`
- `backend/src/aiad/model/core.py` (`Project`)
- new Alembic revision (the next free revision on `development` at build time; AIAD-201 and AIAD-377 also add migrations; one head only)
- `backend/src/aiad/dashboards/client360.py`, `docs/api/openapi.yaml`
- `frontend/src/features/client360/`
- `docs/architecture.md` §9 PII inventory, `backend/tests/compliance/pii_columns.yaml`

## Acceptance checks
- Given a project page with a "Project Overview" heading and 600 characters of text, when the sync runs, then `core.project.overview` holds at most 300 characters of that text (REQ-005).
- Given "Success Criteria" and "Business Value / Why This Project Exists" sections, then both are stored, each at most 500 characters (REQ-005).
- Given Client 360, then each project shows the three sections as plain text (REQ-030).
- Client 360 with the TeamOS card and the three sections passes the axe-core suite of AIAD-187 (Chromium and Firefox) with 0 serious or critical violations, and a keyboard-only walk through the new sections passes (REQ-076).
- End-to-end check: `cd backend && uv run pytest -q tests/connectors tests/api/test_client360.py tests/compliance && cd ../frontend && npx vitest run src/features/client360 && npx playwright test e2e/a11y.spec.ts`

## Dependencies
- AIAD-397

## Log
- 2026-12-08 (planner): created
- 2026-12-08 (planner): Tech Lead added Success Criteria and Business Value; team table split to AIAD-399
- 2026-12-08 (planner): axe acceptance check added; End-to-end check runs the Playwright axe spec too (PR #282 review finding 4)
