---
key: AIAD-398
type: task
title: Show the overview, success criteria and business value per TeamOS project
  on Client 360
status: done
parent: AIAD-42
labels:
  - backend
  - frontend
  - risk:high
  - sprint-2
estimate: M
rank: 2905.83
---
## Goal
The TeamOS sync stores the "Project Overview", "Success Criteria" and "Business Value / Why This Project Exists" sections of each project page (at most 2,000 characters each), and Client 360 shows them per project, each shortened to 4 lines with a "Show more" button.

Brief: [docs/tasks/AIAD-398.md](../../tasks/AIAD-398.md) · Requirements: REQ-005, REQ-030, REQ-076, REQ-077 · Risk: risk:high · Estimate: M · Sprint: 2 (rank 2905.83, Tech Lead 2026-12-08, main session) · Branch: `feat/AIAD-398-teamos-page-sections` · Approx. lines: 390 · Tokens: ≈1.3M

## Layout (Tech Lead 2026-12-08, main session)
The project details show in the full-width "Projects" section below the hours chart, one card per project (AIAD-408). The TeamOS card in the 1/3 column is a summary only. Spec: `docs/design/client360-projects.md`. AIAD-397, AIAD-398 and AIAD-399 all change `docs/api/openapi.yaml`, `client360.py` and `frontend/src/features/client360/` (AIAD-408 changes the last one too), so the four run one at a time: 408 → 397 → 398 → 399.

## Areas likely touched
- `backend/src/aiad/connectors/teamos/connector.py`, `mapping.py`, `core_mapping.py`
- `backend/src/aiad/model/core.py` (`Project`)
- new Alembic revision (the next free revision on `development` at build time; AIAD-377 and AIAD-404 also add migrations in sprint 2; one head only)
- `backend/src/aiad/dashboards/client360.py`, `docs/api/openapi.yaml`
- `frontend/src/features/client360/` (`ProjectsSection.tsx` of AIAD-408)
- `frontend/e2e/screens/aiad-398.spec.ts`
- `docs/architecture.md` §9 PII inventory, `backend/tests/compliance/pii_columns.yaml`

## Acceptance checks
- Given a project page with a "Project Overview" heading and 2,500 characters of text, when the sync runs, then `core.project.overview` holds at most 2,000 characters of that text, cut at a word boundary with "…" (REQ-005).
- Given "Success Criteria" and "Business Value / Why This Project Exists" sections, then both are stored, each at most 2,000 characters (REQ-005).
- Given Client 360, then each project card in the Projects section shows the three sections as plain text, each shortened to at most 4 lines; a text that does not fit in 4 lines has a "Show more" button with `aria-expanded` that shows the full text and then reads "Show less". The button shows exactly when the clamped block overflows (`scrollHeight > clientHeight`, checked again on resize), so no text is hidden without a button; a text that fits has no button (REQ-030).
- Client 360 with the Projects section and the three sections passes the axe-core suite of AIAD-187 (axe in Chromium; end-to-end tests in Chromium and Firefox) with 0 serious or critical violations, and a keyboard-only walk reaches each "Show more" button and opens and closes it with Enter and Space (REQ-076).
- Screenshots at 1280×800 and 1536×900 match board 08 A and `docs/design/client360-projects.md`, no waiver.
- End-to-end check: `cd backend && uv run pytest -q tests/connectors tests/api/test_client360.py tests/compliance && cd ../frontend && npx vitest run src/features/client360 && npx playwright test e2e/a11y.spec.ts e2e/screens/aiad-398.spec.ts`

## Dependencies
- AIAD-397

## Log
- 2026-12-08 (planner): created
- 2026-12-08 (planner): Tech Lead added Success Criteria and Business Value; team table split to AIAD-399
- 2026-12-08 (planner): axe acceptance check added; End-to-end check runs the Playwright axe spec too (PR #282 review finding 4)
- 2026-12-08 (planner): Tech Lead 2026-12-08 (main session): moved to sprint 2 (rank 2905.83); limits 2,000 characters per section; "Show more" control; layout in the full-width Projects section; screenshot check added
- 2026-12-08 (planner): "Show more" shows exactly when the clamped text overflows, measured in the browser and on resize (PR #287 review finding 1)
- 2026-12-08: backlog -> in_progress
- 2026-12-08: in_progress -> in_review
- 2026-12-08: PR size over 400 lines accepted as one PR by the Orchestrator on 2026-12-08. Source: the Tech Lead's standing instruction of 2026-12-08 to the Orchestrator session (finish sprint 2 today, decide without waiting for approval). This is not a Tech Lead approval of this PR. The Orchestrator reports it in the sprint status.
- 2026-12-09: in_review -> done
