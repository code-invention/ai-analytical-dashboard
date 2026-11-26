# AIAD-139: Match people across Entra ID, MOCO and Jira by email with manual overrides

**Story:** AIAD-30 · **Requirement IDs:** REQ-018 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Personal data linking. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-132, AIAD-134, AIAD-124
**Branch:** `feat/AIAD-139-people-matching` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Goal
After each sync a worker job links `core.person_identity` records of Entra (from `app.user_account`), MOCO and Jira with the same company email (case ignored) to one `core.person`; `GET /api/admin/people/unmatched` lists people without a match; `PUT /api/admin/people/{id}/identities` sets a manual override that later syncs keep.

## Context
- Files to change or add:
  - `backend/src/aiad/model/people_matching.py`, `backend/src/aiad/admin/people.py`
  - `backend/tests/admin/test_people.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-018`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given `A.Person@x` in MOCO and `a.person@x` in Jira, when matching runs, then both link to one person (REQ-018).
- [ ] Given the Jira connector is disabled (Code Invention, Tech Lead 2026-11-26), when matching runs, then Entra and MOCO identities link and no Jira record is needed (REQ-018).
- [ ] Given a manual override, when the next sync runs, then the override stays.
- [ ] Given a person without a match, when the Admin opens the list, then the person is in "unmatched".
- [ ] Tests: Integration tests with synthetic people; names contain REQ-018. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-018")`, or `REQ-018` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_people.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-139 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
