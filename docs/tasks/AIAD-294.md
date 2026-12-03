# AIAD-294: Agents merge PRs of every risk label after the merge checklist

Risk: high (the text relaxes the ADR-014 control that only the Tech Lead merges `risk:high` PRs; this PR still follows the old rule, so only the Tech Lead merges it). Sprint 2. Parent AIAD-96.

## Goal
Record the Tech Lead decision of 2026-12-02: the Orchestrator merges PRs of every risk label when the merge checklist is all green. Keep the history of ADR-014.

## Scope
- ADR-014: a dated amendment section; mark the replaced decision text.
- `.claude/skills/code-host/SKILL.md`: the merge checklist, in one place.
- `CLAUDE.md`, `.claude/commands/sprint.md`, `.claude/commands/fix-review.md`, `.claude/agents/*.md`, `.claude/commands/status.md`, `.claude/commands/setup-project.md`, `.claude/commands/sprint-review.md`, `.claude/skills/work-tracker/adapters/markdown.md`, `docs/ai-usage-policy.md`, `docs/architecture.md`, `docs/plan.md` (risk register), `docs/requirements.md`, `project/project.yaml`, `project/project.example.yaml`, `project/project.schema.json`: replace the old rule text.

- `project/decisions/gate-3.md`: a dated post-approval note on decision 8 and the AIAD-99 control.

## Out of scope
- Old task briefs, backlog items, sprint reviews and gate files (history). Exception: the post-approval note in `project/decisions/gate-3.md` (see Scope).
- `docs/prd.md` (owned by the Tech Lead): lines 44, 390, 393 and 394 still state the old rule. The Tech Lead updates the PRD (backlog item AIAD-296).
- `docs/open-questions.md` (answered history).
- `.github/workflows/`.

## Done when
- The acceptance checks in `docs/backlog/items/AIAD-294.md` hold.
- `grep -rn -E "only the Tech Lead merges|Tech Lead's merge is the approval|do NOT merge" CLAUDE.md .claude docs/ai-usage-policy.md` finds no current rule (the ADR history is allowed).
- The Tech Lead approves the text by merging this PR.
