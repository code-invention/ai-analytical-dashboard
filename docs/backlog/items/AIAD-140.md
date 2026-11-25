---
key: AIAD-140
type: task
title: Create curated utilization, billable ratio and budget burn with agg_hours_daily
status: done
parent: AIAD-31
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1370
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/102
---
## Goal
`curated.agg_hours_daily` (RLS, refreshed by the worker after each sync through an outbox event) and the views `v_utilization`, `v_billable_ratio`, `v_budget_burn` per period and per person, team, client and project, owned by `aiad_curated_owner`, SELECT-only for `aiad_app` and `aiad_ai`.

Brief: [docs/tasks/AIAD-140.md](../../tasks/AIAD-140.md) · Requirements: REQ-019, REQ-066, REQ-071 · Sprint: 1 · Branch: `feat/AIAD-140-curated-utilization-burn`

## Areas likely touched
- `backend/migrations/versions/0011_curated_hours.py`
- `backend/src/aiad/metrics/refresh.py`
- `backend/tests/metrics/test_curated_hours.py`

## Acceptance checks
- Given synthetic data with known hours, when the views are queried, then utilization and billable ratio match hand-calculated values per person and team (REQ-019).
- Given `aiad_app` or `aiad_ai`, when it tries INSERT, UPDATE or DELETE in `curated`, then Postgres rejects it.

## Dependencies
- AIAD-117
- AIAD-129

## Log
- 2026-11-10 (planner): created
- 2026-11-25 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-25 (orchestrator): ready -> in_progress
- 2026-11-25 (orchestrator): Pre-review finding 4: aggregate.refresh has a handler, but build_scheduler starts the outbox dispatch only when every route kind is registered (index.update, link.suggest are missing) and no code calls publish() yet. The aggregates stay empty in Dev until those land; no test covers outbox event -> dispatcher -> refresh job yet. Optional follow-up: dedupe aggregate.refresh per tenant in outbox.py.
- 2026-11-25 (orchestrator): Pre-review finding 5 (draft definitions, for the management approval in AIAD-150): available hours ignore public holidays (no holiday data in core), assume a 5-day week (weekly target / 5, wrong for 4-day part-time contracts), and budget burn uses hours only (MOCO budget type per OQ-07 not applied). Capacity is cut at the refresh date.
- 2026-11-25 (orchestrator): in_progress -> in_review
- 2026-11-25 (orchestrator): PR #102 is +577/-4, over the 400-line aim (about 330 lines are tests). The Orchestrator accepted the overrun; no split. The PR also carries the AIAD-135 done move (PR #100 merged before its close step).
- 2026-11-25 (orchestrator): Follow-ups for the planner: (1) end-to-end wiring and test outbox event -> dispatcher -> aggregate.refresh once index.update and link.suggest have handlers and a sync calls publish(); (2) REQ-071 performance test of the curated views on 24 months of synthetic data.
- 2026-11-25 (orchestrator): in_review -> done
- 2026-11-25 (orchestrator): Tech Lead decisions 2026-11-25: (a) client rows of v_budget_burn: booked_hours counts all hours, including projects without an hours budget; budget burn (cumulative / budget) uses only budgeted projects (8d44039, f936603). (b) Budget burn only for project and client: confirmed. (c) Hours and capacity in two separate tables: confirmed.
