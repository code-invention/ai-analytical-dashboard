# AIAD-511: Specification: Asana as a data source and sign-in connections (requirements, ADR-009 amendment, design, tasks)

**Story:** AIAD-363 · **Requirement IDs:** REQ-096, REQ-097, REQ-098, REQ-099, REQ-100 · **Labels:** docs · **Estimate:** M
**Risk:** risk:high — Decision path: an ADR amendment for OAuth tokens and new requirements. The Tech Lead merges this PR in person (Tech Lead merge path `project/decisions/`). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `docs/AIAD-511-asana-oauth-specification` off `development` · **Approx. changed lines:** 2900 (documents only; the Tech Lead decides on the size with the merge)
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
The requirements, the decision record, the design and the tasks for Asana as a data source and for the sign-in connection of every source exist, so that the build can start after the Tech Lead merges this PR.

## Context
- Source: the design document `docs/superpowers/specs/2026-12-17-asana-and-oauth-connections-design.md`, package 0 of its section 9. The Tech Lead asked for the plan on 2026-12-16 and 2026-12-17 and said "start implementing the attached plan" on 2026-12-17 (main session, no orchestrator).
- The decisions D1 to D6 of the design document follow its recommendations (OQ-58). The priority "Should" of REQ-097 to REQ-100 is proposed (OQ-59).
- The estimate rule splits each package of size L. So the 12 packages of the design document become 22 items: AIAD-491 to AIAD-510, and the widened follow-ups AIAD-468 and AIAD-469. `docs/plan.md` has the order.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-096`, `### REQ-097`, `### REQ-098`, `### REQ-099`, `### REQ-100`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
- Design: `docs/architecture.md` §5.3 (Asana source) and §5.4 (sign-in connections); ADR-009 Amendment 2026-12-17. The ADR wins over this brief where they differ. Research and provider facts: `docs/superpowers/specs/2026-12-17-asana-and-oauth-connections-design.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Write in ASD-STE100: short sentences, active voice, simple present tense, one idea in a sentence, the same word for the same thing.
- Synthetic examples only (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret.
- One PR into `development`, Conventional Commits. Do not change a Tech Lead merge path, apart from the files that the Goal names; the Tech Lead merges a PR that changes one.

## Out of scope
- Code.
- `docs/prd.md`: the Tech Lead owns it and adds the dated note (REQ-098 header).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] `docs/requirements.md` has REQ-098, REQ-099 and REQ-100, REQ-097 without its deferral, and the change notes on REQ-088, REQ-089, REQ-091, REQ-095 and REQ-096.
- [ ] `project/decisions/adr-009-app-secrets-on-the-vm.md` has the Amendment 2026-12-17, status accepted, with the same wording as the Amendment 2026-12-07. The Tech Lead's merge records the decision.
- [ ] `docs/architecture.md` has §5.3 and §5.4, the API rows, the config keys, the PII rows, the setting names, the mapping rows and the endpoint rows.
- [ ] Each build task has an item and a brief with acceptance checks, dependencies, requirement IDs and a risk label.
- [ ] `node scripts/trace.mjs --phase 3` shows no gap, and `node scripts/backlog.mjs check` passes.
- [ ] End-to-end check: `node scripts/trace.mjs --phase 3 && node scripts/backlog.mjs check`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-511 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
