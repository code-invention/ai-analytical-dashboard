# AIAD-249: Remove the CI audit exception for picomatch GHSA-fc5q-39xc-vjpf when a fix ships, or by 2026-12-18

**Story:** AIAD-76 · **Requirement IDs:** none (CI maintenance; `CLAUDE.md`: no critical CVEs, audit in CI) · **Labels:** devops · **Estimate:** S · **Sprint:** 1 (ranked last; moved from Sprint 2 by the Tech Lead on 2026-11-19)
**Risk:** risk:high (confirmed by the Tech Lead, 2026-11-19). Changes `.github/workflows/ci.yml` (infrastructure; workflow handoff, ADR-014), the frontend lockfile and the CI audit gate. Only the Tech Lead merges the PR.
**Depends on:** AIAD-248 (done). Start condition: picomatch ships a fixed version (see Step 1). Hard stop: the exception expires after 2026-12-18, so the CI `audit` job fails again from 2026-12-19.
**Branch:** `ci/AIAD-249-remove-picomatch-audit-exception` off `development`
**ADRs:** ADR-014 (`project/decisions/adr-014-tech-lead-approval-on-github-free.md`)

## Goal
The CI `audit` job checks the frontend with plain `npm audit --audit-level=high --prefix frontend` again, with no exception, and it is green because the frontend lockfile uses a picomatch version that fixes GHSA-fc5q-39xc-vjpf. If no fix exists in time, the Tech Lead decides again before the exception expires.

## Context
- Tech Lead decision, 2026-11-18 (AIAD-248): a time-limited exception for picomatch GHSA-fc5q-39xc-vjpf (high, vulnerable range `<= 4.0.7`), until **2026-12-18** (UTC). On 2026-12-19 the `audit` job fails again by itself.
- Status on 2026-11-19: the latest picomatch on npm is 4.0.7, so no fix exists yet. picomatch reaches `frontend/` only through dev dependencies: vite, vitest, @vitest/coverage-v8, @vitejs/plugin-react, tinyglobby, fdir and jest-util.
- **Where the exception lives** (checked on `development` d1e3cd4). The item first named only `ci.yml`; the logic is in `scripts/`:
  - `scripts/audit-gate.mjs`: the `EXCEPTION` constant (`id`, `expires: '2026-12-18'`, `followUp: 'AIAD-249'`) and the gate logic. It exists only for this exception (its header says "Removal: AIAD-249").
  - `scripts/audit-gate.test.mjs`: the tests of that logic. They run in the `validate-project` job (`npm test --prefix scripts`, line coverage >= 80%).
  - `.github/workflows/ci.yml`, job `audit`: a five-line comment block, the step name "npm audit frontend (fails on high or critical; GHSA-fc5q-39xc-vjpf excepted until 2026-12-18)", and a run block that writes `npm audit --json` to `$RUNNER_TEMP/frontend-audit.json` and pipes it to `node scripts/audit-gate.mjs`.
  - History only, do not change: `docs/tasks/AIAD-248.md`, `docs/backlog/items/AIAD-248.md`, `docs/metrics.md`.
- `frontend/package.json` already has an `overrides` block (minimatch under `@typescript-eslint/typescript-estree`, AIAD-248). Keep it.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Changes
### Step 1: check for the fix
- Read the "Patched versions" field of https://github.com/advisories/GHSA-fc5q-39xc-vjpf and run `npm view picomatch versions --json`.
- **No patched version yet:** do not change any file. Comment on the item (`node scripts/backlog.mjs comment AIAD-249 "..."`) with the date and the result, and tell the Orchestrator. From 2026-12-11 (one week before expiry), the Orchestrator asks the Tech Lead to decide again. Options for the Tech Lead: (a) extend the date: change `expires` in `scripts/audit-gate.mjs` and its tests, and the date in the `ci.yml` step name and comment (workflow handoff); (b) let the job fail from 2026-12-19 until a fix ships; (c) another mechanism, for example `--omit=dev` for the frontend audit (this weakens the audit for every dev dependency, so it needs an explicit Tech Lead decision).
- **A patched version exists:** continue with Step 2.

