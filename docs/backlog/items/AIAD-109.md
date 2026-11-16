---
key: AIAD-109
type: task
title: Add a CI check of deploy/compose.yaml for ports, limits, restart policy
  and networks
status: done
parent: AIAD-96
labels:
  - devops
  - risk:high
  - sprint-1
estimate: S
rank: 1060
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/31
---
## Goal
CI fails when any service publishes a port, lacks CPU or memory limits or the restart policy, when a service other than `web`/`api` joins `app`, or when `db` joins a non-internal network.

Brief: [docs/tasks/AIAD-109.md](../../tasks/AIAD-109.md) · Requirements: REQ-084 · Sprint: 1 · Branch: `ci/AIAD-109-compose-config-check`

## Areas likely touched
- `scripts/check-compose.mjs` (reads `docker compose config --format json` output)
- `scripts/check-compose.test.mjs`
- `.github/workflows/ci.yml` (new step in `validate-project`)

## Acceptance checks
- Given a compose file with a published port, when the check runs, then it exits 1 and names the service.
- Given the real `deploy/compose.yaml`, when the check runs, then it exits 0.

## Dependencies
- AIAD-108
- AIAD-106

## Log
- 2026-11-10 (planner): created
- 2026-11-12 (orchestrator): From the PR #17 review: add docker compose --env-file deploy/.env.example -f deploy/compose.yaml config -q to CI here; AIAD-108 left it out of ci.yml to avoid a conflict with AIAD-106.
- 2026-11-16: backlog -> in_progress
- 2026-11-16: in_progress -> in_review
- 2026-11-16: Tests use one inline fixture in the shape of docker compose config JSON, not separate fixture files; each rule has its own test (PR #31 review, low).
- 2026-11-16: in_review -> done
- 2026-11-16: PR #31 merged at 4840f6c
