# AIAD-235: Stop committing the generated board; show it in the CI job summary; bookkeeping after PRs #16 to #18

**Story:** AIAD-76 · **Requirement IDs:** REQ-079 (traceability fix only) · **Labels:** devops · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Changes `scripts/` and `.github/workflows/` (ADR-010 hand review; ADR-014).
**Depends on:** AIAD-106
**Branch:** `chore/AIAD-235-board-not-committed` off `development`
**ADRs:** ADR-008, ADR-014, ADR-015

## Goal
1. The generated board `docs/backlog.md` conflicted on every PR (PRs #13 to #18), because each PR re-rendered it. Stop committing it. The item files in `docs/backlog/items/` stay the source of truth. Anyone renders the board locally with `node scripts/backlog.mjs render`, and CI writes it to the job summary.
2. Bookkeeping after PRs #16 to #18 (Tech Lead, 2026-11-12):
   - AIAD-106 and AIAD-108 to `done`.
   - PR #17 review: notes on AIAD-128 (the `worker` command in `deploy/compose.yaml`) and AIAD-114 (`alembic.ini` and `migrations/` in the backend image).
   - PR #18 review leftovers: the Claude Team plan as AIAD-234 decision 5 and in policy §1; REQ-079 linked to ADR-008; AIAD-220 names the ADR-015 exception in the Gate 4 pack; one consent wording ("no written client consent"); `decided_by` on ADR-015; ADR-015 on the AIAD-234 brief.

## Constraints
- No change to `.claude/settings.json`, hooks or the sandbox.
- One PR into `development`, Conventional Commits.

## Done when
- [ ] `docs/backlog.md` is not tracked and is in `.gitignore`; `node scripts/backlog.mjs check` passes without it.
- [ ] The `validate-project` CI job renders the board into `$GITHUB_STEP_SUMMARY`.
- [ ] `npm test --prefix scripts`, `trace.mjs --phase 3` and `validate-project.mjs` pass.
