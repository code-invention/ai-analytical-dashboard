---
key: AIAD-353
type: task
title: Remove tenant names from the public Dev and Staging deploy summary
status: backlog
parent: AIAD-25
labels:
  - devops
  - risk:medium
estimate: S
---
## Goal
The public GitHub Actions logs and job summaries of the Dev and Staging deploys show no tenant name. `aiad data-status` labels each tenant `t1`, `t2`, ... (creation order) with an `isEval` flag, and keeps the counts. An operator maps the labels on the VM with `aiad data-status --names`. Problem (Tech Lead 2026-12-07, main session): the repository is public for now, so the deploy logs are public, and the summary prints tenant names and per-tenant counts.

Brief: [docs/tasks/AIAD-353.md](../../tasks/AIAD-353.md).

Requirements: REQ-013, REQ-058, REQ-078 · Risk: risk:medium (data exposure in public logs) · Estimate: S · Sprint: not planned (the Tech Lead assigns it)

## Areas likely touched
- `backend/src/aiad/ops/data_status.py`, `backend/src/aiad/cli.py`, `backend/tests/ops/test_data_status.py`, `backend/tests/ops/test_cli.py`, `docs/runbook.md`
- No change in `.github/workflows/` (a workflow change would end with a local commit that the Tech Lead pushes) and none in `scripts/` (Tech Lead merge path). `deploy/deploy.sh` needs no change.

## Acceptance checks
- Given two synthetic tenants, when `data_status()` runs, then the entries are labelled `t1` and `t2` and the JSON holds no tenant ID.
- Given `aiad data-status --names`, then the output also maps the labels to the tenant IDs.
- End-to-end check: `cd backend && uv run pytest -q tests/ops && cd ../deploy && uvx --from pytest==8.4.2 pytest -q tests`

## Dependencies
- None.

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): created from the Tech Lead request of 2026-12-07 (main session, relayed by the Orchestrator). Built in `aiad data-status`, so neither deploy workflow changes. Old run logs that already hold tenant names are a Tech Lead action in GitHub. risk:medium, no sprint label.
