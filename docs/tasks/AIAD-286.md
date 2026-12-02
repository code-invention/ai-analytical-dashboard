# AIAD-286: CI: cache the Playwright browsers or retry apt so an Ubuntu mirror outage does not fail CI

**Labels:** devops · **Estimate:** S · **Sprint:** 2
**Risk:** risk:medium — Changes `.github/workflows/ci.yml`. Per ADR-014 the work ends with a local commit; the Tech Lead pushes the branch.
**Depends on:** none
**Branch:** `ci/AIAD-286-playwright-cache` off `development`

## Why
On 2026-12-01, the `frontend` and `e2e-stack` jobs failed at "Install Playwright browsers" because `security.ubuntu.com` was not reachable from the runners. The code was fine; reruns were needed.

## Goal
A short Ubuntu mirror outage does not fail CI.

## Design (Tech Lead decision, 2026-12-01)
1. **`frontend` job:** run it in the container `mcr.microsoft.com/playwright:v<exact @playwright/test version>-noble`, pinned by digest. Drop the `npx playwright install --with-deps` step. Set `HOME` as the Playwright CI docs say (for example `HOME: /root`), so Firefox runs as root. Keep the Node version consistent with the project (Node 22 LTS), or check that the image's Node matches.
2. **Version check:** add a CI check that fails when the image tag and the `@playwright/test` version in `frontend/package-lock.json` differ.
3. **`e2e-stack` job:** it stays on the runner, because it needs Docker Compose. Cache `~/.cache/ms-playwright` with `actions/cache`, keyed on the Playwright version. Install only the OS dependencies (`npx playwright install-deps chromium` or the apt list), with apt retries (`-o Acquire::Retries=3`) and short timeouts.
4. **Measure:** report the job time of `frontend` and `e2e-stack` before and after (from the Actions run timings).

## Context
- `.github/workflows/ci.yml:212-213` (`npx playwright install --with-deps chromium firefox`, `frontend` job) and `:251` (`npx playwright install --with-deps chromium`, `e2e-stack` job).
- Pin every action and the image by full digest, as the other steps do. Dependabot must still see the image (docker ecosystem) or the version check covers drift.

## Constraints
- Do not skip or weaken the E2E or accessibility tests.

## Done when
- [ ] The `frontend` job runs in the pinned Playwright image and has no browser install step.
- [ ] The version check fails on a mismatch (show it once locally or in a test).
- [ ] In `e2e-stack`, a cache hit skips the browser download, and apt retries before it fails.
- [ ] Job times before and after are in the PR body.
- [ ] `actionlint` passes.
- [ ] Local commit only; the Tech Lead pushes (ADR-014).
