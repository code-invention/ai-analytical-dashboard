---
key: AIAD-397
type: task
title: Sync the TeamOS project link properties and show them per project on Client 360
status: done
parent: AIAD-17
labels:
  - backend
  - frontend
  - risk:high
  - sprint-2
estimate: M
rank: 2905.82
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/307
---
## Goal
The TeamOS sync stores the start date and the link properties of each project, and Client 360 shows them per project, as links only when the URL is http or https.

Brief: [docs/tasks/AIAD-397.md](../../tasks/AIAD-397.md) · Requirements: REQ-005, REQ-030, REQ-076, REQ-077 · Risk: risk:high · Estimate: M · Sprint: 2 (rank 2905.82, Tech Lead 2026-12-08, main session) · Branch: `feat/AIAD-397-teamos-project-links` · Approx. lines: 370 · Tokens: ≈1.3M

## Layout (Tech Lead 2026-12-08, main session)
The project details show in the full-width "Projects" section below the hours chart, one card per project (AIAD-408). The TeamOS card in the 1/3 column is a summary only. Spec: `docs/design/client360-projects.md`. AIAD-397, AIAD-398 and AIAD-399 all change `docs/api/openapi.yaml`, `client360.py` and `frontend/src/features/client360/` (AIAD-408 changes the last one too), so the four run one at a time: 408 → 397 → 398 → 399.

## Areas likely touched
- `backend/src/aiad/connectors/teamos/mapping.py`
- `backend/src/aiad/connectors/teamos/core_mapping.py`
- `backend/src/aiad/model/core.py` (`Project`)
- new Alembic revision (the next free revision on `development` at build time; AIAD-377 and AIAD-404 also add migrations in sprint 2; one head only)
- `backend/src/aiad/dashboards/client360.py`
- `docs/api/openapi.yaml`
- `frontend/src/features/client360/` (`ProjectsSection.tsx` of AIAD-408)
- `frontend/e2e/screens/aiad-397.spec.ts`

## Acceptance checks
- Given a project row with PRD, Figma Design, GitHub Backend, GitHub Frontend, Project Board, Project Shared Folder, Teams Channel and Start Date, when the sync runs, then `core.project` holds the start date and the seven links (REQ-005).
- Given a link value that is not an http or https URL (for example `javascript:` or `file:`), then AIAD stores no value for it and Client 360 shows no link (REQ-005, REQ-030).
- Given Client 360, then each project card in the Projects section shows "Started <date>" in its meta line and one labelled link per stored URL in its links row (REQ-030).
- Given a personal OneDrive link (`-my.sharepoint.com/personal/`), then AIAD stores no value for it (REQ-077).
- Client 360 with the Projects section passes the axe-core suite of AIAD-187 (axe in Chromium; end-to-end tests in Chromium and Firefox) with 0 serious or critical violations, and a keyboard-only walk reaches every link (REQ-076).
- Screenshots at 1280×800 and 1536×900 match board 08 A and `docs/design/client360-projects.md`, no waiver.
- End-to-end check: `cd backend && uv run pytest -q tests/connectors/teamos tests/api/test_client360.py && cd ../frontend && npx vitest run src/features/client360 && npx playwright test e2e/a11y.spec.ts e2e/screens/aiad-397.spec.ts`

## Dependencies
- AIAD-396
- AIAD-408

## Log
- 2026-12-08 (planner): created
- 2026-12-08 (planner): End-to-end check runs the Playwright axe spec too (PR #282 review finding 4)
- 2026-12-08 (planner): Tech Lead 2026-12-08 (main session): moved to sprint 2 (rank 2905.82); layout in the full-width Projects section; depends on AIAD-408; screenshot check added
- 2026-12-08 (planner): one end-to-end path in item and brief; axe browsers named (PR #287 review findings 7 and 8)
- 2026-12-08 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-08 (backend-engineer): ready -> in_review
- 2026-12-08 (backend-engineer): The item went from ready to in_review in one step, because the first push of the branch was the finished work. No in_progress entry exists.
- 2026-12-08: in_review -> done
