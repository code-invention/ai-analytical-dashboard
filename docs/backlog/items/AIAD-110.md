---
key: AIAD-110
type: task
title: Write the forced-command deploy script for the VM
status: done
parent: AIAD-96
labels:
  - devops
  - risk:high
  - sprint-1
estimate: M
rank: 1070
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/28
---
## Goal
`deploy/deploy.sh` runs as the SSH forced command per environment and accepts only `deploy <40-hex SHA>`: validate it, set `IMAGE_TAG` to the SHA, `docker compose pull`, run migrations with the one-off `migrate` service, `up -d`, a local health check against `web` on the proxy network, the evaluation run when the `aiad eval` CLI exists, and a JSON summary on stdout; any failed step exits non-zero.

Brief: [docs/tasks/AIAD-110.md](../../tasks/AIAD-110.md) · Requirements: REQ-084, REQ-062, REQ-041 · Sprint: 1 · Branch: `feat/AIAD-110-vm-deploy-script`

## Areas likely touched
- `deploy/deploy.sh` (bash, `set -euo pipefail`)
- `deploy/tests/deploy_test.bats` or `deploy/tests/test_deploy.py` (with a fake `docker` on PATH)
- `deploy/README.md` (install root-owned in `/usr/local/bin` as the forced command)
- IT Operations installs the script root-owned in `/usr/local/bin`

## Acceptance checks
- Given input `deploy abc; rm -rf /` or a bare SHA without `deploy`, when the script runs, then it exits 2 and runs no docker command.
- Given `deploy <valid SHA>`, when the script runs, then it sets `IMAGE_TAG` to that SHA and Compose pulls and starts that tag.
- Given a successful deploy, when the script prints the JSON summary, then `images` holds the digest of each running `web` and `api` container (input for the AIAD-111 check).
- Given an invoking user other than `deploy-dev` or `deploy-staging`, when the script runs, then it exits 2 and runs no docker command.
- Given a failing health check, when the script runs, then the summary has `"status":"failed"` and the exit code is non-zero.

## Dependencies
- AIAD-108

## Log
- 2026-11-10 (planner): created
- 2026-11-11: deploy.sh takes <sha> <web-digest> <api-digest>; Compose pulls by digest (ADR-014, PR #8 review round 3)
- 2026-11-11: Tech Lead 2026-11-11: keep the IT Ops contract (AIAD-100) for Dev and Staging: deploy <sha>, IMAGE_TAG; only Production by digest (AIAD-231)
- 2026-11-12 (orchestrator): backlog -> in_progress
- 2026-11-12: in_progress -> in_review
- 2026-11-12: Tech Lead 2026-11-12: the health check runs inside the web container (docker compose exec web wget /health), not on the shared edge proxy network as ADR-011 line 16 says. Reason: no extra container on the shared network per deploy. Until AIAD-113 adds /health, Dev deploys report health failed.
- 2026-11-16: in_review -> done
