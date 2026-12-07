---
key: AIAD-185
type: task
title: Ship the prebuilt Capacity and Delivery dashboard
status: done
parent: AIAD-43
labels:
  - frontend
  - risk:high
  - sprint-2
estimate: S
rank: 2350
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/252
---
## Goal
A prebuilt dashboard shows hours and billable ratio per person and per team and delivery health per project (OQ-18 default; utilization deferred).

Brief: [docs/tasks/AIAD-185.md](../../tasks/AIAD-185.md) · Requirements: REQ-031, REQ-071 · Sprint: 2 · Branch: `feat/AIAD-185-capacity-delivery-dashboard`

## Areas likely touched
- `backend/src/aiad/dashboards/prebuilt/capacity_delivery.json`
- `frontend/src/routes/dashboards/capacity.tsx`
- `frontend/e2e/capacity.spec.ts`

## Acceptance checks
- Given synthetic data, when opened, then the widgets render per person, team and project (REQ-031).
- Given a mocked `/api/freshness` without a `jira` entry, when the dashboard opens, then it has no delivery health widget and no "No data yet" for it (REQ-031).

## Dependencies
- AIAD-184
- AIAD-313
- AIAD-325

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (planner): Brief narrowed for the MOCO scope (Management 2026-11-30): see the Scope note in docs/tasks/AIAD-185.md.
- 2026-12-03 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (planner): depends on AIAD-313, AIAD-325 (Tech Lead 2026-12-04: UI design tasks go first; build the Capacity and Delivery page in the new shell and with the AIAD-325 overview layout); ready -> backlog until they are done
- 2026-12-04 (planner): ready -> backlog
- 2026-12-04 (planner): brief updated: hide the delivery health widgets when the Jira connector is not enabled, as in AIAD-325 (Tech Lead, docs/plan.md §13)
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-07 (frontend-engineer): ready -> in_progress
- 2026-12-07 (frontend-engineer): in_progress -> in_review
- 2026-12-07 (orchestrator): PR #252 review (APPROVE, head 0186334) left non-blocking findings for the planner: (1) dimension labels (project, person, team) show as UUIDs with real data; compiler.py returns the raw IDs and nothing resolves names (also true for the per-person widgets before this PR); (3) shared file backend/src/aiad/metrics/compiler.py gained Metric.snapshot_dimension (delivery_health by project) and is not named in the PR's shared-files list; (4) no REQ-071 load-time evidence (< 2 s) for either prebuilt dashboard: cover it in the performance or hardening task. PR size 475 lines, over the 400 target (mostly tests).
- 2026-12-07 (orchestrator): in_review -> done
