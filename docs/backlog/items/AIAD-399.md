---
key: AIAD-399
type: task
title: Show the team table (all rows, no contact email) per TeamOS project on
  Client 360
status: backlog
parent: AIAD-42
labels:
  - backend
  - frontend
  - risk:high
  - sprint-3
estimate: M
rank: 4060.5
---
## Goal
The TeamOS sync stores every row of the "Team" table of each project page (role, name, responsibilities; client staff included), and Client 360 shows the table per project. AIAD does not store or show the contact email.

Brief: [docs/tasks/AIAD-399.md](../../tasks/AIAD-399.md) · Requirements: REQ-005, REQ-030, REQ-076, REQ-077 · Risk: risk:high · Estimate: M · Sprint: 3 (rank 4060.5, right after AIAD-398) · Branch: `feat/AIAD-399-teamos-team-table` · Approx. lines: 330 · Tokens: ≈1.3M

## Areas likely touched
- `backend/src/aiad/connectors/teamos/connector.py`, `mapping.py`, `core_mapping.py`
- `backend/src/aiad/model/core.py` (`Project`)
- new Alembic revision (the next free revision on `development` at build time; AIAD-201 and AIAD-377 also add migrations; one head only)
- `backend/src/aiad/dashboards/client360.py`, `docs/api/openapi.yaml`
- `frontend/src/features/client360/`
- `docs/architecture.md` §9 PII inventory (amend the row "TeamOS project team"), `backend/tests/compliance/pii_columns.yaml`, the never-store fixture

## Acceptance checks
- Given a "Team" table with rows for Code Invention staff and client staff, when the sync runs, then AIAD stores role, name and responsibilities of every row (REQ-005).
- Given a contact email column, then the never-store scan finds the email nowhere in `raw`, `core`, the index or the logs (REQ-077).
- Given Client 360, then each project shows a three-column team table and no email (REQ-030).
- Client 360 with the TeamOS card and the team table passes the axe-core suite of AIAD-187 (Chromium and Firefox) with 0 serious or critical violations, and a keyboard-only walk through the team table passes (REQ-076).
- End-to-end check: `cd backend && uv run pytest -q tests/connectors tests/api/test_client360.py tests/compliance && cd ../frontend && npx vitest run src/features/client360 && npx playwright test e2e/a11y.spec.ts`

## Dependencies
- AIAD-398

## Log
- 2026-12-08 (planner): created
- 2026-12-08 (planner): axe acceptance check added; End-to-end check runs the Playwright axe spec too (PR #282 review finding 4)
