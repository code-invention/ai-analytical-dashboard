---
key: AIAD-297
type: task
title: Close the @claude mention-run gap in the merge checklist and fix the
  AIAD-294 low findings
status: done
parent: AIAD-96
labels:
  - risk:high
  - sprint-2
---
## Goal
Fix the open findings of the PR #181 review of 2026-12-03 09:09 UTC (AIAD-294). The Tech Lead chose to merge #181 as it is and to track these here.
**Must be done before the next agent merge of a `risk:high` PR.**

Brief: [docs/tasks/AIAD-297.md](../../tasks/AIAD-297.md) · Sprint: 2

## Areas likely touched
- `.claude/skills/code-host/SKILL.md`, `project/decisions/adr-014-tech-lead-approval-on-github-free.md`
- `.claude/commands/fix-review.md`, `.claude/commands/sprint.md`, `.claude/agents/orchestrator.md`
- `docs/backlog/items/AIAD-296.md`

## Acceptance checks
- Medium (security), `SKILL.md:51` and ADR-014:81: the mention-run test of merge checklist condition 1 counts only `@claude` comments from a human author (not a Bot), from the previous `## Code review` (or PR creation) to the latest one; or it requires that no `claude.yml` mention run overlapped the time from the label event to the review. A race (`@claude` just before the label) and a review that quotes `@claude` are both handled.
- Low, `fix-review.md:26`: "If the review has a `Tech Lead check:` line, tell the Tech Lead" is its own step for every review, not only when the risk was raised to `risk:high`.
- Low, `sprint.md:30`: "APPROVE on its last code commit" becomes "APPROVE on the reviewed SHA (merge checklist conditions 1 and 2) and green CI".
- Low: ADR-014 frontmatter and heading, and `orchestrator.md:20`, say "amended 2026-12-02 and 2026-12-03", like `CLAUDE.md` and the skill.
- Low: `docs/prd.md` (lines 44, 390, 393, 394) and `docs/requirements.md:118` disagree. AIAD-296 tracks it; check that it is done before the next `/analyze` gate pack.
- Low: `docs/backlog/items/AIAD-296.md` has the `docs` label.

## Dependencies
- AIAD-294

## Log
- 2026-12-03 (orchestrator): created
- 2026-12-03 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-03 (orchestrator): ready -> done
