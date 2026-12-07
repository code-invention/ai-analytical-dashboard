---
key: AIAD-353
type: task
title: Remove tenant names from the public Dev and Staging deploy summary
status: ready
parent: AIAD-25
labels:
  - backend
  - devops
  - risk:medium
estimate: S
rank: 4061
---
## Goal
The public GitHub Actions logs and job summaries of the Dev and Staging deploys show totals only: no tenant name, no tenant label and no per-tenant row. No value in the public output can be linked to one tenant from public data. `aiad data-status` prints totals over the non-eval tenants; an operator on the VM reads the per-tenant view with `aiad data-status --by-tenant`. Problem (Tech Lead 2026-12-07, main session): the repository is public for now, so the deploy logs are public, and the summary prints tenant names and per-tenant counts.

Brief: [docs/tasks/AIAD-353.md](../../tasks/AIAD-353.md).

Requirements: REQ-013, REQ-058, REQ-078 · Risk: risk:medium (data exposure in public logs) · Estimate: S · Sprint: not planned (rank 4061; the Tech Lead assigns it)

## Areas likely touched
- `backend/src/aiad/ops/data_status.py`, `backend/src/aiad/cli.py`, `backend/tests/ops/test_data_status.py`, `backend/tests/ops/test_cli.py`, `docs/runbook.md`
- No change in `.github/workflows/` (a workflow change would end with a local commit that the Tech Lead pushes) and none in `scripts/` (Tech Lead merge path). `deploy/deploy.sh` needs no change: the deploy gate does not read the `data` block.

## Acceptance checks
- Given two synthetic tenants, when `data_status()` runs, then the output has totals only, no tenant ID, no display name, no label and no per-tenant entry.
- Given the same data with the tenant IDs swapped, then the default output is the same.
- Given `aiad data-status --by-tenant`, then the output is the per-tenant view for the operator.
- End-to-end check: `cd backend && uv run pytest -q tests/ops && cd ../deploy && uvx --from pytest==8.4.2 pytest -q tests`

## Dependencies
- None.

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): created from the Tech Lead request of 2026-12-07 (main session, relayed by the Orchestrator). Built in `aiad data-status`, so neither deploy workflow changes. Old run logs that already hold tenant names are a Tech Lead action in GitHub. risk:medium, no sprint label.
- 2026-12-07 (planner): Review of PR #263 (head cf115fc): the t<n> labels can be reversed, because all tenants are seeded in one INSERT with the same created_at and the tenant IDs are in a public migration; isEval also marks one tenant. Design changed to totals only in the public output, and --by-tenant for the operator on the VM. Rank 4060.
- 2026-12-07 (planner): backlog -> ready
