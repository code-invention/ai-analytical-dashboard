---
key: AIAD-235
type: task
title: "Stop committing the generated board; show it in the CI job summary;
  bookkeeping after PRs #16 to #18"
status: done
parent: AIAD-76
labels:
  - devops
  - risk:high
  - sprint-1
estimate: S
rank: 1450
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/26
---
## Goal
The generated board `docs/backlog.md` conflicted on every PR (PRs #13 to #18). Stop committing it: `.gitignore` it, drop the board comparison from `backlog.mjs check`, and render the board into the CI job summary. Also the bookkeeping after PRs #16 to #18 (Tech Lead, 2026-11-12).

Brief: [docs/tasks/AIAD-235.md](../../tasks/AIAD-235.md) · Sprint: 1 · Branch: `chore/AIAD-235-board-not-committed`

## Areas likely touched
- `scripts/backlog.mjs`, `scripts/backlog.test.mjs`, `.gitignore`, `.github/workflows/ci.yml`
- `.claude/skills/work-tracker/adapters/markdown.md`
- AIAD-234 follow-ups: `docs/ai-usage-policy.md` §1, ADR-008, ADR-015, `docs/architecture.md`, `docs/requirements.md`, AIAD-220

## Acceptance checks
- `docs/backlog.md` is not in git and is ignored; `backlog.mjs check` passes without it.
- The `validate-project` job writes the board to the job summary.
- Script tests, `trace.mjs --phase 3` and `validate-project.mjs` pass.

## Dependencies
- AIAD-106

## Log
- 2026-11-12 (orchestrator): created
- 2026-11-12 (orchestrator): backlog -> in_progress
- 2026-11-12 (orchestrator): in_progress -> done
