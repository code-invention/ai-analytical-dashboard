# AIAD-239: Dependabot triage: hold TypeScript 7 until typescript-eslint supports it

**Story:** AIAD-76 · **Requirement IDs:** none (CI configuration) · **Labels:** devops · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Changes `.github/` CI configuration (ADR-010 hand review; same rule as AIAD-236 and AIAD-237).
**Depends on:** AIAD-237
**Branch:** `chore/AIAD-239-dependabot-typescript-hold` off `development`
**ADRs:** ADR-001 (stack), ADR-014

## Goal
Dependabot PR #38 (`typescript` 5.9 to 7.0) fails CI. `npm ci` stops with `ERESOLVE`, because `typescript-eslint` 8.72.2 does not accept TypeScript 7. TypeScript 7 is the new native compiler and changes several defaults, so the upgrade is a planned task, not a Dependabot bump. Dependabot ignores semver-major updates of `typescript` in `/frontend`. Minor and patch updates continue.

## Constraints
- No change to workflows, hooks or the sandbox.

## Done when
- [ ] `.github/dependabot.yml` has the ignore rule with a comment that names `typescript-eslint`, and it parses as YAML.
- [ ] `backlog.mjs check`, `validate-project.mjs` and the script tests pass.
- [ ] #38 is closed with a comment that links this item.

Follow-up (not part of this task, tracked as AIAD-241): when `typescript-eslint` supports TypeScript 7, plan the upgrade as a reviewed task with its own PR, and remove the rule.
