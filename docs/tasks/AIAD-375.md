# AIAD-375: Add the Review clients API: look-alike groups and create clients from a source

**Story:** AIAD-358 · **Requirement IDs:** REQ-093, REQ-017, REQ-053 · **Labels:** backend · **Estimate:** M · **Sprint:** 2 (rank 325)
**Risk:** risk:high — It creates AIAD registry records and links in bulk through the AIAD-291 database functions (row-level security and personal data rules of the registry). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `feat/AIAD-375-review-clients-api` off `development` · **Approx. changed lines:** 350
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
An Admin sees the unlinked client records of a source with look-alike hints and creates one AIAD client per selected record in one action.

## Context
- Registry API and DB functions: `backend/src/aiad/admin/registry.py` (AIAD-291): `core.admin_list_registry`, `core.admin_list_unlinked_records`, `core.admin_create_registry_record` (from a source record, one transaction, a new client starts a link suggestion run). `aiad_app` has no grant on the core tables (migration 0030); use the functions only.
- Add `GET /api/admin/registry/clients/review?source=<teamos|hubspot>` (422 for other sources: MOCO delivers no client records while MOCO clients are deferred, REQ-003; Jira has none) → `{records: [{sourceId, name, group, selected, hint}]}`; `hint` is `{kind: "lookalike", ...}` or `{kind: "existing_client", clientName}`.
- Add `backend/src/aiad/admin/lookalike.py` (OQ-54 a): `normalise(name)` = case fold, remove whitespace and punctuation, then remove one trailing legal-form ending from a fixed list (at least GmbH, mbH, AG, KG, SE, UG, OHG, e.K., Ltd, Inc, LLC, "& Co.", "& Co. KG", "GmbH & Co. KG"). Records with equal normalised names form a group: the first record (by name, then source ID) is `selected`, the others are not and get the look-alike hint. A record whose normalised name equals an existing AIAD client gets the `existing_client` hint and is not selected.
- Add `POST /api/admin/registry/clients/from-source` `{source, sourceIds: [...]}` (1 to 500) → `{created, unchanged}`. One transaction per record through `core.admin_create_registry_record`. A record that another Admin linked in the meantime, or a name that exists already, counts as `unchanged` and does not stop the others.
- Acceptance example (anonymised from the AIAD-327 case on Dev, 2026-12-07): two TeamOS client records "Example Client GmbH" and "Example-Client GmbH" form one group; only the first is selected; "Create clients from TeamOS" creates one client; the second stays unlinked and the link suggestions (REQ-017) offer it.
- Update `docs/api/openapi.yaml`. Design: docs/architecture.md §5.2 "Data sources page" ("Review clients").
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-093`, `### REQ-017`, `### REQ-053`, and the section "Data sources page" before `### REQ-087`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- The response holds names and source IDs of client records only (REQ-053, REQ-087).
- Synthetic names only in tests.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- Projects (they stay on the mapping screen, REQ-017).
- A similarity measure beyond OQ-54 a.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given "Example Client GmbH" and "Example-Client GmbH", then the review returns one group with only the first selected (REQ-093).
- [ ] Given "Example Client AG" and an existing AIAD client "example client", then the record has the `existing_client` hint and is not selected (REQ-093).
- [ ] Given 11 selected records, one of which another Admin linked before the call, then the result is `{created: 10, unchanged: 1}` (REQ-093).
- [ ] Unit tests for `normalise` cover case, spaces, punctuation and each legal-form ending (REQ-093).
- [ ] Given a non-Admin, then 403; given tenant B, then no record of tenant A shows (REQ-053).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-093")`, or `REQ-093` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_review_clients.py tests/admin/test_lookalike.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-375 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
