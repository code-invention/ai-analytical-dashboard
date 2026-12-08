---
key: AIAD-397
type: task
title: Sync the TeamOS project link properties and show them per project on Client 360
status: backlog
parent: AIAD-17
labels:
  - backend
  - frontend
  - risk:high
  - sprint-3
estimate: M
rank: 4050
---
## Goal
The TeamOS sync stores the start date and the link properties of each project, and Client 360 shows them per project, as links only when the URL is http or https.

Brief: [docs/tasks/AIAD-397.md](../../tasks/AIAD-397.md) · Requirements: REQ-005, REQ-030, REQ-076, REQ-077 · Risk: risk:high · Estimate: M · Sprint: 3 (rank 4050) · Branch: `feat/AIAD-397-teamos-project-links` · Approx. lines: 350 · Tokens: ≈1.3M

## Areas likely touched
- `backend/src/aiad/connectors/teamos/mapping.py`
- `backend/src/aiad/connectors/teamos/core_mapping.py`
- `backend/src/aiad/model/core.py` (`Project`)
- new Alembic revision (the next free revision on `development` at build time; AIAD-201 and AIAD-377 also add migrations; one head only)
- `backend/src/aiad/dashboards/client360.py`
- `docs/api/openapi.yaml`
- `frontend/src/features/client360/`

## Acceptance checks
- Given a project row with PRD, Figma Design, GitHub Backend, GitHub Frontend, Project Board, Project Shared Folder, Teams Channel and Start Date, when the sync runs, then `core.project` holds the start date and the seven links (REQ-005).
- Given a link value that is not an http or https URL (for example `javascript:` or `file:`), then AIAD stores no value for it and Client 360 shows no link (REQ-005, REQ-030).
- Given Client 360, then each project shows its start date and one labelled link per stored URL (REQ-030).
- Given a personal OneDrive link (`-my.sharepoint.com/personal/`), then AIAD stores no value for it (REQ-077).
- Client 360 with the TeamOS card passes the axe-core suite with 0 serious or critical violations (REQ-076).
- End-to-end check: `cd backend && uv run pytest -q tests/connectors/teamos tests/api/test_client360.py && cd ../frontend && npx vitest run src/features/client360 && npx playwright test e2e/a11y.spec.ts`

## Dependencies
- AIAD-396

## Log
- 2026-12-08 (planner): created
- 2026-12-08 (planner): End-to-end check runs the Playwright axe spec too (PR #282 review finding 4)
