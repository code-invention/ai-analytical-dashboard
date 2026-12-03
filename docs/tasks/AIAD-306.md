# AIAD-306: Let agents merge on APPROVE without a Tech Lead comment; keep the Tech Lead merge paths

Risk: high (the text changes the merge rule of ADR-014; it changes Tech Lead merge paths, so the Tech Lead merges it in person). Sprint 2. Parent AIAD-96. Depends on AIAD-297.

## Goal
Apply the Tech Lead decision of 2026-12-03. Agents merge every PR on APPROVE when the merge checklist holds, for every risk label. A `Tech Lead check:` line and a change to an always-check path are information for the Tech Lead, not a merge gate. No `Tech Lead: approve` comment is needed. The Tech Lead still merges in person every PR that changes a Tech Lead merge path. `/sprint` starts up to 4 tasks when no number is given.

## Scope
- `.claude/skills/code-host/SKILL.md`: remove merge checklist conditions 6 and 7. Add `.devcontainer/`, `.husky/`, `.claude.json`, `CLAUDE.local.md`, `AGENTS.md`, `.gitleaks.toml` and `.gitleaksignore` to the Tech Lead merge paths (Tech Lead decision, option (a) of finding 1 of the PR #199 review). The always-check list keeps `.github/`, `deploy/`, `scripts/`, the Dockerfiles and `.gitmodules`.
- `CLAUDE.md` (Risk), `.claude/agents/orchestrator.md`, `.claude/agents/code-reviewer.md`, `docs/ai-usage-policy.md`: the same rule in short.
- `.claude/commands/sprint.md`, `fix-review.md`, `status.md`, `sprint-review.md`: Tech Lead checks are reported, not waited for. Default batch of 4.
- `project/decisions/adr-014-tech-lead-approval-on-github-free.md`: a dated amendment of 2026-12-03 with the residual risk and ADR-010's review by hand. Mark the replaced conditions 6 and 7.
- `project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`, `docs/architecture.md` (OQ-30 row), `project/decisions/gate-3.md`: mark the changed review by hand and the replaced Gate 3 note text.
- `docs/prd.md`: the merge-rule lines only (AIAD-296).
- `project/project.yaml`, `project/project.example.yaml`, `project/project.schema.json`, `docs/requirements.md:118`: the Tech Lead reads Tech Lead checks; the Tech Lead no longer answers them.

## Out of scope
- `.github/workflows/`, scripts and code.
- The history text of ADR-014 and Gate 3 above the new amendment and note, apart from the inline "replaced" markers.

## Done when
- The acceptance checks in `docs/backlog/items/AIAD-306.md` hold.
- `node scripts/validate-project.mjs` and `node scripts/backlog.mjs check` pass.
- The Tech Lead merges the PR in person (Tech Lead merge paths).
