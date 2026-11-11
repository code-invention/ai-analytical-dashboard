---
key: AIAD-111
type: task
title: "Rewrite deploy-dev.yml and promote-staging.yml for host: dedicated (SSH
  forced command)"
status: backlog
parent: AIAD-96
labels:
  - devops
  - risk:high
  - sprint-1
estimate: M
rank: 1080
---
## Goal
A merge to `development` builds the `web` and `api` images once per SHA, pushes them to ghcr.io and runs `ssh deploy-dev@$AIAD_HOST <sha>`; `promote-staging.yml` does the same from `main` Monday to Friday 05:00 UTC plus manual dispatch, and skips when Staging already runs the SHA.

Brief: [docs/tasks/AIAD-111.md](../../tasks/AIAD-111.md) · Requirements: REQ-084, REQ-041, REQ-062 · Sprint: 1 · Branch: `ci/AIAD-111-deploy-dev-staging-dedicated`

## Areas likely touched
- `.github/workflows/deploy-dev.yml`
- `.github/workflows/promote-staging.yml`
- Remove the Portainer webhook steps (architecture §14 item 6)

## Acceptance checks
- Given a merge to `development`, when `deploy-dev` runs, then Dev runs the new SHA and the run shows the JSON summary.
- Given an unchanged SHA on `main`, when the 05:00 UTC schedule fires, then `promote-staging` skips the deploy.
- Given both workflow files, when the reviewer reads them, then every job with `packages: write` checks out with `persist-credentials: false` and runs no repository script and no local action (`uses: ./…`) (ADR-014).
- Given a Staging promotion, when it finishes, then the run records the digest of each promoted image (input for AIAD-214).

## Dependencies
- AIAD-110
- AIAD-100

## Log
- 2026-11-10 (planner): created
- 2026-11-11 (orchestrator): requirements added: `persist-credentials: false` and no repository scripts in jobs with `packages: write`; Staging records image digests (ADR-014 residual risk "Registry overwrite", PR #8 review round 2)
