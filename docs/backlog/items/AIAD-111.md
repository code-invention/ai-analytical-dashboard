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
A merge to `development` builds the `web` and `api` images once per SHA, pushes them to ghcr.io, and runs `ssh deploy-dev@$AIAD_HOST "deploy <sha>"`; `promote-staging.yml` does the same from `main` Monday to Friday 05:00 UTC plus manual dispatch, with its own build, records the image digests for Production, and does not build again when a `digests.json` for that SHA already exists: it reuses those digests, but it always runs `deploy <sha>` (idempotent) and uploads `digests.json` again.

Brief: [docs/tasks/AIAD-111.md](../../tasks/AIAD-111.md) · Requirements: REQ-084, REQ-041, REQ-062 · Sprint: 1 · Branch: `ci/AIAD-111-deploy-dev-staging-dedicated`

## Areas likely touched
- `.github/workflows/deploy-dev.yml`
- `.github/workflows/promote-staging.yml`
- Remove the Portainer webhook steps (architecture §14 item 6)

## Acceptance checks
- Given a merge to `development`, when `deploy-dev` runs, then Dev runs the new SHA and the run shows the JSON summary.
- Given an unchanged SHA on `main`, when the 05:00 UTC schedule fires, then `promote-staging` skips the build, reuses the digests of the last `digests.json` for that SHA, runs `deploy <sha>`, uploads `digests.json` again, and fails if the deploy summary shows other digests. The forced command has no read-only status command, so the deploy summary is the only source of the running digests.
- Given both workflow files, when the reviewer reads them, then every `ssh` deploy sends exactly `deploy <sha>` (IT Operations contract of 2026-11-11 (AIAD-100)), and `promote-staging.yml` builds its own images and never pulls or re-tags an image that another workflow pushed (ADR-014).
- Given both workflow files, when the reviewer reads them, then `promote-staging.yml` reads no build cache that a `development` run can write (ADR-014).
- Given a Staging promotion, when the deploy summary arrives, then the workflow fails if a running image digest differs from the digest in `digests.json` (ADR-014).
- Given a Staging promotion, when it finishes, then the run artifact `digests.json` holds the SHA and the digest of each promoted image (input for AIAD-214).

## Dependencies
- AIAD-110
- AIAD-100

## Log
- 2026-11-10 (planner): created
- 2026-11-11 (orchestrator): requirements added: `persist-credentials: false` and no repository scripts in jobs with `packages: write`; Staging records image digests (ADR-014 residual risk "Registry overwrite", PR #8 review round 2)
- 2026-11-11: both workflows deploy by digest; promote-staging builds its own images and uploads digests.json; Dockerfile builds count as repository code (ADR-014, PR #8 review round 3)
- 2026-11-11: correction: the round 2 controls (persist-credentials: false, no repository scripts in packages: write jobs) are replaced by the Production deploy by digest (Dev and Staging risk accepted) and the build-cache rule (AIAD-231)
- 2026-11-11: Tech Lead 2026-11-11: keep the IT Ops contract (AIAD-100) for Dev and Staging: deploy <sha>, IMAGE_TAG; only Production by digest (AIAD-231)
- 2026-11-11: promote-staging always runs deploy <sha>; it skips only the build when digests.json for the SHA exists, and uploads digests.json on every run (PR #10 review)