### Step 2: update picomatch
- First try a normal update: `npm update --prefix frontend` for the packages that bring in picomatch, if their new versions depend on the fixed picomatch. Use Node 22.
- If they do not, add `"picomatch": "<fixed version>"` to the existing `overrides` in `frontend/package.json`, and run `npm install --prefix frontend` to regenerate `frontend/package-lock.json`.
- If the fix exists only in a new major version (for example picomatch 5) and the dependents ask for `^4`, test the override fully (lint, tests, build, E2E). If anything breaks, stop and tell the Orchestrator; do not force it.
- Never use `npm audit fix --force`.

### Step 3: remove the exception
- `.github/workflows/ci.yml`, job `audit`: delete the comment block about the exception. Replace the step with:
  ```yaml
  - name: npm audit frontend (fails on high or critical)
    run: npm audit --audit-level=high --prefix frontend
  ```
  The comment "npm audit reads the lockfile only; no install needed." stays. Do not change the `scripts` audit step, the `pip-audit` step or any other job.
- Delete `scripts/audit-gate.mjs` and `scripts/audit-gate.test.mjs` (YAGNI: no other exception uses them).
- Check that no other file calls `audit-gate`: `git grep -n "audit-gate\|GHSA-fc5q-39xc-vjpf" -- .github scripts frontend` prints nothing (the same command as in Done when). (Without the pathspec, the command also lists docs and backlog files that only record the history.)

## Constraints
- **Workflow handoff (ADR-014):** this task changes `.github/workflows/`. Commit on the branch and do not push. Tell the Orchestrator. The Tech Lead pushes the branch with the full login; then the Orchestrator opens the PR. Every review fix on this branch follows the same rule.
- **Merge conflict with AIAD-250 and AIAD-242.** Both change `ci.yml` (other jobs). Merge `origin/development` into the branch before the handoff, resolve any conflict, and run actionlint again.
- Keep `--audit-level=high`. Do not add `--omit=dev`, `.npmrc` audit settings or a new exception.
- No new GPL-3.0/AGPL-3.0/SSPL licence. No new direct dependency.
- One PR into `development`, Conventional Commits, under 400 changed lines.

## Out of scope
- The `scripts` audit (1 moderate advisory, fast-uri) and the backend `pip-audit`.
- Other frontend dependency upgrades that the picomatch fix does not need (Dependabot handles them; ESLint 10 and TypeScript 7 are AIAD-240 and AIAD-241).

## Done when
- [ ] `npm audit --audit-level=high --prefix frontend` exits 0 on the branch, with no GHSA-fc5q-39xc-vjpf in `npm audit --prefix frontend --json`.
- [ ] `npm ci --prefix frontend --ignore-scripts`, `npm run lint --prefix frontend`, `npm test --prefix frontend`, `npm run build --prefix frontend` and `npm run e2e --prefix frontend` pass.
- [ ] `npm test --prefix scripts` passes (coverage >= 80% without the deleted files).
- [ ] `git grep -n "audit-gate\|GHSA-fc5q-39xc-vjpf" -- .github scripts frontend` prints nothing.
- [ ] `actionlint` is clean on `ci.yml`: `docker run --rm -v "$PWD:/repo" -w /repo rhysd/actionlint@sha256:887a259a5a534f3c4f36cb02dca341673c6089431057242cdc931e9f133147e9 -color .github/workflows/ci.yml`
- [ ] The CI `audit` job is green on the PR. Reviewer APPROVE; Tech Lead merge on the code host (risk:high, ADR-014).
- [ ] `node scripts/backlog.mjs check` passes. Item AIAD-249 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
- [ ] Or, if no fix exists: the item has a comment with the check result, and the Tech Lead decided again before 2026-12-18 (the decision is in the item log).
