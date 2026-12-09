# AIAD-429: Update minimatch to 11.0.10 or later in frontend/package-lock.json (Dependabot alert 1)

**Story:** AIAD-76 · **Requirement IDs:** none (supply-chain hygiene; no critical CVE) · **Labels:** frontend · **Estimate:** S · **Sprint:** 3 (rank 2926)
**Risk:** risk:low — dev dependency of the linter, lock file only; not in the runtime bundle. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `chore/AIAD-429-minimatch` off `development` · **Approx. changed lines:** 10 · **Tokens:** ≈0.3M
**Planned:** 2026-12-09 (planner, sprint-3 planning). Item: `docs/backlog/items/AIAD-429.md`.

## Goal
`frontend/package-lock.json` resolves `minimatch` 11.0.10 or later under `@typescript-eslint/typescript-estree`, and Dependabot alert 1 (low, GHSA-3924-r96c-gp9w) closes after the merge.

## Context
- Why: the lock file has `node_modules/@typescript-eslint/typescript-estree/node_modules/minimatch` 11.0.9. `frontend/package.json` has the override `"@typescript-eslint/typescript-estree": { "minimatch": "^11.0.1" }`, so 11.0.10 is inside the range.
- Files to change: `frontend/package-lock.json`. Command: `cd frontend && npm update minimatch`. If npm keeps 11.0.9, raise the override to `^11.0.10` in `frontend/package.json` and run `npm install --ignore-scripts`. Keep only the `minimatch` change.
- CI: the `sbom` job and the `npm audit frontend` step (`.github/workflows/ci.yml`, line 330) read this lock file.
- File overlap: any other task that changes `frontend/package.json` or `frontend/package-lock.json`. Do not run them in one batch.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `sbom` skill.

## Constraints
- No other package version change. No new dependency.
- One PR into `development`, Conventional Commits (`chore(deps): ...`), under 400 changed lines.
- Do not change a Tech Lead merge path (the list in the `code-host` skill). This task needs no change in `.github/workflows/`: a change there ends with a local commit that the Tech Lead pushes (ADR-014).
- The repository is public: no secret or real ID in the PR.

## Out of scope
- `scripts/package-lock.json` (AIAD-428).
- A major update of `@typescript-eslint` or ESLint.

## Done when
- [ ] `cd frontend && npm ls minimatch` shows 11.0.10 or later under `@typescript-eslint/typescript-estree`.
- [ ] `cd frontend && npm audit` reports no `minimatch` advisory.
- [ ] End-to-end check: `cd frontend && npm ci --ignore-scripts && npm run lint && npm test`
- [ ] CI green (the `sbom` and `audit` steps included); reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] After the merge, Dependabot alert 1 is closed (the Orchestrator checks and comments on the item).
- [ ] Item AIAD-429 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
