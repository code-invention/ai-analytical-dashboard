# AIAD-238: Deploy workflows: SSH and job timeouts, branch guard on promote-staging, ADR-014 text

**Story:** AIAD-96 · **Requirement IDs:** REQ-084 · **Labels:** devops · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Deploy workflows (ADR-010 hand review).
**Depends on:** AIAD-111
**Branch:** `ci/AIAD-238-deploy-timeouts-guard` off `development`
**ADRs:** ADR-011, ADR-014

## Goal
Close the low findings of the last PR #32 review (round 3), which the Tech Lead merged with them open:
- The `deploy` jobs of `deploy-dev.yml` and `promote-staging.yml` have `timeout-minutes: 45`, and each `ssh` call sets `ConnectTimeout=30`, `ServerAliveInterval=30` and `ServerAliveCountMax=4`. A hung VPN or VM must not hold the concurrency group for 6 hours.
- The `plan` job of `promote-staging.yml` runs only for `refs/heads/development`. Only those runs count as a deploy record, so only they may deploy Staging.
- ADR-014, residual risk "Push to `development` starts the Dev workflow", describes the risk that remains after AIAD-111.
- `docs/architecture.md` §14 item 6 is marked resolved for Dev and Staging.

## Also in this PR (Orchestrator bookkeeping, 2026-11-16)
- AIAD-111 moves to `done` (PR #32 merged at 543091b).
- The `CREDENTIALS_ENCRYPTION_KEY` format that the Orchestrator gave IT Operations for AIAD-112 on 2026-11-16: ADR-009 amendment, AIAD-112 log line and a constraint in the AIAD-131 brief.

## Constraints
- Workflow handoff (ADR-014): commit on the branch and do not push; the Tech Lead pushes.

## Done when
- [x] `actionlint` is clean on `deploy-dev.yml`, `promote-staging.yml` and `ci.yml`.
- [x] `backlog.mjs check` and `validate-project.mjs` pass.
- [x] The four PR #32 review threads are answered and resolved.
- [x] Branch guard verified after the merge: run 43883727591 (`workflow_dispatch` from `test/AIAD-238-guard`) skipped `plan`, `build` and `deploy`.
