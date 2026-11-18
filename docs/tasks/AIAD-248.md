# AIAD-248: Fix the red CI audit job: update frontend dev dependencies for the picomatch and minimatch advisories

**Story:** AIAD-76 · **Labels:** devops · **Estimate:** S · **Sprint:** 1
**Risk:** risk:medium. Changes frontend dev dependencies, the lockfile and the frontend `npm audit` step in CI. No deploy, settings or runtime code change. The audit keeps the same level for every other advisory.
**Depends on:** none
**Branch:** `chore/AIAD-248-frontend-audit-advisories` off `development`
**Follow-up:** AIAD-249 removes the exception.

## Goal
The CI `audit` job fails on every open PR (#50, #51, #52, #53) since 2026-11-18. The step "npm audit frontend (fails on high or critical)" fails. Two upstream advisories cause it:
- picomatch GHSA-fc5q-39xc-vjpf (high). The vulnerable range is `<= 4.0.7`, and **no patched version exists** (latest on npm: 4.0.7). It reaches `frontend/` through vite, vitest, @vitest/coverage-v8, @vitejs/plugin-react, tinyglobby, fdir and jest-util. All are dev dependencies: `npm audit --omit=dev` finds 0 vulnerabilities.
- minimatch GHSA-g3hv-75wg-m249 (moderate). The vulnerable range is `>=7.0.0 <11.0.1`. It is nested under `@typescript-eslint/typescript-estree`.

Tech Lead decision, 2026-11-18, option (c) plus the minimatch fix:
1. Add a documented, time-limited exception for GHSA-fc5q-39xc-vjpf **only**, in the frontend `npm audit` step of `.github/workflows/ci.yml`. The expiry date is **2026-12-18**.
2. Fix minimatch to >= 11.0.1, if the frontend build and tests still pass.

Scope check (orchestrator, `development` 11b2361): the `scripts` audit is green at the high level (1 moderate, fast-uri), and the backend `pip-audit` finds no vulnerabilities. Both are out of scope.

## Changes
- **Exception mechanism** in the frontend audit step of `.github/workflows/ci.yml`:
  - Run `npm audit --audit-level=high --prefix frontend --json` and evaluate the result in the step (for example with `jq` or a short inline `node` script; no new dependency).
  - Fail on every high or critical advisory, except advisories whose only source is GHSA-fc5q-39xc-vjpf. Match the advisory by its GHSA ID or URL in the `via` data, not by package name. A package that is flagged only because it depends on picomatch (vite, vitest, tinyglobby, jest-util and the others) counts as excepted only when every chain that makes it vulnerable ends in GHSA-fc5q-39xc-vjpf.
  - The exception stops applying after 2026-12-18, so the job fails again if the advisory is still open. Use a date check that fails on expiry (for example, the exception is off when `date -u +%F` is later than 2026-12-18). A comment alone is not enough.
  - When the exception is used, print a visible warning (`::warning::`) that names the advisory, the expiry date and AIAD-249.
  - Add a comment above the step that names GHSA-fc5q-39xc-vjpf, the expiry date, the Tech Lead decision of 2026-11-18 and AIAD-249.
  - Keep `--audit-level=high`. Do not add `--omit=dev`. Do not touch the scripts or backend audit steps, other jobs or other workflows. Do not add `.npmrc` audit settings.
  - Prove the mechanism. Test the evaluation logic locally against:
    1. the real audit JSON: passes with the warning;
    2. the same JSON with a faked expiry date in the past: fails;
    3. a JSON with another high advisory added: fails.
    Put the commands and results in the commit body or the item log. If you put the logic in a script file instead of inline, add tests for it.
- **minimatch:** add an `overrides` entry in `frontend/package.json` (or bump the direct dependency) so that the minimatch under `@typescript-eslint/typescript-estree` is >= 11.0.1. Regenerate `frontend/package-lock.json` with `npm install` on Node 22. Do not use `npm audit fix --force`. If the override breaks lint, build or tests, leave it out and record why in the item log.
- **Tracker:** move AIAD-248 to `in_progress` in your first commit. Do not move it to `in_review`; no PR exists yet.

## Workflow change: local commit only (ADR-014)
The agent token has no Workflows permission. End with a local commit on the branch and do not push. The Tech Lead pushes the branch, and then the PR is opened.

## Done when
- [ ] With the exception active, the frontend audit step logic passes on the current lockfile and prints the warning.
- [ ] It fails with a faked expiry date in the past, and it fails for any other high or critical advisory.
- [ ] minimatch is >= 11.0.1 in `frontend/package-lock.json`, or the reason it is left out is in the item log.
- [ ] `npm ci --prefix frontend --ignore-scripts`, `npm run lint --prefix frontend`, `npm test --prefix frontend` and `npm run build --prefix frontend` pass.
- [ ] No new GPL-3.0/AGPL-3.0/SSPL licence.
- [ ] `node scripts/backlog.mjs check` passes.
- [ ] The branch ends with a local commit; nothing is pushed.
