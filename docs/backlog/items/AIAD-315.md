---
key: AIAD-315
type: task
title: Report sync and data status per tenant and connector in the deploy
  summary (counts only)
status: done
parent: AIAD-25
labels:
  - backend
  - devops
  - risk:high
  - sprint-2
estimate: M
rank: 2103
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/211
---
## Goal
After every Dev and Staging deploy, the JSON summary of `deploy/deploy.sh` has a `data` block that shows, per tenant and connector: enabled, credentials present, the last sync run of each job type (status, finished time, error class), the open and failed jobs per kind, and row counts of the raw, core, curated and index tables, plus the state of the `worker` container. Agents and the Tech Lead can then see why Dev shows no data without VPN access or a database login.

Brief: [docs/tasks/AIAD-315.md](../../tasks/AIAD-315.md) · Requirements: REQ-013, REQ-058, REQ-078 · Sprint: 2 · Branch: `feat/AIAD-315-data-status`

## Areas likely touched
- `backend/src/aiad/ops/__init__.py`, `backend/src/aiad/ops/data_status.py`, `backend/src/aiad/cli.py`, `backend/tests/ops/test_data_status.py` (synthetic tenants, `aiad seed-synthetic` style fixtures), `deploy/deploy.sh`, `deploy/tests/test_deploy.py` (+ fixtures), `docs/runbook.md`.

## Acceptance checks
- Given a seeded synthetic tenant with one enabled connector, one successful backfill and rows in core and curated, when `aiad data-status` runs, then the JSON has that tenant with `enabled`, `hasCredentials`, the last run per job type, job counts per kind and state, and non-zero table counts (REQ-013, REQ-058).
- Given seeded names and titles, when the command runs, then none of them appears in the output (REQ-078).
- Given the worker container, when `deploy.sh` builds the summary, then the `worker` object has exactly the keys `state`, `health`, `exitCode` and `restartCount`, and no other field of `docker compose ps` appears in the output (deploy test).
- Given a deploy where `aiad data-status` fails or does not exist, when `deploy.sh` runs, then the summary has `"data": null` and the status is unchanged (deploy test).
- Given the next Dev deploy after the merge, when the Orchestrator reads the `deploy-dev.yml` run summary, then it shows the `data` and `worker` blocks for Dev; the Orchestrator copies the per-connector state (no counts of personal data needed beyond row counts) into a comment on AIAD-327.

## Dependencies
- None.

## Log
- 2026-12-04 (planner): created (Tech Lead request 2026-12-04: UI from the design boards and real data on Dev, docs/plan.md §13)
- 2026-12-04 (planner): backlog -> ready (dependencies done)
- 2026-12-04 (backend-engineer): ready -> in_progress
- 2026-12-04 (backend-engineer): in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
