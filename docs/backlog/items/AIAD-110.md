---
key: AIAD-110
type: task
title: Write the forced-command deploy script for the VM
status: backlog
parent: AIAD-96
labels:
  - devops
  - risk:high
  - sprint-1
estimate: M
rank: 1070
---
## Goal
`deploy/deploy.sh <sha> <web-digest> <api-digest>` runs as the SSH forced command per environment: validate the SHA and the two digests, `docker compose pull` by digest, run migrations with the one-off `migrate` service, `up -d`, a local health check against `web` on the proxy network, the evaluation run when the `aiad eval` CLI exists, and a JSON summary on stdout; any failed step exits non-zero.

Brief: [docs/tasks/AIAD-110.md](../../tasks/AIAD-110.md) · Requirements: REQ-084, REQ-062, REQ-041 · Sprint: 1 · Branch: `feat/AIAD-110-vm-deploy-script`

## Areas likely touched
- `deploy/deploy.sh` (bash, `set -euo pipefail`)
- `deploy/tests/deploy_test.bats` or `deploy/tests/test_deploy.py` (with a fake `docker` on PATH)
- `deploy/README.md` (install as `command="/opt/stacks/aiad-<env>/deploy.sh"`)
- `deploy/compose.yaml` (AIAD-108): images by digest

## Acceptance checks
- Given input `abc; rm -rf /`, when the script runs, then it exits 2 and runs no docker command.
- Given a valid SHA and two digests, when the script runs, then Compose pulls and starts each image by digest, and no image reference uses a tag (ADR-014).
- Given a failing health check, when the script runs, then the summary has `"status":"failed"` and the exit code is non-zero.

## Dependencies
- AIAD-108

## Log
- 2026-11-10 (planner): created
- 2026-11-11: deploy.sh takes <sha> <web-digest> <api-digest>; Compose pulls by digest (ADR-014, PR #8 review round 3)
