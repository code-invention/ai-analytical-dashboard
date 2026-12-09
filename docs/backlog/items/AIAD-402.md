---
key: AIAD-402
type: task
title: Add the AIAD clients table to the client mapping screen and create a
  client from an unlinked record
status: done
parent: AIAD-29
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 332
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/302
---
## Goal
An Admin sees the AIAD clients with their linked source records and the unlinked source records on the client mapping screen, creates an AIAD client from an unlinked record, and opens the screen from a "Map clients" link on the Data sources page. Part 2 of the AIAD-191 split (Tech Lead 2026-12-08). The rename and delete dialogs are AIAD-406 (Tech Lead 2026-12-08, split of part 2).

Brief: [docs/tasks/AIAD-402.md](../../tasks/AIAD-402.md) · Requirements: REQ-017, REQ-076 · Risk: risk:low · Estimate: M · Sprint: 2 (rank 332, directly after AIAD-191) · Branch: `feat/AIAD-402-client-mapping-clients-table` · Approx. lines: 300 · Tokens: ≈1.3M

First draft to reuse: the local branch `wip/AIAD-191-part2` (see the brief).

## Areas likely touched
- `frontend/src/features/mapping/` (`ClientMapping.tsx`, `api.ts`, `strings.ts`, `mapping.test.tsx`)
- `frontend/src/routes/admin/data-sources.tsx` or `frontend/src/features/data-sources/` (the "Map clients" header link)
- `frontend/e2e/a11y.spec.ts`
- APIs used (no change): `backend/src/aiad/admin/registry.py` (AIAD-291), `docs/api/openapi.yaml`

## Acceptance checks
- Given AIAD clients and unlinked source records, when the Admin opens the screen, then one table shows each client with its linked records and one table shows each unlinked record with a "Create client" action (REQ-017).
- Given an unlinked record, when the Admin selects "Create client", then the client shows with the link and the record leaves the unlinked table (REQ-017).
- Given the Data sources page, then its header links to the screen ("Map clients").
- The route with the clients table and the unlinked records table passes the axe-core suite of AIAD-187 (axe in Chromium; end-to-end tests in Chromium and Firefox) with 0 serious or critical violations, and a keyboard-only walk passes (REQ-076).
- End-to-end check: `cd frontend && npm test -- src/features/mapping && npx playwright test e2e/a11y.spec.ts`

## Dependencies
- AIAD-191
- AIAD-202

## Log
- 2026-12-08 (planner): created
- 2026-12-08 (planner): Tech Lead 2026-12-08: rename and delete dialogs split out to AIAD-406; this task keeps the clients table and "Create client" (≈300 lines)
- 2026-12-08 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-08: ready -> in_progress
- 2026-12-08: in_progress -> in_review
- 2026-12-08 (orchestrator): in_review -> done
