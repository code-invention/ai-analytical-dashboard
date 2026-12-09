---
key: AIAD-405
type: task
title: Add "Link to a client" for an unlinked record on the client mapping screen
status: done
parent: AIAD-29
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: S
rank: 2905.8
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/313
---
## Goal
An Admin links an unlinked source record to an AIAD client that exists already, with a "Link to a client" dialog on the client mapping screen (REQ-017).

Brief: [docs/tasks/AIAD-405.md](../../tasks/AIAD-405.md) · Requirements: REQ-017, REQ-076 · Risk: risk:low · Estimate: S · Sprint: 2 (rank 2905.8, Tech Lead 2026-12-08) · Branch: `feat/AIAD-405-link-record-to-client` · Approx. lines: 160 · Tokens: ≈0.6M

## Areas likely touched
- `frontend/src/features/mapping/` (`ClientMapping.tsx`, `api.ts`, `strings.ts`, `mapping.test.tsx`)
- `frontend/e2e/a11y.spec.ts`

## Acceptance checks
- Given an unlinked record and an AIAD client, when the Admin links them in the dialog, then the record leaves the unlinked table and the client shows the link (REQ-017).
- Given a 409 or 404 answer, then both tables reload and a plain message explains it.
- The route with the open dialog passes the axe-core suite of AIAD-187 (axe in Chromium; end-to-end tests in Chromium and Firefox) with 0 serious or critical violations, and a keyboard-only walk passes (REQ-076).
- End-to-end check: `cd frontend && npm test -- src/features/mapping && npx playwright test e2e/a11y.spec.ts`

## Dependencies
- AIAD-402
- AIAD-404
- AIAD-406

## Log
- 2026-12-08 (planner): created
- 2026-12-08 (planner): Tech Lead 2026-12-08: label sprint-2; depends on AIAD-406 too (same files, avoids merge conflicts)
- 2026-12-08: backlog -> in_progress
- 2026-12-08: in_progress -> in_review
- 2026-12-09: in_review -> done
