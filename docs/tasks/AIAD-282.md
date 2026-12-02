# AIAD-282: Register the HubSpot connector in the sync worker factories

**Story:** AIAD-18 · **Requirement IDs:** REQ-006, REQ-007, REQ-070 · **Labels:** backend · **Estimate:** S · **Sprint:** 2
**Risk:** risk:high — The worker opens a stored credential and syncs HubSpot owners (names, e-mails) into `raw` (personal data). The PR merges only after the Tech Lead approves it on the code host (on GitHub Free, ADR-014: the Tech Lead's merge is the approval).
**Depends on:** AIAD-153 (HubSpot connector, PR #136), AIAD-270 (`FACTORIES` and `make_open_connector`, PR #129)
**Branch:** `feat/AIAD-282-hubspot-factory` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)
**Migration:** no · **Workflows (`.github/workflows/`):** no

## Why
AIAD-153 added `HubSpotConnector`, but nothing registers it in the worker. `FACTORIES` in `backend/src/aiad/sync/factories.py` has only `moco`, `jira` and `notion`. So `open_connector(tenant_id, "hubspot")` raises `UnknownSourceError`, every HubSpot `sync.backfill` and `sync.incremental` job fails, and REQ-006 is not met end to end. The Admin "test connection" endpoint (`POST /api/admin/connectors/hubspot/test`) also returns 501, because `main.py` passes the same `FACTORIES` to the API. Found in the PR #136 review.

## Goal
The worker and the Admin test-connection endpoint open the HubSpot connector with the stored private app token. A HubSpot backfill and incremental run through the worker succeed and write `raw.record`.

## Context
- Files to change:
  - `backend/src/aiad/sync/factories.py`: add `hubspot_factory` and the `"hubspot"` entry in `FACTORIES`.
  - `backend/tests/sync/test_factories.py`: add HubSpot to the tests (see "Done when").
- Pattern to follow: `notion_factory` in the same file (Bearer token, `post_allowlist`, fixed host). Shape:
  ```python
  @asynccontextmanager
  async def hubspot_factory(setup: ConnectorSetup) -> AsyncIterator[Connector]:
      headers = {"Authorization": f"Bearer {_secret(setup)}"}
      async with SourceClient(
          "hubspot", setup.base_url, setup.budget, post_allowlist=POST_ALLOWLIST, headers=headers
      ) as client:
          yield HubSpotConnector(client)
  ```
  Import `HubSpotConnector` and `POST_ALLOWLIST` from `aiad.connectors.hubspot.connector`. The name `POST_ALLOWLIST` is already imported from the TeamOS connector, so import with an alias (for example `POST_ALLOWLIST as HUBSPOT_POSTS`).
- Connector facts (`backend/src/aiad/connectors/hubspot/connector.py`): `SOURCE = "hubspot"`; `HubSpotConnector(client, *, clock=...)`; `POST_ALLOWLIST = {"/crm/v3/objects/companies/search", "/crm/v3/objects/deals/search"}` (read-only CRM search). Paths read: `/crm/v3/owners`, `/crm/v3/objects/companies`, `/crm/v3/objects/deals`, plus the v4 association reads that `test_hubspot.py` covers.
- Base URL: `fixed_base_url("hubspot")` returns `https://api.hubapi.com` (`SOURCE_HOSTS` in `backend/src/aiad/sync/http.py`). `make_open_connector` and the Admin API already use it; the Admin stores no base URL for HubSpot.
- Credentials: the Admin saves `{"secret": <private app token>}` (`PUT /api/admin/connectors/hubspot/credentials`). No `account` field. `_secret(setup)` raises `CredentialError` when the secret is missing.
- Config: HubSpot has no connector config. `parse_config("hubspot", ...)` raises `ValueError` ("no connector config for this source"), so the factory must not call it. Ignore `setup.config`.
- Hooks: HubSpot has no `HOOKS` entry in `backend/src/aiad/sync/hooks.py`, so a run writes `raw` only and `finish_run` queues no follow-up job. That is correct for this task.
- Test helpers in `backend/tests/sync/test_factories.py`: `seed(owner, source, config)`, `run(engine, kind, source)`, `rows(...)`, the `recorder` fixture (`CallRecorder(respond, allowed_posts=...)`), `respond()` (the fake source), `_setup(source, config, credentials)`. `_setup()` builds the base URL from a dict that has only `moco`, `jira` and `notion`: add `"hubspot": "api.hubapi.com"`, or a `hubspot` case raises `KeyError` instead of `CredentialError`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill. Requirement text: `docs/requirements.md` (`### REQ-006`, `### REQ-007`, `### REQ-070`).

## Constraints
- No new connector logic: the connector, mapping and allowlists of AIAD-153 stay as they are.
- Fail closed (REQ-070): no secret, an unreadable credential or no credential raises before a request leaves the process. Log only the exception class, never the token.
- Read-only (REQ-006): only GET and the two allow-listed search POSTs reach HubSpot. `SourceClient` enforces this through `post_allowlist`; do not widen it.
- Synthetic data only in code, tests and fixtures (ADR-008, REQ-078). The test token is a fixed fake string.
- One PR into `development`, Conventional Commits, under 400 changed lines. No new dependency. No migration.

## Out of scope
- Mapping HubSpot records from `raw` into `core` (`core.client`, `core.deal` and so on) and a `"hubspot"` entry in `HOOKS`. No backlog item covers it yet; note it as a comment on AIAD-282 and tell the Orchestrator.
- HubSpot owners in `people.match` (`MATCH_SOURCES`), a HubSpot request budget other than the default, webhooks (AIAD-200), live lookup (AIAD-167), reconcile wiring (AIAD-154).
- Frontend changes.

## Done when
- [ ] Given a stored HubSpot token, when the worker runs `sync.backfill` and then `sync.incremental` for `hubspot`, then both `app.sync_run` rows have status `success` and `raw.record` has HubSpot rows (REQ-006, REQ-007). Add `("hubspot", {})` to `test_req007_req008_backfill_then_incremental_succeed_for_each_source`, and extend `respond()` and the recorder's `allowed_posts` with the HubSpot paths.
- [ ] Given the factory, when it opens the connector, then every request carries `Authorization: Bearer <token>`, and a POST to a path outside `POST_ALLOWLIST` is refused (REQ-006). One factory test asserts both on the recorded calls.
- [ ] Given no secret in the stored credentials, when the factory opens, then it raises `CredentialError` and sends no request (REQ-070). Add a `hubspot` case to `test_req070_a_factory_rejects_a_bad_setup_before_any_client_exists`.
- [ ] Given a HubSpot run, when it ends, then no `aggregate.refresh` and no `people.match` job is queued. Add `("hubspot", {}, 0)` to the parametrization of `test_req007_only_a_moco_run_queues_one_aggregate_refresh_without_duplicates`, and parametrize `test_req007_teamos_run_queues_no_people_match` over `notion` and `hubspot` (rename it, for example `test_req007_teamos_and_hubspot_runs_queue_no_people_match`).
- [ ] Tests: integration tests with the recorder; names or marks carry REQ-006 (`@pytest.mark.req("REQ-006")`), so `node scripts/trace.mjs` links them. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_factories.py tests/connectors/hubspot`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead merge (risk:high).
- [ ] Item AIAD-282 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
