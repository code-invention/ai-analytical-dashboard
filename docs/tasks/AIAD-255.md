# AIAD-255: Dependabot: ignore semver-major updates of actions/checkout

**Story:** AIAD-76 · **Requirement IDs:** none (CI maintenance) · **Labels:** devops · **Estimate:** S · **Sprint:** 1
**Risk:** risk:low. Changes only `.github/dependabot.yml`. The file is under `.github/`, so the task ends with a local commit and the Tech Lead pushes it (ADR-014). No agent runs `git push`.
**Depends on:** none
**Branch:** `chore/AIAD-255-dependabot-checkout-major` off `development`
**ADRs:** ADR-014

## Goal
Dependabot stops proposing semver-major updates of `actions/checkout`. Minor and patch updates still arrive.

## Context
- Tech Lead decision 2026-11-24.
- `.github/workflows/claude.yml` holds `actions/checkout` at v4 on purpose: claude-code-action issue 1721; checkout v6 and later break it.
- `ci.yml` and the other workflows use checkout v7.0.1 and still get minor and patch updates.
- Dependabot PR #75 (grouped "actions" update) moves claude.yml to a new major. After this task merges, the Orchestrator comments `@dependabot recreate` on #75, so it keeps only the setup-uv 10.4.0 bump.

## Changes
- In `.github/dependabot.yml`, in the `github-actions` entry, add:
  ```yaml
  ignore:
    - dependency-name: "actions/checkout"
      update-types: ["version-update:semver-major"]
  ```
- Add a one-line comment that says why (claude.yml stays on checkout v4; claude-code-action issue 1721).
- Change nothing else.

## Done when
- The YAML is valid, and `node scripts/validate-project.mjs` and `node scripts/backlog.mjs check` pass.
- One local commit, Conventional Commits message. No push.
