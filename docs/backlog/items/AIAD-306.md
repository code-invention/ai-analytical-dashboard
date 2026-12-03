---
key: AIAD-306
type: task
title: Let agents merge on APPROVE without a Tech Lead comment; keep the Tech
  Lead merge paths
status: done
parent: AIAD-96
labels:
  - docs
  - risk:high
  - sprint-2
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/199
---
## Goal
Apply the Tech Lead decision of 2026-12-03. Agents merge every PR on APPROVE when the merge checklist holds, for every risk label. A `Tech Lead check:` line or a change to an always-check path no longer holds the merge, and no `Tech Lead: approve` comment is needed. The Tech Lead still merges in person every PR that changes a Tech Lead merge path. `/sprint` starts 4 tasks when no number is given.

Brief: [docs/tasks/AIAD-306.md](../../tasks/AIAD-306.md) · Sprint: 2

## Areas likely touched
- `CLAUDE.md`, `.claude/skills/code-host/SKILL.md`, `.claude/agents/orchestrator.md`, `.claude/agents/code-reviewer.md`
- `.claude/commands/sprint.md`, `.claude/commands/fix-review.md`, `.claude/commands/status.md`, `.claude/commands/sprint-review.md`
- `project/decisions/adr-014-tech-lead-approval-on-github-free.md`, `project/decisions/gate-3.md`
- `docs/ai-usage-policy.md`, `docs/prd.md` (merge-rule lines only, see AIAD-296)
- `project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`, `docs/architecture.md`, `docs/requirements.md`, `project/project.yaml`, `project/project.example.yaml`, `project/project.schema.json`

## Acceptance checks
- The merge checklist in the `code-host` skill has no condition that waits for a `Tech Lead: approve` comment.
- `Tech Lead check:` lines and always-check paths are information for the Tech Lead in the sprint status and the sprint review.
- The Tech Lead merge paths stay: no agent merges a PR that changes one. The list also holds `.devcontainer/`, `.husky/`, `.claude.json`, `CLAUDE.local.md`, `AGENTS.md`, `.gitleaks.toml` and `.gitleaksignore`.
- Conditions 1 to 5, the Dev deploy check, the `.github/workflows/` batch of one, "never merge into `main`" and the gates stay as they are.
- `/sprint` without a number picks up to 4 tasks.
- ADR-014 has a dated amendment of 2026-12-03; the history above it stays.
- `node scripts/validate-project.mjs` passes.

## Dependencies
- AIAD-297

## Log
- 2026-12-03 (orchestrator): created
- 2026-12-03 (orchestrator): backlog -> in_progress
- 2026-12-03 (orchestrator): in_progress -> in_review
- 2026-12-03 (orchestrator): fix-review round 1 on PR #199: findings 1-5 fixed in f36fcbd (Tech Lead chose option (a) for finding 1); new review requested.
- 2026-12-03 (orchestrator): in_review -> done
