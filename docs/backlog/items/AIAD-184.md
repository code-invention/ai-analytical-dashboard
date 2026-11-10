---
key: AIAD-184
type: task
title: Ship the prebuilt Management Overview dashboard
status: backlog
parent: AIAD-41
labels:
  - frontend
  - risk:high
  - sprint-2
estimate: M
rank: 2340
---
## Goal
A seeded, read-only prebuilt dashboard (spec JSON in a migration or seed command) shows revenue, revenue forecast, project margin, utilization and billable ratio per person and per team, budget burn, unbilled hours, pipeline and delivery health, loaded in one batched query.

Brief: [docs/tasks/AIAD-184.md](../../tasks/AIAD-184.md) · Requirements: REQ-029, REQ-071 · Sprint: 2 · Branch: `feat/AIAD-184-management-overview-dashboard`

## Areas likely touched
- `backend/src/aiad/dashboards/prebuilt/management_overview.json`, seed command
- `frontend/src/routes/dashboards/overview.tsx`
- `frontend/e2e/overview.spec.ts`

## Acceptance checks
- Given synthetic 24-month data, when opened, then all nine KPIs render (REQ-029).
- Given the local stack, when Playwright measures navigation start to all widgets rendered, then it records the time (target < 2 s; the formal test is the performance task, REQ-071).

## Dependencies
- AIAD-179
- AIAD-181
- AIAD-152
- AIAD-141

## Log
- 2026-11-10 (planner): created
