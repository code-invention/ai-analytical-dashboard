# AIAD-233: Apply the remaining ADR-014 rule edits: CLAUDE.md, code-host skill, /sprint, architecture

**Story:** AIAD-76 · **Requirement IDs:** none (process rules only) · **Labels:** docs · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Changes the merge rule for `risk:high` PRs. Only the Tech Lead merges this PR (ADR-014).
**Depends on:** AIAD-231
**Branch:** `docs/AIAD-233-adr-014-rule-edits` off `development`
**ADRs:** ADR-014 (`project/decisions/adr-014-tech-lead-approval-on-github-free.md`), ADR-010 (`project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`)

## Goal
Apply the rows of the ADR-014 "Rule edits after acceptance" table that AIAD-231 did not apply, in one PR (Tech Lead, 2026-11-11):
- `CLAUDE.md`, section Risk: on GitHub Free the approval is the Tech Lead's own merge; agents never merge a `risk:high` PR.
- `.claude/skills/code-host/SKILL.md`: the approvals check gives no result; only the Tech Lead merges a `risk:high` PR.
- `.claude/commands/sprint.md`: a `risk:high` PR waits for the Tech Lead's merge; a task that changes `.github/workflows/` ends with a local commit and the Tech Lead pushes it.
- `docs/architecture.md`: the OQ-30 row and risk 2 name the restricted agent token, not a bot.
- For consistency (PR #11 review): `.claude/agents/orchestrator.md`, `.claude/agents/code-reviewer.md`, `.claude/commands/fix-review.md`, `.claude/commands/setup-project.md`, `project/project.yaml` (comment) and `docs/prd.md` §7 (Tech Lead allowed the edit, 2026-11-11).

Also in this PR: notes on AIAD-111 and AIAD-214 for the findings that the last PR #10 review left open (concurrency group, artifact retention), and two AIAD-214 text fixes.

## Constraints
- No change to `.claude/settings.json`, hooks or the sandbox.
- One PR into `development`, Conventional Commits.

## Done when
- [ ] The four files say what the ADR-014 table says, and the table marks each row "Done in AIAD-233".
- [ ] No file in the repository still describes a bot account for agents as the plan.
- [ ] `backlog.mjs check`, `trace.mjs --phase 3`, `validate-project.mjs` and the script tests pass.
