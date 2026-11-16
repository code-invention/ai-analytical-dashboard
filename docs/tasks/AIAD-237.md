# AIAD-237: Dependabot triage: hold ESLint 10 until eslint-plugin-jsx-a11y supports it

**Story:** AIAD-76 · **Requirement IDs:** none (CI configuration) · **Labels:** devops · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Changes `.github/` CI configuration (ADR-010 hand review; same rule as AIAD-236).
**Depends on:** AIAD-236
**Branch:** `chore/AIAD-237-dependabot-triage` off `development`
**ADRs:** ADR-014

## Goal
Dependabot PRs #23 (`@eslint/js` 9 to 10) and #24 (`eslint` 9 to 10) fail CI. `npm ci` stops with `ERESOLVE`, because `eslint-plugin-jsx-a11y` 6.10.2 accepts only `eslint` up to `^9`. The accessibility lint is a team standard, so the plugin stays. Dependabot ignores semver-major updates of `eslint` and `@eslint/js` in `/frontend`. Minor and patch updates continue.

## Constraints
- No change to workflows, hooks or the sandbox.
- The actions group (#22) stays open. It is handled after PR #32 (AIAD-111) merges, because both change the deploy workflows.

## Done when
- [x] `.github/dependabot.yml` has the two ignore rules with a comment that names the plugin, and it parses as YAML.
- [x] `backlog.mjs check`, `validate-project.mjs` and the script tests pass.
- [x] #23 and #24 are closed with a comment that links this item.

Follow-up (not part of this task, tracked as AIAD-240, created in PR #41): remove the rules when a release of `eslint-plugin-jsx-a11y` accepts `eslint` 10; then ESLint 10 is a reviewed task with its own PR.
