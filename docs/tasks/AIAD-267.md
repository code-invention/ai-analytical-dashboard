# AIAD-267: Add the aiad moco-areas CLI to show and set the per-tenant MOCO area config

**Story:** AIAD-264 · **Requirement IDs:** REQ-086 · **Labels:** backend · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Operator command that changes production sync config (which personal data AIAD reads), run as `aiad_owner`. The PR merges only after the Tech Lead approves it on the code host (on GitHub Free, ADR-014: the Tech Lead's merge is the approval).
**Depends on:** AIAD-266
**Branch:** `feat/AIAD-267-moco-areas-cli` off `development`
**ADRs:** ADR-004 (`project/decisions/adr-004-authentication-and-authorization.md`), ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
An operator can list the MOCO areas of a tenant with their state, and switch areas on or off, with `aiad moco-areas show <tenant>` and `aiad moco-areas set <tenant> --on <areas> --off <areas>`. The next MOCO run of that tenant uses the new state.

## Context
- Files to change or add:
  - `backend/src/aiad/cli.py` (new sub-command `moco-areas` with `show` and `set`)
  - `backend/src/aiad/connectors/moco/areas.py` (from AIAD-266: `AREAS`, `DEFAULT_ON`, `parse_areas()`; add a write helper if needed)
  - `backend/tests/connectors/moco/test_areas_cli.py` (new)
- Follow the existing operator commands in `cli.py`: `tenant-groups set` and `excluded-pages import` open an engine on `get_settings().owner_database_url()` (`aiad_owner`, BYPASSRLS), report an unknown tenant through the foreign key error, and print one result line.
- Storage: `app.connector.config` jsonb, key `areas`, row `(tenant_id, 'moco')` (migration `0008_sync_tables.py`). The row may not exist yet: insert it with `enabled` left at its default, or merge into the existing `config` with `config || jsonb_build_object('areas', ...)`, so other config keys stay.
- `show` prints every area from `AREAS` with `on` or `off`, the default applied (REQ-086 criterion 1). `set` validates the area names against `AREAS` and rejects an area that is in both `--on` and `--off`; it writes the full `areas` object, so the stored state is explicit.
- Requirement text: `docs/requirements.md` (`### REQ-086`). OQ-47 (a), decided (Tech Lead 2026-11-30): no Admin screen or API; the delivery team changes the config through a reviewed `risk:high` change after a Management decision. This CLI is that path; the runbook entry is part of AIAD-222.
- Architecture `docs/architecture.md` §3.3 roles table already lists `aiad moco-areas show` and `aiad moco-areas set` in the `aiad_owner` row, and §5.1 describes the config. Verify that the CLI matches them; do not change the architecture in this PR (tell the Orchestrator if they differ).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- No API path writes `config.areas`. The `aiad moco-areas set` CLI as `aiad_owner` is the only writer. `aiad_app` has a FOR ALL policy on `app.connector`, so the guard is in the API code (AIAD-155), not in the grants. `aiad_app` and `aiad_worker` keep their current grants.
- The command changes one tenant only; tests prove another tenant's row does not change.
- Synthetic data only in code and tests (ADR-008, REQ-078). No secret or `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines.

## Out of scope
- An Admin API or screen for the areas (AIAD-155 and AIAD-202 must not expose `config.areas`).
- Deleting records of an area that is switched off. Not planned: `set --off` stops the fetch and deletes nothing; earlier records stay (OQ-47b, decided, Tech Lead 2026-11-30).

## Done when
- [ ] Given a tenant without config, when `aiad moco-areas show <tenant>` runs, then it lists all nine areas, with users, absences and time entries `on` and the others `off` (REQ-086).
- [ ] Given `aiad moco-areas set code-invention --on projects`, when `load_areas()` runs for `code-invention`, then `projects` is on, and the config of `ew-tec` does not change (REQ-086).
- [ ] Given an unknown area or an unknown tenant, when `set` runs, then it exits 1 with a message and writes nothing.
- [ ] Tests: names contain REQ-086 (`@pytest.mark.req("REQ-086")`). Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/moco/test_areas_cli.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-267 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
