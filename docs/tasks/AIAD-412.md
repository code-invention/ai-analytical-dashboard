# AIAD-412: Close the test and contract gaps of the connect API: 501 and 503 paths, both 422 shapes and the audit action of two first connects

**Story:** AIAD-366 · **Requirement IDs:** REQ-089, REQ-090, REQ-070, REQ-002 · **Labels:** backend · **Estimate:** M · **Sprint:** not planned (rank 2910)
**Risk:** risk:high — It changes the credential write transaction (ADR-009). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-411 (same files)
**Branch:** `fix/AIAD-412-connect-api-gaps` off `development` · **Approx. changed lines:** 220 (tests included) · **Tokens:** ≈1.3M
**Planned:** 2026-12-08 (planner), from the PR #286 reviews (AIAD-370, heads b64dfc0, 8186e38 and ca37b6b). None of the findings blocked the merge.

## Goal
`POST /api/admin/connectors/{source}/connect` has a test for each reachable branch and failure path. Its OpenAPI 422 describes every body that it returns. Two first connects of one source at the same time write one `connector.access_saved` row and one `connector.access_replaced` row.

## Context
All code is in `backend/src/aiad/admin/connectors.py` (`connect_connector`, about lines 316-372), all tests in `backend/tests/admin/test_connector_connect.py`.

1. **501 and 503 path (about line 329).** `_connector_setup` (about line 176) returns a problem response when the encryption key is missing (503, about line 191) or no factory exists for the source (501, about line 194). No connect test covers it. Add one test for each. Assert that no credential, connector or audit row is written.
2. **Unreachable guard (about lines 333-336).** `key = _key(state.settings)` and `if key is None: return problem(503, ...)` can never run, because `_connector_setup` already answered 503. Remove the branch without a change in behaviour: for example, read the key before `_connector_setup`, or let `_connector_setup` give the key back.
3. **Both 422 shapes (`docs/api/openapi.yaml`, connect request schema and 422, about lines 925-950).** The form check answers `application/json` `{title, status, errors: [{field, message}]}`. A body that fails the Pydantic model (an unknown property, `extra="forbid"`; a value over `max_length`; a value that is not a string, for example `"secret": null`) gets the global `RequestValidationError` answer from `problem_details_handler` (`application/problem+json`, `errors: [{loc, msg, type}]`). Document both: the form error under `application/json`, and `#/components/schemas/Problem` under `application/problem+json`. Add `additionalProperties: false` and the limits `maxLength` 2048 (`baseUrl`), 4096 (`secret`) and 256 (`account`) to the request schema. Planner decision: document; do not map. The UI (AIAD-373) sets `maxlength` on its inputs, so a user does not meet the second shape.
4. **Audit action of two first connects (about lines 337-372).** `had_access` comes from a plain `SELECT`. Only the connector row is locked, and for TeamOS and HubSpot (fixed host) on a first connect that row does not exist. Two connects at the same time can then both write `connector.access_saved`. No access is lost: each write follows its own passed test. Fix it with one of these, and say which in the PR body:
   - let the credential upsert tell whether it inserted (`RETURNING (xmax = 0)`; `save_credentials` in `backend/src/aiad/sync/credentials.py` returns a `bool`), and choose the audit action from that; or
   - take a transaction-level advisory lock on (tenant, source) at the start of the write transaction.
   Test: two connects of TeamOS at the same time (`asyncio.gather` on two clients) give one `access_saved` and one `access_replaced` row.
5. **"Old access stays and works" (test at about line 72).** The test checks only that the stored secret is unchanged. After the failed connect, call `POST /api/admin/connectors/moco/test` and assert that it passes with the old secret (`synthetic-old`). Make the failing call with a different `baseUrl` on a row with `paused: true`, and assert that the config is unchanged.
6. **REQ-070 on the failure path (test at about lines 171-176).** The test checks the pass and the 422 form error. Add a failed access test (200 `{ok:false}`) with a factory that raises `RuntimeError(<the secret>)`. Assert that the secret is in neither the response, the captured logs nor the audit rows.

- Test helpers: `_Factory`, `_stored`, `_app` and `_client` in `backend/tests/admin/test_credentials.py`.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill; ADR-009 (`project/decisions/adr-009-app-secrets-on-the-vm.md`). Requirement text: `docs/requirements.md`, `### REQ-089`, `### REQ-090`, `### REQ-070`, `### REQ-002`.

## Constraints
- No change of the answers for a valid request: status codes, bodies and audit actions stay as today, except the corrected action in item 4.
- The secret never goes to a log, a response or an audit row (REQ-070). Synthetic hosts and secrets only.
- No new dependency, no migration. One PR into `development`, Conventional Commits, under 400 changed lines. Do not change a Tech Lead merge path.

## Out of scope
- Trimming the secret: AIAD-411.
- Mapping the default 422 to `{field, message}`.
- The deprecated `PUT /credentials`.

## Done when
- [ ] Given no factory for the source, then connect answers 501; given no encryption key, then connect answers 503; in both cases no credential, connector or audit row is written (REQ-089).
- [ ] The unreachable `key is None` branch is gone, and the 503 answer for a missing key stays.
- [ ] Given two connects of TeamOS at the same time on a tenant without access, then both pass and the audit has one `connector.access_saved` and one `connector.access_replaced` row (REQ-089).
- [ ] Given a failed connect with a different `baseUrl` on a paused MOCO row, then the config (with `paused: true`) is unchanged, and `POST /moco/test` passes with the old secret (REQ-089).
- [ ] Given a factory that raises `RuntimeError(<secret>)`, then the secret is in no response, log line or audit row (REQ-070).
- [ ] `docs/api/openapi.yaml`: the connect 422 has both media types and schemas; the request schema has `additionalProperties: false` and the three `maxLength` values.
- [ ] Tests carry their requirement ID; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_connector_connect.py tests/admin/test_credentials.py tests/auth/test_csrf.py`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-412 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
