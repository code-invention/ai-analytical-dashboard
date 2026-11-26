# AIAD-263: Show the approver name on the metrics screen from app.user_account

**Story:** AIAD-32 · **Requirement IDs:** REQ-020 · **Labels:** backend · **Estimate:** S · **Sprint:** 1 (Tech Lead decision "Option A", 2026-11-26)
**Risk:** risk:high — the API reads and returns a personal-data field (`app.user_account.display_name`, the name of a person) to other users of the tenant. Only the Tech Lead merges the PR (ADR-014).
**Depends on:** AIAD-142 (metric definitions and API; PR #106, merged), AIAD-143 (metrics screen; PR #108)
**Branch:** `feat/AIAD-263-metric-approver-name` off `development`
**ADRs:** ADR-014 (`project/decisions/adr-014-tech-lead-approval-on-github-free.md`), ADR-008 (synthetic data)

## Goal
The metrics screen shows the name of the approver, not the user ID. `GET /api/metrics` and `GET /api/metrics/{key}` return `approverName` next to `approvedBy`. The name comes from `app.user_account.display_name` of the same tenant. The "Approved by" field on the screen shows `approverName`.

## Context
- **Why** (Tech Lead decision "Option A", 2026-11-26, from the AIAD-143 build): REQ-020 (`docs/requirements.md`, `### REQ-020`) says: "when I open a metric, then I see its definition text, version, status (draft or approved), approver and approval date". AIAD-143 criterion 1 says "the status shows 'approved' with name and date". The AIAD-142 API returns the approver as a user ID only, so the screen shows a UUID. This task closes the "name" part of the AIAD-143 criterion.
- **Current state on `development`** (after AIAD-142, commit `1251af6`):
  - `backend/migrations/versions/0016_metric_definition.py`: `app.metric_definition` has `created_by text NOT NULL` and `approver text` (nullable). The values are the session `user_id` as text. The seed rows have `created_by = 'system-seed'` (not a UUID). RLS: Admin or Management of the tenant read.
  - `backend/migrations/versions/0002_app_tenancy.py`: `app.user_account (user_id uuid, tenant_id text, display_name text NOT NULL, ...)`, `UNIQUE (tenant_id, user_id)`. RLS policy `tenant_rw` for `aiad_app`: `tenant_id = NULLIF(current_setting('app.tenant_id', true), '')`. The API session (`TenantSession`) sets `app.tenant_id`, so the API reads only rows of its own tenant.
  - `backend/src/aiad/metrics/definitions.py`:
    - `_VERSIONS` selects `key, version, text, status, created_by, created_at, approver, approved_at` from `app.metric_definition`.
    - `_INSERT` and `_APPROVE` use `RETURNING` with the same columns.
    - `Version` (frozen dataclass, built with `Version(**row._mapping)`) and `Version.to_json()` give `approvedBy`.
    - `summarize(key, versions)` gives `approvedBy` for the version in use (also the empty case with `None`).
  - `backend/src/aiad/api/metrics.py`: `list_metrics` uses `summarize`; `get_metric` uses `summarize` plus `versions: [v.to_json()]`; the two POST endpoints return `Version.to_json()`.
  - `docs/api/openapi.yaml`, `components/schemas`: `MetricVersion` and `MetricSummary` have `approvedBy: { type: [string, "null"] }`.
  - `backend/tests/metrics/test_definitions.py`: `_app(engine, tenant, roles, user="u-1")`; approval tests use `user="u-2"` (no `app.user_account` row). `test_req020_management_approval_saves_approver_date_and_version` checks `approvedBy == "u-2"`. A pattern to insert a synthetic user: `_make_user` in `backend/tests/db/test_app_tables.py`.
  - After AIAD-143 (PR #108): `frontend/src/features/metrics/MetricsScreen.tsx` (about line 72) renders `<dd>{m.approvedBy ?? s.none}</dd>`. `frontend/src/features/metrics/api.ts` has the types `Version` and `MetricSummary`. `frontend/src/strings.ts` has `metricStrings.approver = 'Approved by'` and `none`. `frontend/src/features/metrics/metrics.test.tsx` (about line 129) expects `APPROVER_ID` on the screen.
  - `docs/architecture.md` §9 (PII inventory), row "App user: Entra object ID, name, email, roles": "Who sees it" is "Admin and Management of the tenant (audit filter)".
- **No migration.** The task adds no table, column, index, grant or policy.
- Read first: `CLAUDE.md`, `project/project.yaml`. Standards: the `engineering-standards` skill.

## Changes
### Step 1: queries (`backend/src/aiad/metrics/definitions.py`)
- `_VERSIONS`: `LEFT JOIN app.user_account u ON u.tenant_id = d.tenant_id AND u.user_id::text = d.approver` and select `u.display_name AS approver_name`. Compare as text: `approver` and `created_by` are `text`, and `'system-seed'` and test IDs are not UUIDs, so a cast to `uuid` fails.
- `_APPROVE`: wrap the `UPDATE ... RETURNING` in a CTE and join `app.user_account` the same way, so the approve response has the name.
- `_INSERT`: return `NULL::text AS approver_name` (a new draft has no approver).
- `Version`: add `approver_name: str | None`. `to_json()` adds `"approverName"`. `summarize()` adds `"approverName"` (from the version in use; `None` in the empty case).
- Keep `approvedBy` (the ID) in every response. The screen uses `createdBy` for the four-eyes check.
- Keep the `tenant_id` condition in the join, also with RLS on: the join must never match a user of another tenant.

### Step 2: decision on `createdByName`
- **Decision: do not add `createdByName`.** The screen does not show the creator; it uses `createdBy` only to hide "Approve" from the author. Return only the personal data that the screen shows (data minimisation, REQ-077 spirit). A later task can add it if a requirement asks for it.

### Step 3: OpenAPI (`docs/api/openapi.yaml`)
- Add `approverName: { type: [string, "null"], description: "display name of the approver; null for a draft or when the user account no longer exists" }` to `MetricVersion` and `MetricSummary`. Make no other change.

### Step 4: backend tests (`backend/tests/metrics/test_definitions.py`)
Tag each new or changed test with `@pytest.mark.req("REQ-020")`. Use synthetic names only (for example `Synthetic Approver`).
- Approve as a user that has an `app.user_account` row in tenant A (insert it with a synthetic UUID, entra object ID, name and email; pass the UUID as text to `_app(user=...)`). The approve response, `GET /api/metrics` and `GET /api/metrics/{key}` (summary and `versions[]`) have `approverName == "Synthetic Approver"` and `approvedBy == <uuid>`.
- An approver without a `user_account` row (the existing `"u-2"` case): `approverName` is `None`, `approvedBy` is set. Update `test_req020_management_approval_saves_approver_date_and_version` for the new key.
- Tenant scope: a `user_account` row with the same `user_id` text is impossible across tenants (`user_id` is a UUID primary key), so test that a reader of tenant B never gets a name of tenant A: approve in A, read in B, and B sees none of A's definitions or names (extend the existing cross-tenant test).
- Drafts and the seed rows (`created_by = 'system-seed'`) list with `approverName: None` and the query does not fail.
- A unit test of `summarize` and `to_json` with `approver_name`.

### Step 5: screen (`frontend/src/features/metrics/`)
- `api.ts`: add `approverName: string | null` to `Version` and `MetricSummary`.
- `MetricsScreen.tsx`, the "Approved by" `<dd>`: show `m.approverName` when it is set; when `m.approvedBy` is set and `m.approverName` is `null`, show a new string `metricStrings.unknownApprover = 'Unknown user'`; when there is no approver, show `s.none`. Never show the raw user ID.
- `metrics.test.tsx`: the mocks get `approverName: 'Synthetic Approver'`. The REQ-020 tests at about lines 116 and 125 expect the name and expect that `APPROVER_ID` is not on the screen. Add one test: `approvedBy` set and `approverName: null` shows "Unknown user".

### Step 6: PII inventory (`docs/architecture.md` §9)
- In the row "App user: Entra object ID, name, email, roles", change "Who sees it" to "Admin and Management of the tenant (audit filter; name as metric approver)". Make no other change.

## Constraints
- Respect RLS and the tenant scope: no `SET ROLE`, no owner connection, no `BYPASSRLS` path; the join condition includes `tenant_id`.
- Return the display name only. Never return or log `email`, `entra_object_id` or `roles` of another user. No name in logs or error messages.
- Synthetic data only in code, tests and fixtures (ADR-008, REQ-078).
- No migration, no new dependency, no change to grants or policies.
- One PR into `development`, Conventional Commits (`feat(metrics): ...`), under 200 changed lines. Agents never push: commit on the branch and tell the Orchestrator; the Tech Lead pushes, then the Orchestrator opens the PR. The Tech Lead merges (risk:high).

## Out of scope
- `createdByName` (see Step 2) and any creator name on the screen.
- A user directory or a user lookup endpoint.
- Other approver fields (`widget_proposal` approver, audit filters).
- Changes to `docs/backlog/items/AIAD-143.md` other than the move of the "name" criterion, which the planner already recorded.

## Done when
- [ ] Acceptance checks:
  - Given an approved metric whose approver has a user account in the tenant, when a Management or Admin user calls `GET /api/metrics` or `GET /api/metrics/{key}`, then each response has `approverName` with that display name and `approvedBy` with the user ID; the approve response has `approverName` too.
  - Given a draft, a seed row or an approver without a user account, when the API lists the metric, then `approverName` is `null` and the request succeeds.
  - Given a reader of another tenant, when the reader lists metrics, then no name of the first tenant appears.
  - Given the metrics screen and an approved metric, when the user opens it, then "Approved by" shows the name and date, never the user ID (closes the "name" part of AIAD-143 criterion 1).
  - `docs/api/openapi.yaml` has `approverName` on `MetricVersion` and `MetricSummary`; `docs/architecture.md` §9 names the metric approver use.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/metrics/test_definitions.py && cd ../frontend && npm test -- src/features/metrics`
- [ ] Tests named with the requirement IDs, coverage >= 80% on changed lines, lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the Tech Lead merges (risk:high).
- [ ] Item AIAD-263 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
