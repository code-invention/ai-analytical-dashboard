---
key: AIAD-388
type: task
title: "Build the people mapping screen: unmatched people and the manual override"
status: done
parent: AIAD-30
labels:
  - frontend
  - risk:high
  - sprint-3
estimate: M
rank: 2907
---
## Goal
An Admin sees the unmatched people and sets their identities by hand.

Brief: [docs/tasks/AIAD-388.md](../../tasks/AIAD-388.md) · Requirements: REQ-018, REQ-076 · Risk: risk:high · Estimate: M · Sprint: 3 (rank 2907) · Branch: `feat/AIAD-388-people-mapping-screen` · Approx. lines: 330 · Tokens: ≈1.2M

## Areas likely touched
- `frontend/src/routes/admin/mapping/people.tsx` (new), `frontend/src/router.tsx`, `frontend/src/components/shell/nav.ts`
- `frontend/src/features/mapping/PeopleMapping.tsx` (new), `people-api.ts` (new), `people-mapping.test.tsx` (new), `strings.ts`
- `frontend/src/features/data-sources/DataSources.tsx`, `frontend/src/features/data-sources/strings.ts`
- `frontend/e2e/a11y.spec.ts`, `frontend/e2e/screens/aiad-388.spec.ts` (new)

## Acceptance checks
- Given an unmatched person, when the Admin sets identities, then the person leaves the unmatched list (REQ-018).
- End-to-end check: `cd frontend && npm test -- src/features/mapping`

## Dependencies
- AIAD-191

## Log
- 2026-12-07 (planner): created
- 2026-12-09 (planner): Areas likely touched and the brief file list added from the code on development (sprint-3 planning)
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (frontend-engineer): ready -> in_progress
- 2026-12-09 (frontend-engineer): in_progress -> in_review
- 2026-12-09 (frontend-engineer): PR https://github.com/code-invention/ai-analytical-dashboard/pull/343
- 2026-12-09: The reviewer raised the risk from risk:low to risk:high in PR #343 (PII on the screen; the override moves person records).
- 2026-12-09 (orchestrator): in_review -> done
- 2026-12-09 (orchestrator): One PR of about 620 lines accepted; the reviewer raised the risk to risk:high (personal data on the screen). Orchestrator decision under the Tech Lead standing instruction of 2026-12-09 (PR #343).
