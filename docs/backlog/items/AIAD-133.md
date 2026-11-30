---
key: AIAD-133
type: task
title: Sync MOCO clients, projects, tasks, budgets, invoices, planned billing
  and internal cost rates
status: in_review
parent: AIAD-15
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1300
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/113
---
## Goal
The MOCO connector adds clients, projects, tasks, budgets, invoices, planned billing and internal cost rates, mapped into `core`, with backfill and incremental.

Brief: [docs/tasks/AIAD-133.md](../../tasks/AIAD-133.md) · Requirements: REQ-003, REQ-053 · Sprint: 1 · Branch: `feat/AIAD-133-moco-projects-finance`

## Areas likely touched
- `backend/src/aiad/connectors/moco/connector.py`, `moco/mapping.py`
- `backend/tests/connectors/moco/test_projects_finance.py`

## Acceptance checks
- Given synthetic MOCO data, when the sync runs, then every listed entity is in `core` with the tenant's ID.
- Given an Admin-only context, when it reads `core.internal_cost_rate`, then 0 rows return (REQ-053).

## Dependencies
- AIAD-132

## Log
- 2026-11-10 (planner): created
- 2026-11-24 (orchestrator): From AIAD-130 (PR #89): SourceClient raises RateLimitedError after MAX_RETRIES 429 answers; treat it as 'retry later' and never fail the run (REQ-011). Share one RequestBudget per (tenant, source) across backfill and incremental, built with budget_for(settings, ...).
- 2026-11-27 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-30: ready -> in_progress
- 2026-11-30 (orchestrator): in_progress -> in_review
