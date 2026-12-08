---
key: AIAD-376
type: task
title: Show the import result line and the Review clients page on the Data
  sources page
status: done
parent: AIAD-358
labels:
  - frontend
  - risk:medium
  - sprint-2
estimate: M
rank: 326
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/304
---
## Goal
After the first import, the card shows one result line, and an Admin creates the AIAD clients from TeamOS or HubSpot on a "Review clients" page with one main action. The Clients empty state links to it.

Brief: [docs/tasks/AIAD-376.md](../../tasks/AIAD-376.md) · Requirements: REQ-093, REQ-030, REQ-076 · Risk: risk:medium · Estimate: M · Sprint: 2 (rank 326) · Branch: `feat/AIAD-376-import-result-review-clients` · Approx. lines: 380 · Tokens: ≈1.3M

## Areas likely touched
- `frontend/src/routes/clients/index.tsx`
- `frontend/src/features/client360/strings.ts`

## Acceptance checks
- Given a finished import, then the card shows the result line with the end time and counts (REQ-093).
- Given a failed import, then "Sync failed", the cause and "Try again" show (REQ-093).
- Given the anonymised example, then the page groups the two records with the hint and only the first is selected (REQ-093).
- End-to-end check: `cd frontend && npm test -- src/features/data-sources src/routes/clients`

## Dependencies
- AIAD-375
- AIAD-202
- AIAD-348

## Log
- 2026-12-07 (planner): created
- 2026-12-08 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-08: ready -> in_progress
- 2026-12-08: in_progress -> in_review
- 2026-12-08 (orchestrator): in_review -> done
