# AIAD-510: Documents for Asana and the sign-in connections: connectors page, user guide, runbook and traceability

**Story:** AIAD-488 · **Requirement IDs:** REQ-065, REQ-097, REQ-098, REQ-099, REQ-100 · **Labels:** docs · **Estimate:** S
**Risk:** risk:low — Documents only. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-469, AIAD-498, AIAD-500, AIAD-503, AIAD-505, AIAD-507, AIAD-508, AIAD-509
**Branch:** `docs/AIAD-510-asana-and-sign-in-documents` off `development` · **Approx. changed lines:** 300
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
The technical documents, the user guide and the runbook describe Asana and the sign-in connections as built. Each build task updates its own part; this task closes the rest.

## Context
- `docs/technical/connectors.md`: Asana in the lists of built connectors, the stored configuration, the access test, the schedules and limits, and the environment variables; the shared OAuth module.
- `docs/technical/data-model.md`: Asana projects in `core.project`, Asana tasks in `raw.record` only.
- `docs/user-guide.md`: connect a source with a sign-in, the MOCO steps, the Asana card and the project choice, and what to do when an access ended.
- `docs/runbook.md` and `docs/runbook/`: the app registration at each provider, the nine settings, an ended access, the 90 days of a Jira access, and the HubSpot allow-list at onboarding.
- `docs/architecture.md` §5.3 and §5.4 and the rows marked "planned": change them to the state as built.
- `docs/traceability.md`: `node scripts/trace.mjs --phase 4 --out docs/traceability.md`.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-065`, `### REQ-097`, `### REQ-098`, `### REQ-099`, `### REQ-100`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
- Design: `docs/architecture.md` §5.3 (Asana source) and §5.4 (sign-in connections); ADR-009 Amendment 2026-12-17. The ADR wins over this brief where they differ. Research and provider facts: `docs/superpowers/specs/2026-12-17-asana-and-oauth-connections-design.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Write in ASD-STE100: short sentences, active voice, simple present tense, one idea in a sentence, the same word for the same thing.
- Synthetic examples only (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret.
- One PR into `development`, Conventional Commits. Do not change a Tech Lead merge path, apart from the files that the Goal names; the Tech Lead merges a PR that changes one.

## Out of scope
- `docs/prd.md` (the Tech Lead).
- ADR-009: the Tech Lead adds the confirmed (C) values from the PRs of AIAD-503, AIAD-505, AIAD-507 and AIAD-469.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Each document above describes Asana and the sign-in connections as built, with synthetic examples only (REQ-065).
- [ ] No document says "planned" or "not built" for a part that is on `development`.
- [ ] `node scripts/trace.mjs --phase 4` shows no gap for REQ-097 to REQ-100.
- [ ] End-to-end check: `node scripts/trace.mjs --phase 4`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-510 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
