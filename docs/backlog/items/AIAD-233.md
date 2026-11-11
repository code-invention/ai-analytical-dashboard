---
key: AIAD-233
type: task
title: "Apply the remaining ADR-014 rule edits: CLAUDE.md, code-host skill,
  /sprint, architecture"
status: in_review
parent: AIAD-76
labels:
  - docs
  - risk:high
  - sprint-1
estimate: S
rank: 1448
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/11
---
## Goal
Apply the remaining ADR-014 rule edits (CLAUDE.md, code-host skill, /sprint, architecture) in one PR, plus the open PR #10 review notes on AIAD-111 and AIAD-214.

Brief: [docs/tasks/AIAD-233.md](../../tasks/AIAD-233.md) · Sprint: 1 · Branch: `docs/AIAD-233-adr-014-rule-edits`

## Areas likely touched
- `CLAUDE.md`
- `.claude/skills/code-host/SKILL.md`
- `.claude/commands/sprint.md`
- `docs/architecture.md`
- `project/decisions/adr-014-tech-lead-approval-on-github-free.md`

## Acceptance checks
- The four files say what the ADR-014 table says, and the table marks each row "Done in AIAD-233".
- No file in the repository still describes a bot account for agents as the plan.
- `backlog.mjs check`, `trace.mjs --phase 3`, `validate-project.mjs` and the script tests pass.

## Dependencies
- AIAD-231

## Log
- 2026-11-11: created
- 2026-11-11: backlog -> in_review
- 2026-11-11: PR #11 review round 1: 7 findings fixed
