# AIAD-285: Stop PRs merging while behind development

**Labels:** devops · **Estimate:** S · **Sprint:** 2
**Risk:** risk:medium — Changes the merge process and agent instructions (`.claude/`); the Tech Lead reviews the `.claude/` changes.
**Depends on:** none
**Branch:** `chore/AIAD-285-merge-only-up-to-date` off `development`
**ADRs:** ADR-014 (Tech Lead approval on GitHub Free)

## Why
On 2026-12-01, #140 (AIAD-272) changed `run_backfill`, and #138 (AIAD-274) added a test that used the old signature. Each PR was green on its own base. After both merged, mypy failed on `development` until #144.

## Goal
A PR merges into `development` only when its head contains the current `origin/development` head and CI is green on that head.

## Options to compare (recommend one in the PR)
1. **GitHub branch protection: "Require branches to be up to date before merging".** First check whether the repository's plan allows branch protection on a private repository (ADR-014 says GitHub Free). Record the result.
2. **A rule in our own flow:** before any squash-merge, `git merge-base --is-ancestor origin/development <PR head>` must succeed and CI must be green on that head. Otherwise, merge `origin/development` into the branch, push and wait for CI. Write it into the `/sprint` command (step 4) and the `code-host` skill (merge row).

## Context
- `.claude/commands/` or `.claude/skills/` for `/sprint`, `.claude/skills/code-host/SKILL.md`, `project/decisions/adr-014-tech-lead-approval-on-github-free.md`.

## Done when
- [ ] The PR body compares both options and gives a recommendation.
- [ ] If option 1 is available, the setting is documented for the Tech Lead to switch on (agents do not change repository settings).
- [ ] The rule from option 2 is in `/sprint` and in the `code-host` skill.
- [ ] The Tech Lead reviewed the `.claude/` changes.
