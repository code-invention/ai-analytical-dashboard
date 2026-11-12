# AIAD-236: Keep runtime versions under review: Dependabot ignores runtime major and minor upgrades

**Story:** AIAD-76 · **Requirement IDs:** none (CI configuration) · **Labels:** devops · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Changes `.github/` CI configuration and the update path of the Production images (ADR-010 hand review; ADR-014).
**Depends on:** AIAD-106
**Branch:** `chore/AIAD-236-dependabot-major-pins` off `development`
**ADRs:** ADR-001 (stack), ADR-014

## Goal
The Dependabot config from AIAD-106 opened runtime upgrades that go against the stack decisions: Node 22 to 25 (not LTS, #19), Python 3.12 to 3.15 (#20), nginx 1.28 stable to 1.31 mainline (#21) and `@types/node` 22 to 26 (#25). Dependabot keeps digests and patch versions current, but ignores:
- semver-major updates of `node` (frontend image) and `@types/node`;
- semver-major and semver-minor updates of `python` (backend image) and `nginxinc/nginx-unprivileged`.

A runtime upgrade is a reviewed task with its own PR.

## Also in this PR (PR #26 review, Tech Lead 2026-11-12)
- AIAD-235 to `done` with its PR link; `docs/plan.md` counts and lanes recounted from the item files.
- The PR #17 notes become "Done when" checks in the AIAD-128 and AIAD-114 briefs.
- Consent wording: no client consent of any kind (Tech Lead, confirmed 2026-11-12) in the policy, ADR-008 and REQ-078.

## Constraints
- No change to workflows, hooks or the sandbox.
- Library majors (for example eslint 10 in #23 and #24) and the actions group (#22) stay open for normal review.

## Done when
- [ ] `.github/dependabot.yml` has the ignore rules above and parses as YAML.
- [ ] `backlog.mjs check`, `trace.mjs --phase 3`, `validate-project.mjs` and the script tests pass.
- [ ] After the merge, the Tech Lead closes #19, #20, #21 and #25.
