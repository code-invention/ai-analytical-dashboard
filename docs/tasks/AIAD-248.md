# AIAD-248: Fix the red CI audit job: update frontend dev dependencies for the picomatch and minimatch advisories

**Story:** AIAD-76 · **Labels:** devops · **Estimate:** S · **Sprint:** 1
**Risk:** risk:medium. Changes frontend dev dependencies and the lockfile only. No workflow, deploy, settings or runtime code change. Raise the risk if the fix needs more.
**Depends on:** none
**Branch:** `chore/AIAD-248-frontend-audit-advisories` off `development`

## Goal
The CI `audit` job fails on every open PR (#50, #51, #52, #53) since 2026-11-18. The step "npm audit frontend (fails on high or critical)" fails. New upstream advisories cause it:
- picomatch GHSA-fc5q-39xc-vjpf
- minimatch GHSA-g3hv-75wg-m249

They reach `frontend/` through vite, vitest, @vitest/coverage-v8, @vitejs/plugin-react, tinyglobby, fdir and jest-util (12 high, 6 moderate, 0 critical). The Tech Lead approved option (a) on 2026-11-18: update the dependencies so that the audit passes again.

Scope check (orchestrator, 2026-11-18, on `development` 11b2361):
- `npm audit --audit-level=high --prefix frontend`: red (18 vulnerabilities, 12 high).
- `npm audit --audit-level=high --prefix scripts`: green at the high level (1 moderate, fast-uri). Out of scope.
- `pip-audit` backend: "No known vulnerabilities found". Out of scope.

## Changes
- Update the affected packages in `frontend/` to versions without the advisories. Prefer, in this order:
  1. Version bumps of the direct dev dependencies (within the current major, if a fixed version exists).
  2. `overrides` in `frontend/package.json` for the transitive packages (picomatch, minimatch, and others if needed), pinned to fixed versions. Add a short comment in the PR body (JSON has no comments) that names each advisory per override.
- Regenerate `frontend/package-lock.json` with `npm install` (Node 22). Do not use `npm audit fix --force`.
- Do not change the `audit` job, `--audit-level`, other CI checks or `.github/workflows/`. Do not add `.npmrc` audit settings or ignore lists.
- Do not touch the `scripts/` or `backend/` dependencies.
- A major version bump of vite, vitest or React needs a note in the PR on why; avoid it if an override works.

## Done when
- [ ] `npm audit --audit-level=high --prefix frontend` passes locally (paste the summary in the PR body).
- [ ] `npm ci --prefix frontend --ignore-scripts`, `npm run lint --prefix frontend`, `npm test --prefix frontend` and `npm run build --prefix frontend` pass.
- [ ] The SBOM and licence checks stay green (no new GPL-3.0/AGPL-3.0/SSPL licence).
- [ ] `node scripts/backlog.mjs check` passes.
- [ ] CI is green on the PR, including `audit`.
