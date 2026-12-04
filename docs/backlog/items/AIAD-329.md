---
key: AIAD-329
type: task
title: Validate the data-status output as JSON in deploy.sh before it goes into
  the summary
status: backlog
labels:
  - backend
  - devops
  - risk:high
estimate: S
---
## Goal
Follow-up of the PR #211 review (finding 1, non-blocking). `deploy/deploy.sh` accepts the `aiad data-status` output when it matches `^\{[^[:cntrl:]]*\}$`, but it does not check that the output is valid JSON. A one-line invalid output would make the `jq -e . summary.json` step in `deploy-dev.yml` fail, so the data step would change the deploy result (AIAD-315 rule: it never does). Validate the output as JSON on the VM before it is assigned to `data`; on failure set `"data": null` and print a warning. Optional (review nit 2): open the owner-role engine of `aiad data-status` with `default_transaction_read_only=on`.

Requirements: REQ-013, REQ-058 · Sprint: not planned

## Areas likely touched
- `deploy/deploy.sh`, `deploy/tests/test_deploy.py`
- `backend/src/aiad/cli.py` (read-only transaction, optional)

## Acceptance checks
- Given `aiad data-status` prints `{"tenants":[}`, when `deploy.sh` builds the summary, then `data` is `null`, a warning is printed and the status is unchanged (deploy test).
- Given valid output, when `deploy.sh` runs, then `data` is the same JSON as before.

## Dependencies
- AIAD-315

## Log
- 2026-12-04 (orchestrator): created from the PR #211 review.
