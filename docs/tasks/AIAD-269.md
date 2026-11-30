# AIAD-269: Remove stored records of switched-off MOCO areas in the nightly reconciliation (OQ-47b)

**Story:** AIAD-264 · **Requirement IDs:** REQ-086, REQ-009, REQ-077 · **Labels:** backend · **Estimate:** S · **Sprint:** 2
**Risk:** risk:high — Deletes personal and financial data. The PR merges only after the Tech Lead approves it on the code host (on GitHub Free, ADR-014: the Tech Lead's merge is the approval).
**Depends on:** AIAD-266, AIAD-154
**Branch:** `feat/AIAD-269-purge-off-moco-areas` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`), ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Goal
When a MOCO area is off for a tenant, the nightly reconciliation removes the records of that area for that tenant from `raw`, `core` and the `curated` aggregates, and logs the counts in `app.sync_run`. Time entries keep their ID-and-name project and task rows.

## Context
- Files to change or add:
  - the reconciliation module from AIAD-154 (`backend/src/aiad/sync/`; read its PR for the exact file)
  - `backend/src/aiad/connectors/moco/areas.py` (from AIAD-266: `AREAS`, `load_areas()`)
  - `backend/tests/connectors/moco/test_purge_off_areas.py` (new)
- Area to table map (MOCO source rows only, `source = 'moco'` where the table has a source column):
  - `employments`: `core.employment_contract`
  - `clients`: `core.client`
  - `projects`: `core.budget`; `core.project` and `core.task` only where no time entry points to them, otherwise reduce the row to ID and name (`client_id`, `status`, `start_date`, `end_date` to `NULL`, `billable` to its default)
  - `invoices`: `core.invoice`
  - `planned_billing`: `core.planned_billing`
  - `cost_rates`: `core.internal_cost_rate` (rows of MOCO people)
  - all areas: `raw.record` rows with `source = 'moco'` and the area's entities
  - `curated`: rebuild the aggregates that read these tables (the AIAD-154 aggregate refresh)
- From AIAD-266: `MocoConnector.reconcile()` returns keys only for areas that are on, so AIAD-154 never treats an off area as "all deleted". This task adds the explicit purge for off areas.
- Requirement text: `docs/requirements.md` (`### REQ-086` last criterion, `### REQ-009`, `### REQ-077`). OQ-47 (b) proposed default: yes, remove the data.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Assumptions
- **OQ-47 (b):** the proposed default applies. If the Tech Lead answers "keep the data", this task is withdrawn.
- No real MOCO data of an off area exists in Dev or Staging (the MOCO key was entered after AIAD-266). The purge matters when an area is switched off after it was on.

## Constraints
- Tenant-scoped: a purge for tenant A never touches tenant B (test it).
- Delete in batches inside the reconciliation transaction pattern of AIAD-154; no record content in logs.
- Synthetic data only (ADR-008, REQ-078). One PR into `development`, Conventional Commits, under 400 changed lines.

## Out of scope
- Areas without connector code. The CLI (AIAD-267).

## Done when
- [ ] Given tenant A with stored invoices and `invoices` switched off, when the nightly reconciliation runs, then tenant A has no MOCO invoice in `raw` or `core`, and tenant B keeps its invoices (REQ-086, REQ-009).
- [ ] Given `projects` switched off and a time entry on project P, when the purge runs, then P stays with ID and name only and the time entry still maps (REQ-086).
- [ ] Given the purge, when it ends, then `app.sync_run` holds the deleted counts per entity.
- [ ] Tests: names contain REQ-086 (`@pytest.mark.req("REQ-086")`). Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/moco/test_purge_off_areas.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-269 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
