---
key: AIAD-294
type: task
title: Let agents merge PRs of every risk level after the full merge checklist
status: done
parent: AIAD-96
labels:
  - devops
  - risk:high
  - sprint-2
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/181
---
## Goal
The Tech Lead decided on 2026-12-02 that agents (the Orchestrator) merge PRs of every risk label, `risk:high` included. The approval of a `risk:high` PR is the merge checklist that the Orchestrator already runs before it reports "ready to merge". The Tech Lead no longer has to merge `risk:high` PRs.
Write this rule change into ADR-014 (dated amendment) and into every agent, command, skill and policy text that states the old rule.

Brief: [docs/tasks/AIAD-294.md](../../tasks/AIAD-294.md) · Sprint: 2 · Branch: `chore/AIAD-294-agents-merge-all-risks`

## Areas likely touched
- `project/decisions/adr-014-tech-lead-approval-on-github-free.md`, `CLAUDE.md`, `.claude/skills/code-host/SKILL.md`, `.claude/commands/sprint.md`
- `.claude/agents/*.md`, `.claude/commands/{fix-review,status,setup-project,sprint-review}.md`, `.claude/skills/work-tracker/adapters/markdown.md`, `docs/ai-usage-policy.md`, `docs/architecture.md` (CI/CD diagram)

## Acceptance checks
- ADR-014 has a dated amendment section (2026-12-02). The old decision text stays and is marked as replaced.
- The `code-host` skill has one merge checklist with 7 conditions (APPROVE on the reviewed SHA from the review job; only `docs/backlog/items/` changes after it, checked against `git merge-tree`; close step, also for a train; AIAD-285 or train check with `--match-head-commit`; done-when items met; no open `Tech Lead check:`, cleared only by `Tech Lead: approve`; always-check paths answered), the one list of always-check paths, the Tech Lead merge paths, and the duty to confirm the Dev deploy after the merge. Other files refer to it.
- The `code-reviewer` can ask for the Tech Lead with a `Tech Lead check:` line; the Orchestrator then asks the Tech Lead before the merge.
- No file outside history (old briefs, backlog items, sprint reviews, gate files) still says that only the Tech Lead merges `risk:high` PRs.
- Unchanged: no merge into `main`, no Production deploy, gates need the Tech Lead, release PRs stay with the Tech Lead, no force-push.

## Dependencies
- AIAD-293

## Log
- 2026-12-02 (orchestrator): created
- 2026-12-02 (orchestrator): backlog -> in_progress
- 2026-12-02 (orchestrator): in_progress -> in_review
- 2026-12-03 (orchestrator): in_review -> done
