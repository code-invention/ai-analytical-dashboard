# AIAD-280: Freshness: pick the last finished run, test real run sequences, 60-minute edge and role gate

**Story:** AIAD-25 · **Requirement IDs:** REQ-013, REQ-075 · **Labels:** backend · **Estimate:** S · **Sprint:** 2
**Risk:** risk:low — Read-only query fix and tests. No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-156 (merged in PR #137)
**Branch:** `fix/AIAD-280-freshness-last-finished-run` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Why
PR #137 (AIAD-156) merged while the latest review from the Claude GitHub App was REQUEST_CHANGES (2026-12-01 13:20). Commit 6e6cd36 fixed only the e2e test. The should-fix findings are now in `development`. This task fixes them.

## Goal
`GET /api/freshness` reports the status of the most recently *finished* run per source, and a Postgres integration test proves the status for real run sequences.

## Context
- Files to change:
  - `backend/src/aiad/api/freshness.py`: the query that sets `last_status` orders by `r.started_at DESC`. `app.sync_run` mixes `backfill`, `incremental` and `reconcile` runs, and they can overlap, so the query can hide the latest failure. Example: a reconcile starts 02:00 and fails 02:30; an incremental starts 02:05 and succeeds 02:06. Today the endpoint says `ok`.
  - `backend/tests/api/test_freshness.py`: the only Postgres test seeds one successful run per tenant. The unit tests stub `session.execute`.
  - `frontend/src/routes/__root.tsx` (role gate for the indicator) and a shell test next to the existing route tests.
- Review text: the `## Code review` comment by `claude` on PR #137.
- Requirement text: `docs/requirements.md` (`### REQ-013`, `### REQ-075`). REQ-075: fresh means "less than 60 minutes old".
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Changes
1. Query: per enabled connector of the active tenant, take the last finished run with a `LATERAL` subquery: `WHERE ended_at IS NOT NULL ORDER BY ended_at DESC, started_at DESC LIMIT 1`. Take the last success the same way (`status = 'success'`). Keep the tenant filter, RLS and bound parameters. Do not select `sync_run.error`.
2. Postgres integration test that seeds these sequences, one source each, and asserts the status of each source:
   - the last finished run failed → `failed`;
   - a success, then a failure → `failed`;
   - overlapping runs (a run that started earlier but finished later and failed, and a later-started run that finished earlier with success) → `failed`;
   - a `running` row after a success → ignored (`ok`);
   - a disabled connector → not returned;
   - a connector with no runs → `not_connected`.
   Scope the cleanup to the seeded (tenant, source) pairs, in `try/finally` or a fixture.
3. The 60-minute edge: a success exactly 60 minutes old is `stale` (`>=`). Update the unit test at the edge.
4. Frontend: a shell test with `roles: ['employee']` that asserts no request to `/api/freshness` and no "Data freshness" region.

## Constraints
- No migration, no new dependency, no API shape change (OpenAPI unchanged).
- Synthetic data only.

## Out of scope
- REQ-036 (freshness on AI answers), the indicator design, and the e2e test.

## Done when
- [ ] The overlapping-run test fails on the old query and passes on the new one.
- [ ] All six sequences are asserted against Postgres.
- [ ] 60 minutes exactly is `stale`.
- [ ] The role gate test passes.
- [ ] Lint and tests pass; coverage of changed lines ≥ 80%.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/api/test_freshness.py && cd ../frontend && npm test -- --coverage.enabled=false`
