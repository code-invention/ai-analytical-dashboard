# AIAD-307: Make scripts/ a Tech Lead merge path

Risk: high (the text changes the Tech Lead merge paths of ADR-014; it changes Tech Lead merge paths, so the Tech Lead merges it in person). Sprint 2. Parent AIAD-96. Depends on AIAD-306.

## Goal
Apply option (a) of finding 1 of the last PR #199 review (Tech Lead decision, 2026-12-03). The hooks, the dev container, the pre-allowed permissions and the CI checks run the files in `scripts/`. So `scripts/` (the whole folder) becomes a Tech Lead merge path, and no agent merges a change to it.

## Scope
- `.claude/skills/code-host/SKILL.md`: add `scripts/` to the Tech Lead merge paths, and remove it from the always-check list.
- `CLAUDE.md` (Risk), `docs/ai-usage-policy.md`, `.claude/agents/orchestrator.md`: the same rule in short.
- `project/decisions/adr-014-tech-lead-approval-on-github-free.md`: a dated amendment line for AIAD-307. Do not rewrite the AIAD-306 text.
- Tracker: a log line on AIAD-304 (finding 2: its `Tech Lead: approve` done-when clause no longer applies after AIAD-306). AIAD-296: record the Tech Lead's confirmation of the `docs/prd.md` wording and move it to `done`. AIAD-306: move it to `done`.

## Out of scope
- The files in `scripts/` themselves.
- `docs/prd.md` (the Tech Lead confirmed its wording).

## Done when
- The acceptance checks in `docs/backlog/items/AIAD-307.md` hold.
- `node scripts/validate-project.mjs` and `node scripts/backlog.mjs check` pass.
- The Tech Lead merges the PR in person (Tech Lead merge paths).
