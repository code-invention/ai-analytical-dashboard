---
key: AIAD-387
type: task
title: "Build the project mapping screen: link MOCO time-entry and Jira projects
  to AIAD projects"
status: backlog
parent: AIAD-29
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: M
rank: 2906
---
## Goal
An Admin links source projects (MOCO time-entry projects, OQ-46; Jira projects; TeamOS projects) to AIAD projects with the same patterns as the client mapping screen.

Brief: [docs/tasks/AIAD-387.md](../../tasks/AIAD-387.md) · Requirements: REQ-017, REQ-076 · Risk: risk:low · Estimate: M · Sprint: 3 (rank 2906) · Branch: `feat/AIAD-387-project-mapping-screen` · Approx. lines: 350 · Tokens: ≈1.2M

## Areas likely touched
- See the brief.

## Acceptance checks
- Given a project suggestion, when the Admin confirms it, then it leaves the list and shows as linked (REQ-017).
- Given an unlinked MOCO time-entry project, then the Admin can create an AIAD project from it or link it (REQ-017).
- End-to-end check: `cd frontend && npm test -- src/features/mapping`

## Dependencies
- AIAD-191

## Log
- 2026-12-07 (planner): created
