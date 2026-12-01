# AIAD-284: CI: deploy to Dev only after CI is green on the same development commit

**Labels:** devops · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Changes CI and deploy configuration (`.github/workflows/`). Per ADR-014 the work ends with a local commit; the Tech Lead pushes the branch and merges the PR.
**Depends on:** none
**Branch:** `ci/AIAD-284-deploy-dev-after-ci` off `development`
**ADRs:** ADR-011 (environments and deploy flow), ADR-014 (Tech Lead approval on GitHub Free)

## Why
`deploy-dev.yml` runs on every push to `development`, in parallel with `ci.yml`. On 2026-12-01, commit 1946e66 deployed to Dev while its CI failed (mypy). Dev then ran code that CI had not passed.

## Goal
`deploy-dev` deploys a `development` commit only after the `ci` workflow succeeded on the same commit SHA.

## Context
- Files: `.github/workflows/deploy-dev.yml` (today `on: push: branches: [development]` and `workflow_dispatch`), `.github/workflows/ci.yml`.
- Option A: `on: workflow_run: workflows: [ci], types: [completed], branches: [development]`, with a job condition `github.event.workflow_run.conclusion == 'success'`, and deploy `github.event.workflow_run.head_sha` (not the branch tip).
- Option B: a first job that waits for the `ci` check runs on `github.sha` and fails if they are not all successful.
- Keep `workflow_dispatch` for manual runs. A manual run must also refuse a SHA whose CI is not green.
- Keep the concurrency group, so an older run never deploys after a newer one.

## Constraints
- Do not disable or weaken any CI check. Do not widen workflow permissions.
- Read `docs/runbook.md` and update the deploy section.

## Out of scope
- Staging and production workflows.

## Done when
- [ ] A push to `development` with a red CI does not deploy to Dev.
- [ ] A push with a green CI deploys exactly that SHA.
- [ ] A manual run refuses a SHA without green CI.
- [ ] `actionlint` passes; the runbook describes the new order.
- [ ] Local commit only; the Tech Lead pushes (ADR-014).
