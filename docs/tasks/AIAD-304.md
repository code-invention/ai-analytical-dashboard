# AIAD-304: Release one source credential to the agent and wire the live lookups

**Story:** AIAD-47 · **Requirement IDs:** REQ-039, REQ-040, REQ-070 · **Labels:** backend · **Estimate:** M (about 300 changed lines: about 110 of code, about 190 of tests) · **Sprint:** 2
**Risk:** risk:high — The task adds a data migration with a SECURITY DEFINER function that releases one source credential to the API process, and the live lookups send source data to the model provider. The PR merges only after the merge checklist in the `code-host` skill is all green (ADR-014). Write a `Tech Lead check:` line for the credential path in the PR body (see "PR body").
**Depends on:** AIAD-301 (the agent builder in `agent/compose.py` and its marker line `# AIAD-304: live lookups`). Only the wiring step needs AIAD-301; see "Merge order".
**Blocks:** none. AIAD-172 (PR #194) does not need the live lookups, but its migration number follows this task (see "Merge order").
**Branch:** `feat/AIAD-301-agent-source-credential` off `development` (PR #198). The branch was started under the AIAD-301 key before the split; keep this branch name (Tech Lead 2026-12-03). Use `AIAD-304` in the commit messages and the PR title.
**ADRs:** ADR-003 (RLS and roles), ADR-006 (agent framework), ADR-014 (merge rules)
**Requested by:** Tech Lead, 2026-12-03. **Split:** Tech Lead decision, 2026-12-03: the credential and live-lookup part of AIAD-301 is its own task, AIAD-304.

## Goal
Management chat turns can call the live-lookup tools (`live_lookup_jira`, `live_lookup_teamos`, `live_lookup_moco`, `live_lookup_hubspot`). The API reads only the one source credential that a turn needs, through a narrow SECURITY DEFINER function, without the worker database password.

## Problem today (verified on `origin/development`, 2026-12-03)
- No code calls `build_live_lookup_tools` (AIAD-166) or `build_moco_hubspot_tools` (AIAD-167, merged in PR #193). The PR #193 review marks REQ-039 AC1 as unmet because of this.
- `app.connector_credential` allows SELECT for `aiad_app` only with the Admin role, and for `aiad_worker` (migration 0011). A Management chat user is not Admin, so the API cannot open a connector for a chat turn.

## Context
- Files to add: `backend/migrations/versions/0033_agent_credential_function.py`; `backend/tests/db/test_agent_credential.py`; `backend/tests/api/test_chat_live_lookup.py`.
- Files to change: `backend/src/aiad/sync/factories.py` (only to share the connector build step with `make_agent_open_connector`); `backend/src/aiad/agent/compose.py` (live-lookup wiring at the AIAD-301 marker, and the new `open_connector` keyword); `backend/src/aiad/agent/tools/live_lookup.py` only if the small source adapter fits there better than in `compose.py`; `backend/tests/api/test_chat_wiring.py` (the tool-set test of AIAD-301 now lists eight tools). Do not change `deploy/`.
- Interfaces to use (exist on `development`, except the AIAD-301 builder):
  - `build_live_lookup_tools(jira, teamos)` (`live_lookup_jira`, `live_lookup_teamos`) and `build_moco_hubspot_tools(moco, hubspot)` (`live_lookup_moco`, `live_lookup_hubspot`) from `aiad.agent.tools.live_lookup`. Both take `LiveSource` objects (`async def live_lookup(kind, ref) -> Mapping[str, Any]`). The `_lookup` handler there turns any exception into "The source is not available."
  - `make_open_connector` in `aiad.sync.factories` (the worker path; keep it unchanged).
  - `unseal(key, tenant_id, source, blob)` from `aiad.sync.credentials` (the AAD binds the blob to tenant and source).
  - `tenant_session(engine, context)` from `aiad.tenancy.context`: it sets `app.tenant_id` and `app.roles` from the server-side session.
  - AIAD-301 builder: `build_turn_factory(settings, engine, *, cap_guard, provider=None) -> TurnFactory | None` in `aiad.agent.compose`. This task adds the keyword `open_connector: OpenConnector | None = None` (test seam).
- Requirement text: `docs/requirements.md` (`### REQ-039`, `### REQ-040`, `### REQ-070`).
- Design: `docs/architecture.md` §6 (agent tools), ADR-003 (roles `aiad_owner`, `aiad_app`, `aiad_worker`).
- Read first: `CLAUDE.md`, `project/project.yaml`, `docs/tasks/AIAD-301.md`; standards: the `engineering-standards` skill.

## Design
### Credential function (migration `0033_agent_credential_function.py`)
- `revision = "0033"`, `down_revision = "0032"`. Before you open the PR, run `uv run alembic heads` on a merge of `origin/development`. If the head is not `0032`, stop and tell the Orchestrator. Never set `down_revision` to a revision that is not on `development`. After the migration, `uv run alembic heads` must show one head.
- `app.agent_source_credential(p_source text) RETURNS bytea`, `LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp`, owned by `aiad_owner` (the migration role). Follow the style of `0027_link_suggestion_admin.py` (`_HEAD`, `_ROLE`, `_TENANT`).
- The tenant comes only from `NULLIF(current_setting('app.tenant_id', true), '')`. The function takes no tenant argument.
- Check order: first it raises SQLSTATE `42501` when the tenant is not set or `app.roles` does not contain `management`. Then it raises `22023` when `p_source` is not one of `jira`, `notion`, `moco`, `hubspot`.
- It returns only `ciphertext` of the one row `(tenant_id, p_source)`, or NULL when that row does not exist. No other column, no other row, no list function.
- `REVOKE ALL ON FUNCTION ... FROM PUBLIC`, then `GRANT EXECUTE ON FUNCTION ... TO aiad_app`. No grant to `aiad_worker` or `aiad_ai`. No new table grant and no new policy on `app.connector_credential`. The existing Admin grants of migration 0011 stay as they are.
- `downgrade()` drops the function.
- **Tech Lead decision (2026-12-03):** the API does NOT get `AIAD_WORKER_DB_PASSWORD`, and `deploy/compose.yaml` does not change. Do not use `create_worker_engine` in the API process.

### Agent connector (`sync/factories.py`)
- A new `make_agent_open_connector(engine, settings)` next to `make_open_connector`, so both share the build step after the credential read. It reads the ciphertext with `SELECT app.agent_source_credential(:source)` in a `tenant_session(engine, context)` as `aiad_app`, then decrypts it with `unseal`. It reads `app.connector.config` and the excluded pages in the same session: `aiad_app` already reads both for Management (policies of 0008 and 0013).

### Source adapter and wiring (`agent/compose.py`)
- A small adapter opens the connector per call: `async with open_connector(tenant_id, source) as c: return await c.live_lookup(kind, ref)`. Sources: `jira`, `notion` (TeamOS), `moco`, `hubspot`.
- At the AIAD-301 marker `# AIAD-304: live lookups`, add `build_live_lookup_tools(...)` and `build_moco_hubspot_tools(...)` to the one tool list of the turn and remove the marker. Pass the complete tool list in one `build_graph` call; do not wrap tool results a second time (AIAD-168 guards).
- Any failure (no row, function error, decrypt error, bad config, source error) ends in the existing `_lookup` handler, which returns "The source is not available." to the model. Log only the exception class. Never fail the turn because of a missing source.

### Merge order
Planned order: AIAD-301, then AIAD-304, then PR #194 (AIAD-172). The migration and `make_agent_open_connector` do not need `compose.py`; only the wiring step (adapter, tools at the marker, `open_connector` keyword, `test_chat_live_lookup.py`, tool-set test update) needs AIAD-301. So the rule works both ways:
- **AIAD-301 merges first (planned):** this PR merges `origin/development` (no rebase) and contains all of the above.
- **This PR is ready first:** it may merge before AIAD-301 with the migration, `make_agent_open_connector`, the credential tests and the `Tech Lead check:` line only. The wiring step then moves to the AIAD-301 PR, which merges second; tell the Orchestrator so the AIAD-301 PR body lists it. AIAD-304 moves to `done` only when the wiring is on `development`.
- **PR #194 (AIAD-172)** merges after this task. It holds `0033_eval_tables.py` today; in its merge of `origin/development` it renames that file to `0034_eval_tables.py` and sets `down_revision = "0033"`. Do not touch PR #194.

### PR body
`Tech Lead check: live-lookup credentials reach the API through app.agent_source_credential (SECURITY DEFINER, tenant from app.tenant_id, management role, one source, ciphertext only; AIAD-304).`

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- The migration adds one function only: no change to existing rows, grants or policies.
- No new runtime dependency. One PR into `development`, Conventional Commits, under about 450 changed lines (expected about 300). Tell the Orchestrator if it grows past that.

## Out of scope
- The builder, model adapter and lifespan (AIAD-301).
- Any change to `deploy/` (no worker password in the `api` service, Tech Lead 2026-12-03).
- Changes to `cli.py`, `eval/runner.py`, PR #194 or the AIAD-167 and AIAD-168 items.
- Audit of refused tool calls (AIAD-303).

## Done when
Credential tests (`tests/db/test_agent_credential.py`). Fixture: tenant A has stored credentials for `jira` and `notion`; tenant B has stored credentials for `jira` and `hubspot`, with ciphertext bytes that differ from tenant A. Each case has exactly one expected result:
- [ ] Given a Management session of tenant A, when `app.agent_source_credential('jira')` runs as `aiad_app`, then it returns one `bytea` value equal to tenant A's `jira` ciphertext (REQ-039, REQ-070).
- [ ] Given a Management session of tenant A, when it runs with `'hubspot'` (stored only in tenant B), then it returns NULL (REQ-070, ADR-003).
- [ ] Given a Management session of tenant A, when it runs with `'moco'` (stored in no tenant), then it returns NULL (REQ-070).
- [ ] Given a Management session of tenant A, when it runs with `'github'`, then it raises SQLSTATE `22023` (REQ-070).
- [ ] Given a session of tenant A without the `management` role, when it runs with `'jira'`, then it raises SQLSTATE `42501` (REQ-070).
- [ ] Given a session with no `app.tenant_id`, when it runs with `'jira'`, then it raises SQLSTATE `42501` (REQ-070).
- [ ] Given `aiad_app` without the Admin role, when it runs `SELECT * FROM app.connector_credential`, then it gets no row (REQ-070).
- [ ] Given the migrated catalog, then for `app.agent_source_credential(text)`: `pg_proc.prosecdef` is true; `pg_proc.proconfig` contains `search_path=pg_catalog, pg_temp`; `pg_get_userbyid(proowner)` is `aiad_owner`; `has_function_privilege('aiad_app', ..., 'EXECUTE')` is true; `has_function_privilege('aiad_worker', ..., 'EXECUTE')` is false; `has_function_privilege('aiad_ai', ..., 'EXECUTE')` is false (the role that runs model-generated SQL); `aclexplode(proacl)` has no row with grantee `0` (PUBLIC) (REQ-070).

Live-lookup tests (`tests/api/test_chat_live_lookup.py`; in the AIAD-301 PR if the wiring moves there):
- [ ] Given the fake model asks for `live_lookup_jira` and a fake `open_connector` returns a result, when the turn ends, then the answer used the tool result and the saved checkpoint has no lookup result (REQ-039, REQ-040).
- [ ] Given no stored credential, a function error or a ciphertext that does not decrypt, when the model calls a live lookup, then the tool result is "The source is not available." and the turn still ends with `done` (REQ-039).
- [ ] Given a turn, when the composed tool set is listed, then it is exactly the four AIAD-301 tools plus `live_lookup_jira`, `live_lookup_teamos`, `live_lookup_moco`, `live_lookup_hubspot` (update the AIAD-301 tool-set test).

Both:
- [ ] `uv run alembic upgrade head` and `uv run alembic downgrade -1` run on the test database; `uv run alembic heads` shows one head (`0033`).
- [ ] Tests: names contain the requirement IDs (`REQ-039`, `REQ-040`, `REQ-070`). Integration tests carry `pytestmark = pytest.mark.integration` and use the `db` fixture like `tests/api/test_chat.py`. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/db/test_agent_credential.py tests/api/test_chat_live_lookup.py tests/api/test_chat_wiring.py tests/api/test_chat.py` (if this PR merges before AIAD-301: `cd backend && uv run pytest -q tests/db/test_agent_credential.py`)
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; merge checklist of the `code-host` skill green; `Tech Lead: approve` on the `Tech Lead check:` line.
- [ ] Item AIAD-304 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
