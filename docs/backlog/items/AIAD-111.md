---
key: AIAD-111
type: task
title: "Rewrite deploy-dev.yml and promote-staging.yml for host: dedicated (SSH
  forced command)"
status: done
parent: AIAD-96
labels:
  - devops
  - risk:high
  - sprint-1
estimate: M
rank: 1080
---
## Goal
A merge to `development` builds the `web` and `api` images once per SHA, pushes them to ghcr.io, and runs `ssh deploy-dev@$AIAD_HOST "deploy <sha>"`; `promote-staging.yml` does the same from `main` Monday to Friday 05:00 UTC plus manual dispatch, with its own build, records the image digests for Production, and skips when the deploy record of the SHA exists and succeeded (Gate 2 decision 8). The deploy record of a `main` SHA is the newest (highest `run_number`) run of `promote-staging.yml` that uploaded the artifact `digests-<sha>`, whose `head_branch` is `development` (the default branch, where schedules run) and whose event is `schedule` or `workflow_dispatch`. The SHA comes from `.sha` in `digests.json`, never from the run's `head_sha` (a scheduled run has the `development` SHA there). Every run that deploys uploads `digests.json` right after the push, before the deploy and the digest check, so a failed run is still the deploy record; a skip run uploads nothing. A manual dispatch with the input `rebuild: true` builds and deploys again even for an unchanged SHA, to recover from a digest mismatch.

Brief: [docs/tasks/AIAD-111.md](../../tasks/AIAD-111.md) · Requirements: REQ-084, REQ-041, REQ-062 · Sprint: 1 · Branch: `ci/AIAD-111-deploy-dev-staging-dedicated`

## Areas likely touched
- `.github/workflows/deploy-dev.yml`
- `.github/workflows/promote-staging.yml`
- Remove the Portainer webhook steps (architecture §14 item 6)

## Acceptance checks
- Given a merge to `development`, when `deploy-dev` runs, then Dev runs the new SHA and the run shows the JSON summary.
- Given an unchanged SHA on `main` whose deploy record succeeded, when the 05:00 UTC schedule fires, then `promote-staging` skips the deploy and uploads no artifact (Gate 2 decision 8). If the deploy record failed (for example a failed `rebuild: true` run), it deploys again. The forced command has no read-only status command, so the digest check runs only on a deploy.
- Given a manual dispatch with `rebuild: true`, when it runs, then it builds the images again, deploys, uploads a new `digests.json` and runs the digest check, even for an unchanged SHA.
- Given both workflow files, when the reviewer reads them, then every `ssh` deploy sends exactly `deploy <sha>` (IT Operations contract of 2026-11-11 (AIAD-100)), and `promote-staging.yml` builds its own images and never pulls or re-tags an image that another workflow pushed (ADR-014).
- Given both workflow files, when the reviewer reads them, then `promote-staging.yml` reads no build cache that a `development` run can write (ADR-014).
- Given a Staging promotion, when the deploy summary arrives, then the workflow fails if a running image digest differs from the digest in `digests.json` (ADR-014).
- Given `promote-staging.yml`, when the reviewer reads it, then it has a `concurrency:` group with `cancel-in-progress: false` and uploads `digests.json` with an explicit `retention-days` (PR #10 review).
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
- 2026-11-11: promote-staging skips an unchanged SHA when its deploy record succeeded (Gate 2 decision 8); a manual dispatch with rebuild: true rebuilds and deploys; every deploying run uploads digests.json (PR #10 review)
- 2026-11-11: Open from the last PR #10 review (14:44 UTC), settle in this task's PR: (1) a concurrency group for promote-staging with cancel-in-progress: false; newest = highest run_number; an in-progress deploy record means wait or fail. (2) set retention-days for digests.json; an expired record counts as missing, so the next run deploys again (or use rebuild: true). The rebuild: true input stays (Tech Lead merged PR #10, 2026-11-11).
- 2026-11-16: backlog -> in_progress
- 2026-11-16: in_progress -> in_review
- 2026-11-16: PR: https://github.com/code-invention/ai-analytical-dashboard/pull/32
- 2026-11-16: Tech Lead decision (PR #32): the deploy record is found by the artifact digests-<sha> from schedule or dispatch runs of promote-staging.yml on development; the SHA comes from digests.json .sha.
- 2026-11-16: in_review -> done
- 2026-11-16: PR #32 merged at 543091b; round-3 low findings moved to AIAD-238.
