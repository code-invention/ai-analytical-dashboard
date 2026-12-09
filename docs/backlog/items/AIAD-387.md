---
key: AIAD-387
type: task
title: "Build the project mapping screen: link MOCO time-entry and Jira projects
  to AIAD projects"
status: done
parent: AIAD-29
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: M
rank: 2906
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/336
---
## Goal
An Admin links source projects (MOCO time-entry projects, OQ-46; Jira projects; TeamOS projects) to AIAD projects with the same patterns as the client mapping screen.

Brief: [docs/tasks/AIAD-387.md](../../tasks/AIAD-387.md) · Requirements: REQ-017, REQ-076 · Risk: risk:low · Estimate: M · Sprint: 3 (rank 2906) · Branch: `feat/AIAD-387-project-mapping-screen` · Approx. lines: 350 · Tokens: ≈1.2M

## Areas likely touched
- `frontend/src/routes/admin/mapping/projects.tsx` (new), `frontend/src/router.tsx`, `frontend/src/components/shell/nav.ts`
- `frontend/src/features/mapping/ProjectMapping.tsx` (new), `project-mapping.test.tsx` (new), `api.ts`, `strings.ts` (`ClientMapping.tsx`, `ClientDialogs.tsx` only for shared parts)
- `frontend/src/features/data-sources/DataSources.tsx`, `frontend/src/features/data-sources/strings.ts`
- `frontend/e2e/a11y.spec.ts`, `frontend/e2e/screens/aiad-387.spec.ts` (new)

## Acceptance checks
- Given a project suggestion, when the Admin confirms it, then it leaves the list and shows as linked (REQ-017).
- Given an unlinked MOCO time-entry project, then the Admin can create an AIAD project from it or link it (REQ-017).
- End-to-end check: `cd frontend && npm test -- src/features/mapping`

## Dependencies
- AIAD-191

## Log
- 2026-12-07 (planner): created
- 2026-12-09 (planner): Areas likely touched and the brief file list added from the code on development (sprint-3 planning)
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09: ready -> in_progress
- 2026-12-09: in_progress -> in_review
- 2026-12-09 (orchestrator): in_review -> done
