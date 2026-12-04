---
key: AIAD-307
type: task
title: Make scripts/ a Tech Lead merge path
status: done
parent: AIAD-96
labels:
  - docs
  - risk:high
  - sprint-2
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/200
---
## Goal
Apply the Tech Lead decision of 2026-12-03 on finding 1 of the last PR #199 review, option (a). `scripts/` (the whole folder) becomes a Tech Lead merge path, because the hooks, the dev container, the permissions and the CI checks run these scripts. No agent merges a PR that changes `scripts/`.

Brief: [docs/tasks/AIAD-307.md](../../tasks/AIAD-307.md) · Sprint: 2

## Areas likely touched
- `.claude/skills/code-host/SKILL.md`, `CLAUDE.md`, `.claude/agents/orchestrator.md`, `docs/ai-usage-policy.md`
- `project/decisions/adr-014-tech-lead-approval-on-github-free.md`
- `docs/backlog/items/AIAD-296.md`, `AIAD-304.md`, `AIAD-306.md`

## Acceptance checks
- The Tech Lead merge path list in the `code-host` skill holds `scripts/`. The always-check list no longer names `scripts/` separately.
- `CLAUDE.md`, `docs/ai-usage-policy.md` and the orchestrator agent agree with the skill.
- ADR-014 has a dated amendment line for AIAD-307. The AIAD-306 text above it stays.
- AIAD-304 has a log line: its `Tech Lead: approve` done-when clause no longer applies after AIAD-306.
- AIAD-296 records the Tech Lead's confirmation of the `docs/prd.md` wording and is `done`. AIAD-306 is `done`.
- `node scripts/validate-project.mjs` and `node scripts/backlog.mjs check` pass.

## Dependencies
- AIAD-306

## Log
- 2026-12-03 (orchestrator): created
- 2026-12-03 (orchestrator): backlog -> in_progress
- 2026-12-03 (orchestrator): in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
