---
key: AIAD-119
type: task
title: Build the synthetic data generator for tests and the eval tenant
status: done
parent: AIAD-90
labels:
  - qa
  - risk:low
  - sprint-1
estimate: M
rank: 1160
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/71
---
## Goal
A deterministic generator (`aiad seed-synthetic --tenant <key> --months 24 --scale small|perf`) fills `core` with synthetic people, teams, clients, projects, time entries, invoices, deals, issues and TeamOS-like pages for any tenant, so that tests, the isolation suite, the `eval` tenant and the performance test use no real data.

Brief: [docs/tasks/AIAD-119.md](../../tasks/AIAD-119.md) · Requirements: REQ-078, REQ-066, REQ-077 · Sprint: 1 · Branch: `test/AIAD-119-synthetic-data-generator`

## Areas likely touched
- `backend/src/aiad/synthetic/generator.py`, `backend/src/aiad/cli.py` (Typer or argparse command `seed-synthetic`)
- `backend/tests/fixtures/` (pytest fixtures that call the generator)
- `backend/tests/synthetic/test_generator.py`

## Acceptance checks
- Given the same seed, when the generator runs twice, then the row sets are equal.
- Given `--scale perf`, when it runs for 3 tenants, then it creates 24 months per tenant at the sizes of architecture §3.1.

## Dependencies
- AIAD-118
- AIAD-116

## Log
- 2026-11-10 (planner): created
- 2026-11-23 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-23 (backend-engineer): ready -> in_progress
- 2026-11-23 (backend-engineer): in_progress -> in_review
- 2026-11-24 (orchestrator): in_review -> done
