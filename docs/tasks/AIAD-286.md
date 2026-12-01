# AIAD-286: CI: cache the Playwright browsers or retry apt so an Ubuntu mirror outage does not fail CI

**Labels:** devops · **Estimate:** S · **Sprint:** 2
**Risk:** risk:medium — Changes `.github/workflows/ci.yml`. Per ADR-014 the work ends with a local commit; the Tech Lead pushes the branch.
**Depends on:** none
**Branch:** `ci/AIAD-286-playwright-cache` off `development`

## Why
On 2026-12-01, the `frontend` and `e2e-stack` jobs failed at "Install Playwright browsers" because `security.ubuntu.com` was not reachable from the runners. The code was fine; reruns were needed.

## Goal
A short Ubuntu mirror outage does not fail CI.

## Context
- `.github/workflows/ci.yml:212-213` (`npx playwright install --with-deps chromium firefox`) and `:251` (`npx playwright install --with-deps chromium`).
- Options: cache `~/.cache/ms-playwright` with `actions/cache`, keyed on the Playwright version from `frontend/package-lock.json`; install the browsers without `--with-deps` when the cache hits and the system packages are already on the runner image; retry `apt-get` (for example `-o Acquire::Retries=5`) or the whole install step with a backoff.
- Pin every action to a full commit SHA, as the other steps do.

## Constraints
- Do not skip or weaken the E2E or accessibility tests.

## Done when
- [ ] A cache hit skips the browser download.
- [ ] The apt step retries before it fails.
- [ ] `actionlint` passes.
- [ ] Local commit only; the Tech Lead pushes (ADR-014).
