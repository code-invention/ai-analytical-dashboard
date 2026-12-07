---
key: AIAD-395
type: task
title: "Eval seed follow-ups: test gaps, explicit tenant filter, aggregate
  refresh and runbook verify command"
status: backlog
labels:
  - backend
  - docs
  - risk:low
estimate: S
rank: 4075
---
## Goal
Close the gaps that the review of PR #257 and the first seed of tenant `eval` on Dev found, so that the eval seed is tested, scoped to its tenant, fills the aggregates and has a correct runbook step.

## Areas likely touched
- `backend/src/aiad/synthetic/generator.py` and the seed command in `backend/src/aiad/cli.py`: `refresh_planted_chunk` and `seed-synthetic`.
- `backend/tests/synthetic/`.
- `docs/runbook.md`, section "First seed of tenant eval".

## Acceptance checks
- [ ] The RuntimeError branch of `refresh_planted_chunk` (a missing `pg00001#0`) has a test.
- [ ] The UPDATE in `refresh_planted_chunk` has an explicit `tenant_id = 'eval'` filter in addition to RLS, with a test.
- [ ] The runbook verify step is `docker compose run --rm -T migrate aiad data-status` (the api container has no owner password; deploy.sh uses the same command).
- [ ] `aiad seed-synthetic` enqueues `aggregate.refresh` (dedupe key `aggregate.refresh:<tenant>`, lane `high`), so `curated.agg_hours_daily` and `curated.agg_capacity_daily` are not 0 after a seed. The runbook says so. A test covers the enqueue.

## Dependencies
- PR #257 merged.

## Log
- 2026-12-07 (backend-engineer): created
- 2026-12-07 (backend-engineer): Two non-blocking nits from the final review of PR #257: (1) the RuntimeError branch of refresh_planted_chunk (a missing pg00001#0) has no test. (2) The UPDATE in refresh_planted_chunk relies on RLS only: add an explicit tenant_id = 'eval' filter and a test for it. Key AIAD-395 chosen because PR #265 uses AIAD-355 to AIAD-394.
- 2026-12-07 (backend-engineer): Dev seed of tenant eval at 22c1b53 (counts only): raw.record 1422, core.person 8, client 5, project 10, time_entry 600, absence 32, issue 300, document 20, document_chunk 60, aggregates 0. Two more gaps from that seed: the runbook verify step failed in the api container (no owner password), and the seed does not queue aggregate.refresh.
