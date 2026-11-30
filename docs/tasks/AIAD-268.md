# AIAD-268: Keep the MOCO user role on the person (OQ-45)

**Story:** AIAD-15 · **Requirement IDs:** REQ-003, REQ-077 · **Labels:** backend · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Adds a personal data field and a data migration (`core.person.role`). The PR merges only after the Tech Lead approves it on the code host (on GitHub Free, ADR-014: the Tech Lead's merge is the approval).
**Depends on:** AIAD-266
**Branch:** `feat/AIAD-268-moco-user-role` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`), ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
The MOCO user sync keeps the user's role name, next to the name and team that AIAD keeps today (REQ-003: "users (names, teams, roles)"). The role is stored on `core.person` and shows in no widget yet.

## Context
- Files to change or add:
  - `backend/migrations/versions/<next>_person_role.py` (new; take the next free number after the head on `development`; add a nullable `role text` column to `core.person`; no RLS change, the table policy covers it)
  - `backend/src/aiad/model/core.py` (`Person.role`)
  - `backend/src/aiad/connectors/moco/connector.py` (add `role.name` to the `user` allowlist in `DESCRIPTION`)
  - `backend/src/aiad/connectors/moco/mapping.py` (`_upsert_user`: write `role`)
  - `backend/tests/connectors/moco/fixtures/users.json` (synthetic `role` objects), `backend/tests/connectors/moco/test_people_time.py`
  - `docs/architecture.md` §9 PII inventory: verify that the MOCO user row lists the role (it already does: "MOCO user (name, team, role; ...)"); do not change the architecture in this PR (tell the Orchestrator if it differs)
- Today the `user` allowlist is `id, firstname, lastname, email, active, unit.id, unit.name`; `_upsert_user()` writes `name`, `email`, `active` to `core.person` and the unit as the team.
- The MOCO user API returns the role as an object with `id` and `name`. If the API payload has no role object, `role` stays `NULL`; do not guess it from another field. Check the field name against the MOCO API documentation (https://hundertzehn.github.io/mocoapp-api-docs/sections/users.html) and say in the PR what you found.
- Requirement text: `docs/requirements.md` (`### REQ-003`, `### REQ-077`). OQ-45 in `docs/open-questions.md` (decided, Tech Lead 2026-11-30).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Decisions
- **OQ-45, decided (Tech Lead 2026-11-30):** "role" is the role field of the MOCO user API (the proposed default is confirmed).
- Person matching (AIAD-139) uses the email only; the role does not change the match.

## Constraints
- Only the role name; no role ID, no permission detail, no other new user field.
- The migration is additive and reversible (`downgrade` drops the column).
- Synthetic data only (ADR-008, REQ-078). One PR into `development`, Conventional Commits, under 400 changed lines.

## Out of scope
- Showing the role in a widget or the people mapping screen.
- Role-based access in AIAD (the MOCO role is business data, not an AIAD role).

## Done when
- [ ] Given a synthetic MOCO user with a role, when the sync runs, then `core.person.role` holds the role name and `raw.record` holds only `role.name` from the role object (REQ-003, REQ-077).
- [ ] Given a user without a role, when the sync runs, then `role` is `NULL` and the sync does not fail.
- [ ] Given `alembic downgrade -1` and `upgrade head`, when run on a test database, then both pass.
- [ ] Tests: names contain REQ-003 (`@pytest.mark.req("REQ-003")`). Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/moco/test_people_time.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-268 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
