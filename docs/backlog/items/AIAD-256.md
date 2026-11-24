---
key: AIAD-256
type: task
title: Upgrade echarts 5.6.0 to 6.1.0 and keep REQ-024 identical rendering
status: in_progress
parent: AIAD-36
labels:
  - frontend
  - risk:medium
  - sprint-1
estimate: S
rank: 1530
---
## Goal
The frontend uses echarts 6.1.0 (replaces Dependabot PR #76). A line or bar widget renders the same in a dashboard cell and in a chat message (REQ-024). Tech Lead decision 2026-11-24. Brief: [docs/tasks/AIAD-256.md](../../tasks/AIAD-256.md) · Sprint: 1 · Branch: `chore/AIAD-256-echarts-6`

## Areas likely touched
- `frontend/package.json`, `frontend/package-lock.json`, `frontend/src/widgets/`

## Acceptance checks
- `npm test --prefix frontend` and `npm run lint --prefix frontend` pass; the REQ-024 snapshot tests pass.
- Snapshot updates only with a reason in the PR.

## Dependencies
None.

## Log
- 2026-11-24 (orchestrator): created
- 2026-11-24 (frontend-engineer): backlog -> in_progress
