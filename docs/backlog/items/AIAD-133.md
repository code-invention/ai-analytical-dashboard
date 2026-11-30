---
key: AIAD-133
type: task
title: Sync MOCO clients, projects, tasks, budgets, invoices, planned billing
  and internal cost rates
status: done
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
- 2026-11-30 (backend-engineer): Follow-up (out of scope): rows deferred for a missing client, project or person (tasks, budgets, invoices, planned billing, cost rates) are not retried. Only time entries are, by map_deferred_time_entries. A retry from raw.record needs its own task; cost rates are not in raw, so they would need the next full read.
- 2026-11-30 (backend-engineer): Follow-up (out of scope): no sync worker calls map_moco yet. The worker must write raw with write_raw and then call map_moco (it reads cost rates from the in-memory page, not from raw). Needs a task for the worker wiring.
- 2026-11-30 (orchestrator): Follow-up (review r2): (1) cost-rate replace deletes only for people present in the page and from the oldest returned year; delete over the requested years per tenant. (2) A budget that becomes null keeps its core.budget row; close with reconciliation (REQ-009). (3) Cost rates and planned billing assume EUR (no currency in the MOCO response). (4) The raw hash of cost_rate excludes the rate, so the worker must map every cost_rate page even when write_raw reports it unchanged.
- 2026-11-30 (orchestrator): in_review -> done
- 2026-11-30 (planner): Follow-up planned: the worker wiring with map_moco after write_raw is AIAD-270.
