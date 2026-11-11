# AIAD-232: Check whether the claude.yml review job runs hooks from the PR checkout

**Story:** AIAD-76 · **Requirement IDs:** none · **Labels:** devops · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — The `review` job holds `CLAUDE_CODE_OAUTH_TOKEN` and the Claude GitHub App token (ADR-014, `claude.yml` jobs).
**Depends on:** none
**Branch:** `ci/AIAD-232-review-job-hooks` off `development` (only if a change is necessary)
**ADRs:** ADR-014 (`project/decisions/adr-014-tech-lead-approval-on-github-free.md`)

## Goal
The PR #8 review (2026-11-11 11:59 UTC) asks: does `anthropics/claude-code-action` in the `review` job load `.claude/settings.json` hooks from the PR checkout? Agents can change that file. If the action runs those hooks, a PR can run code with the job's secrets, which ADR-014 does not list.

## Done when
- [ ] The answer is recorded on this item, with the source (the action's documentation or code).
- [ ] If the hooks run: a proposal to the Tech Lead (for example, check out the base branch's `.claude/`, or turn off project settings in the action), and the ADR-014 residual-risk entry updated. Workflow changes follow the workflow handoff (ADR-014).
