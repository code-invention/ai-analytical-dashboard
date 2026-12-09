---
key: AIAD-406
type: task
title: Add the rename and delete dialogs for an AIAD client on the client
  mapping screen
status: done
parent: AIAD-29
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 333
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/309
---
## Goal
An Admin renames an AIAD client and deletes an AIAD client, each in a dialog, on the client mapping screen. Split from AIAD-402 (Tech Lead 2026-12-08), part 2 of the AIAD-191 split.

Brief: [docs/tasks/AIAD-406.md](../../tasks/AIAD-406.md) · Requirements: REQ-017, REQ-076 · Risk: risk:low · Estimate: M · Sprint: 2 (rank 333, directly after AIAD-402) · Branch: `feat/AIAD-406-client-rename-delete-dialogs` · Approx. lines: 200 · Tokens: ≈1.3M

First draft to reuse: the local branch `wip/AIAD-191-part2` (`ClientDialogs.tsx` and the rename and delete hooks; see the brief).

## Areas likely touched
- `frontend/src/features/mapping/` (new `ClientDialogs.tsx`, `ClientMapping.tsx`, `api.ts`, `strings.ts`, `mapping.test.tsx`)
- `frontend/e2e/a11y.spec.ts`
- APIs used (no change): `PATCH` and `DELETE /api/admin/registry/clients/{id}` (`backend/src/aiad/admin/registry.py`, AIAD-291), `docs/api/openapi.yaml`

## Acceptance checks
- Given a client, when the Admin renames it in the rename dialog, then the new name shows; an empty name or a 409 "Name taken" shows an error at the field and keeps the dialog open (REQ-017).
- Given a client, when the Admin confirms the delete dialog, then the client leaves the table and its linked records show as unlinked again; the dialog says this before the Admin confirms; Cancel changes nothing (REQ-017).
- Given a 404 on rename or delete, then the tables reload and a plain message explains it.
- The route with each open dialog passes the axe-core suite of AIAD-187 (axe in Chromium; end-to-end tests in Chromium and Firefox) with 0 serious or critical violations, and a keyboard-only walk through both dialogs passes (REQ-076).
- End-to-end check: `cd frontend && npm test -- src/features/mapping && npx playwright test e2e/a11y.spec.ts`

## Dependencies
- AIAD-402

## Log
- 2026-12-08 (planner): created
- 2026-12-08 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-08: ready -> in_progress
- 2026-12-08: in_progress -> in_review
- 2026-12-08: PR size over 400 lines accepted as one PR by the Orchestrator on 2026-12-08. Source: the Tech Lead's standing instruction of 2026-12-08 to the Orchestrator session (finish sprint 2 today, decide without waiting for approval). This is not a Tech Lead approval of this PR. The Orchestrator reports it in the sprint status.
- 2026-12-09: in_review -> done
