---
key: AIAD-377
type: task
title: Create the standard dashboards automatically after the first successful import
status: done
parent: AIAD-359
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 329
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/293
---
## Goal
When the first import of any source of a tenant ends with success, AIAD creates the Management Overview and the Capacity and Delivery dashboards for the tenant and shares them with its Management users. No IT Operations step and no command line step is needed.

Brief: [docs/tasks/AIAD-377.md](../../tasks/AIAD-377.md) · Requirements: REQ-094, REQ-029, REQ-031, REQ-052 · Risk: risk:high · Estimate: M · Sprint: 2 (rank 329) · Branch: `feat/AIAD-377-auto-seed-standard-dashboards` · Approx. lines: 380 · Tokens: ≈1.3M

## Areas likely touched
- `backend/src/aiad/cli.py`
- `backend/src/aiad/dashboards/prebuilt/__init__.py`
- `docs/runbook.md`
- `backend/src/aiad/sync/backfill.py`
- `backend/src/aiad/worker.py`
- `backend/src/aiad/tenancy/worker.py`
- `docs/api/openapi.yaml`

## Acceptance checks
- Given a tenant without prebuilt dashboards, when a backfill ends with success, then one `dashboards.seed` job is queued, and after it runs both dashboards exist and are shared with each Management user (REQ-094).
- Given both dashboards, when a later backfill ends, then the dashboard IDs and widgets are the same and no copy exists (REQ-094).
- Given only one of the two dashboards, then the job creates only the missing one (REQ-094).
- End-to-end check: `cd backend && uv run pytest -q tests/dashboards tests/sync/test_backfill.py tests/admin/test_prebuilt_dashboards.py`

## Dependencies
- None.

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): backlog -> ready
- 2026-12-08: ready -> in_progress
- 2026-12-08: in_progress -> in_review
- 2026-12-08 (orchestrator): Tech Lead 2026-12-08 (main session): allows the grant of app.prebuilt_dashboard_count() to aiad_app (admin role, tenant from session, count only), as an exception to the brief constraint 'grants nothing to aiad_app'.
- 2026-12-08 (orchestrator): in_review -> done
