# AIAD-428: Update fast-uri to 3.1.9 or later in scripts/package-lock.json (Dependabot alerts 2 to 5)

**Story:** AIAD-76 · **Requirement IDs:** none (supply-chain hygiene; no critical CVE) · **Labels:** devops · **Estimate:** S · **Sprint:** 3 (rank 2925)
**Risk:** risk:low — lock file only, a transitive dependency of the project config check; no runtime code. `scripts/` is a Tech Lead merge path: the agent opens the PR, the Tech Lead merges it in person (`code-host` skill).
**Depends on:** none
**Branch:** `chore/AIAD-428-fast-uri` off `development` · **Approx. changed lines:** 10 · **Tokens:** ≈0.3M
**Planned:** 2026-12-09 (planner, sprint-3 planning). Item: `docs/backlog/items/AIAD-428.md`.

## Goal
`scripts/package-lock.json` resolves `fast-uri` 3.1.9 or later, and the four open Dependabot alerts for `fast-uri` (GHSA-w74x-v6f9-j3xg, GHSA-wjr9-j795-jxcr, GHSA-xhq7-xmqj-769h, GHSA-333x-w4r6-6crp; two medium, two low) close after the merge.

## Context
- Why: the lock file has `fast-uri` 3.1.8. It comes through `ajv` (`"fast-uri": "^3.0.1"`), which `scripts/validate-project.mjs` uses. 3.1.9 is inside the range, so only the lock file changes.
- Files to change: `scripts/package-lock.json` only. Command: `npm update fast-uri --prefix scripts`. If npm changes other packages too, keep only the `fast-uri` change (`git diff` must show only the `node_modules/fast-uri` entry).
- CI: the `validate-project` job (`.github/workflows/ci.yml`, line 21) runs the scripts tests, and the `npm audit scripts` step (line 332) reads this lock file.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `code-host` skill (Tech Lead merge paths).

## Constraints
- No change in `scripts/package.json` and no other package version change.
- One PR into `development`, Conventional Commits (`chore(deps): ...`), under 400 changed lines.
- The PR body says that `scripts/` is a Tech Lead merge path and that the Tech Lead merges it.
- The repository is public: no secret or real ID in the PR.

## Out of scope
- `frontend/package-lock.json` (AIAD-429).
- Any other Dependabot alert.

## Done when
- [ ] `npm ls fast-uri --prefix scripts` shows 3.1.9 or later.
- [ ] `npm audit --prefix scripts` reports no `fast-uri` advisory.
- [ ] End-to-end check: `npm ci --prefix scripts && npm test --prefix scripts && node scripts/validate-project.mjs project/project.yaml && node scripts/backlog.mjs check`
- [ ] CI green (the `validate-project` and `audit` steps included); reviewer APPROVE; the Tech Lead merges.
- [ ] After the merge, the Dependabot alerts 2 to 5 are closed (the Orchestrator checks and comments on the item).
- [ ] Item AIAD-428 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
