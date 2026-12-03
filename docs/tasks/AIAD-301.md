# AIAD-301: Compose the AI agent at runtime: shared builder for the API lifespan and the CLI

**Story:** AIAD-47 · **Requirement IDs:** REQ-035, REQ-039, REQ-040, REQ-060, REQ-070 · **Labels:** backend · **Estimate:** L, split upfront into two PRs of about M each (PR A about 400 changed lines, PR B about 300 changed lines; each under 450) · **Sprint:** 2
**Risk:** risk:high — PR A reads the model provider secret and sends personal data to the model provider. PR B adds a data migration with a SECURITY DEFINER function that releases one source credential to the API. Each PR merges only after the merge checklist in the `code-host` skill is all green (ADR-014). PR B also writes a `Tech Lead check:` line for the credential path in the PR body (see "PR B: live lookups").
**Depends on:** none open. It builds only on merged tasks: AIAD-144 (model layer), AIAD-159 (checkpointer), AIAD-160 (audit callback), AIAD-161 (graph), AIAD-162 (chat API), AIAD-163, AIAD-164, AIAD-165, AIAD-166, AIAD-167 (tools), AIAD-169 (caps), AIAD-175 (propose_widget).
**Blocks:** AIAD-172 (PR #194 must not merge before this task is `done`, that is, before PR B merges), AIAD-302 (dashboard ID in chat, turns on `propose_widget`; it needs PR A only).
**Branches:** PR A `feat/AIAD-301-agent-composition-root`, PR B `feat/AIAD-301-agent-source-credential`, both off `development`. PR B starts after PR A merges.
**ADRs:** ADR-005 (model provider), ADR-006 (agent framework), ADR-003 (RLS and roles), ADR-014 (merge rules)
**Requested by:** Tech Lead, 2026-12-03. **Split:** Tech Lead decision, 2026-12-03: one key (AIAD-301), two PRs, each under about 450 changed lines. Do not create a new key for PR B.

## Goal
One shared builder composes the LangGraph agent from `Settings`. The API lifespan calls it and sets `app.state.chat_turns`, so a real `POST /api/chat/sessions/{id}/messages` turn streams an answer on Dev. The `aiad` CLI can call the same builder, so `aiad eval` (AIAD-172, PR #194) runs the same agent as the API. PR A delivers the builder without live lookups. PR B adds the live lookups and the narrow credential path that they need.

## Problem today (verified on `origin/development`, 2026-12-03)
- `backend/src/aiad/api/chat.py` reads `app.state.chat_turns` (function `_factory`). Nothing in `backend/src` sets it. So every chat turn on Dev returns 503 "The AI assistant is not configured."
- No code calls `build_live_lookup_tools` (AIAD-166) or `build_moco_hubspot_tools` (AIAD-167, merged in PR #193). The PR #193 review marks REQ-039 AC1 as unmet because of this.
- `ai_provider.build_provider()` returns a provider-neutral `ModelProvider` (`chat`, `chat_stream`, `embed`). `agent/graph.build_graph()` needs a LangChain `BaseChatModel`. No adapter between them exists.
- PR #194 adds `aiad eval`. Its `_turn_factory()` in `backend/src/aiad/eval/runner.py` raises `NotImplementedError`. `deploy/deploy.sh` runs `aiad eval --cases N` as soon as `aiad eval --help` works, so PR #194 alone breaks every Dev deploy.

No other task covers this wiring. The briefs of AIAD-161, AIAD-162, AIAD-170 and AIAD-172 and `docs/architecture.md` §2 and §6 assume a composition root but do not assign it.

## Split into two PRs (Tech Lead, 2026-12-03)
| PR | Branch | Contents | Expected size |
|----|--------|----------|---------------|
| A | `feat/AIAD-301-agent-composition-root` | `agent/chat_model.py`, `agent/compose.py`, the `main.py` lifespan, the stack SSE test, the 503 test, the cap test, the tool-set test, the `ProviderChatModel` unit tests. No live lookups (also not the MOCO/HubSpot tools). | about 220 lines of code, about 180 lines of tests: about 400 |
| B | `feat/AIAD-301-agent-source-credential` | Migration `0033_agent_credential_function.py` (`down_revision = "0032"`), `make_agent_open_connector`, the source adapter, the live-lookup wiring at the PR A marker (Jira, TeamOS, MOCO, HubSpot tools), the credential tests, the live-lookup wiring test. Carries the `Tech Lead check:` line. | about 110 lines of code, about 190 lines of tests: about 300 |

- Open PR B only after PR A merges. Branch PR B off `development` after that merge.
- Move the item to `in_review` with the PR A link, and keep it in `in_review` after PR A merges (add the PR B link when PR B opens). The item moves to `done` only when PR B merges.
- If one PR grows past about 450 changed lines, stop and tell the Orchestrator. Do not split further on your own.

## Context
- Files to add:
  - PR A: `backend/src/aiad/agent/chat_model.py` (`ProviderChatModel(BaseChatModel)`, a thin LangChain adapter over `ModelProvider`); `backend/src/aiad/agent/compose.py` (the shared builder, signature below); `backend/tests/agent/test_chat_model.py`; `backend/tests/api/test_chat_wiring.py`.
  - PR B: `backend/migrations/versions/0033_agent_credential_function.py`; `backend/tests/db/test_agent_credential.py`; `backend/tests/api/test_chat_live_lookup.py`.
- Files to change:
  - PR A: `backend/src/aiad/main.py` (lifespan).
  - PR B: `backend/src/aiad/agent/compose.py` (live-lookup wiring at the marker); `backend/src/aiad/sync/factories.py` (only to share the connector build step with `make_agent_open_connector`); `backend/src/aiad/agent/tools/live_lookup.py` only if the small source adapter fits there better than in `compose.py`; `backend/tests/api/test_chat_wiring.py` (the tool-set test now lists eight tools).
  - Neither PR changes `deploy/`.
- Interfaces to use (all exist on `development`):
  - `aiad.ai_provider.build_provider(settings, http_client=None) -> ModelProvider`; `ModelProvider.chat_stream(messages, tools)` yields text `ChatChunk`s, then one chunk with `tool_calls`, then one chunk with `usage`. Messages and tools are OpenAI-shaped dicts.
  - `aiad.ai_provider.PriceTable.parse(settings.ai_price_table).cost_usd(model, tokens_in, tokens_out)`: the `CostFn` of the audit callback.
  - `aiad.agent.graph.build_graph(model, tools, checkpointer, *, max_tool_calls, guard_check)`.
  - `aiad.agent.checkpointer.open_checkpointer(conninfo, tenant_id, user_id)`: async context manager, one connection per user as `aiad_app`. It takes a libpq conninfo string, not the SQLAlchemy URL: derive it from `settings.database_url()` (for example `url.set(drivername="postgresql").render_as_string(hide_password=False)`). Never log it.
  - `aiad.agent.guard.CapGuard(engine).guard_check(context)` (AIAD-169). Use the `CapGuard` that `create_app` already puts on `app.state.cap_guard`; do not build a second one in the API (its cache is per instance).
  - `aiad.audit.callback.AuditCallback(AuditWriter(engine), cost_usd, tenant_id, user_id)` (AIAD-160): one new callback per turn.
  - Tools (PR A): `build_get_metric_tool(open_session, tenant_id)`, `build_run_curated_sql_tool(engine, context, timeout_ms=settings.ai_sql_timeout_ms, row_cap=settings.ai_sql_row_cap)`, `build_search_knowledge_tool(open_session, embed)`, `build_resolve_entity_tool(open_session)`. `open_session` is `lambda: tenant_session(engine, context)` from `aiad.tenancy.context`. `embed` returns the vector of one text: `(await provider.embed([text])).vectors[0]`.
  - Tools (PR B): `build_live_lookup_tools(jira, teamos)` (`live_lookup_jira`, `live_lookup_teamos`) and `build_moco_hubspot_tools(moco, hubspot)` (`live_lookup_moco`, `live_lookup_hubspot`) from `aiad.agent.tools.live_lookup`.
  - `aiad.api.chat.Turn(graph, callbacks)` and `TurnFactory = Callable[[TenantContext], AbstractAsyncContextManager[Turn]]`. PR #194 already imports `TurnFactory` from `aiad.api.chat`; keep both names there.
  - `aiad.agent.stream._events` streams `token` events from `on_chat_model_stream`. So `ProviderChatModel` must implement `_astream` (not only `_agenerate`), or the user sees the answer only at the end.
- Requirement text: `docs/requirements.md` (`### REQ-035`, `### REQ-039`, `### REQ-040`, `### REQ-060`, `### REQ-070`).
- Design: `docs/architecture.md` §2 (agent inside `api`), §6 (agent, tools), §12 (env vars: `AI_PROVIDER`, `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `OPENAI_PROJECT_ID`, `AZURE_OPENAI_*`, `AI_CHAT_MODEL`, `AI_SMALL_MODEL`, `AI_EMBEDDING_MODEL`, `AI_PRICE_TABLE`, `AI_ANSWER_TIMEOUT_SECONDS`, `AI_MAX_TOOL_CALLS`, `AI_SQL_TIMEOUT_MS`, `AI_SQL_ROW_CAP`).
- Model provider secret: `OPENAI_API_KEY` (with `AI_PROVIDER=openai`), or `AZURE_OPENAI_API_KEY` (with `AI_PROVIDER=azure_openai`). `Settings` reads them; `deploy/compose.yaml` passes them to the `api` service from the VM `.env`. The Tech Lead set the key on Dev on 2026-12-03. Do not ask for it and do not add a new secret name.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Design
### Builder (`agent/compose.py`, PR A)
```python
def build_turn_factory(
    settings: Settings,
    engine: AsyncEngine,                 # aiad_app engine
    *,
    cap_guard: CapGuard,
    provider: ModelProvider | None = None,         # test seam: the fake model sits here
) -> TurnFactory | None
```
- PR B adds one keyword: `open_connector: OpenConnector | None = None` (test seam for live lookups).
- Returns `None` when `settings.ai_provider is None`. `create_app` then leaves `app.state.chat_turns` unset, and the chat API keeps the 503 "not configured" answer.
- When `AI_PROVIDER` is set, build the provider once (`build_provider` already fails fast on a missing model price). A bad config fails the API start, so the deploy health step fails, not the first question.
- The returned factory is an async context manager per turn. For one `TenantContext` it: opens the checkpointer for the tenant and user, builds the tools for that context, builds the graph with `max_tool_calls=settings.ai_max_tool_calls` and `guard_check=cap_guard.guard_check(context)`, and yields `Turn(graph, (AuditCallback(...),))`.
- Tool set in PR A: `get_metric`, `run_curated_sql`, `search_knowledge`, `resolve_entity`. Put one marker line `# AIAD-301 PR B: live lookups` where the tool list is built. PR B adds `live_lookup_jira`, `live_lookup_teamos`, `live_lookup_moco` and `live_lookup_hubspot` at that marker and removes the marker. No `propose_widget`: AIAD-302 adds the dashboard ID to the chat request and binds `propose_widget` in this builder when it is present.
- The CLI uses the same function: `build_turn_factory(settings, create_async_engine(settings.database_url()), cap_guard=CapGuard(engine))`. Do not change `cli.py` or `eval/runner.py` here: PR #194 owns them and replaces its `_turn_factory()` body with this call after it merges `origin/development`.

### Model adapter (`agent/chat_model.py`, PR A)
- `ProviderChatModel(provider, model_name)` converts LangChain messages to OpenAI-shaped dicts (system, user, assistant with `tool_calls`, tool with `tool_call_id`) and LangChain tools to OpenAI function tools (`langchain_core.utils.function_calling.convert_to_openai_tool`).
- `bind_tools` stores the converted tools; `_astream` maps text `ChatChunk`s to `AIMessageChunk(content=...)`, the tool-call chunk to `tool_call_chunks`, and the usage chunk to `usage_metadata` (`input_tokens`, `output_tokens`, `total_tokens`). `_agenerate` collects `_astream`. The audit callback reads `usage_metadata` (`audit/callback.py`, `_usage`), so caps and the audit log get real token counts.
- `_llm_type` returns the provider name. No prompt or answer text in any log or exception (`ModelProviderError` already carries none).
- No new dependency: `langchain-core` is in the lock file.

### API lifespan (`main.py`, PR A)
- In `create_app`, add a keyword `chat_turns: TurnFactory | None = None` (test seam). In the lifespan, before `yield`: `app.state.chat_turns = chat_turns or build_turn_factory(settings, engine, cap_guard=app.state.cap_guard)`. Keep `create_app` signature changes to that one keyword.
- Existing tests in `tests/api/test_chat.py` set `app.state.chat_turns` directly. They must stay green unchanged.

### AIAD-168 guards (PR #192, in review)
PR #192 puts its guards inside `build_graph`: it fixes the tool allowlist from the `tools` argument, refuses `run_curated_sql` calls that name sensitive columns, and wraps every tool result as a data block (`agent/data_blocks.wrap`). It also changes `prompts.py`. Nothing to wire: the builder calls `build_graph` with the full tool set of the turn, so the guards apply to API and CLI turns alike. Rules for both PRs: pass the complete tool list in one `build_graph` call (never add tools later), and do not wrap tool results a second time in the builder. If #192 merges first, merge `origin/development` into your branch (no rebase) and run the injection tests (`tests/agent/test_injection.py`) with the wiring test.

### PR B: live lookups
- `build_live_lookup_tools` and `build_moco_hubspot_tools` need `LiveSource` objects. Use a small adapter that opens the connector per call: `async with open_connector(tenant_id, source) as c: return await c.live_lookup(kind, ref)`. Sources: `jira`, `notion` (TeamOS), `moco`, `hubspot`.
- Why a new path: `app.connector_credential` allows SELECT for `aiad_app` only with the Admin role, and for `aiad_worker` (migration 0011). A Management chat user is not Admin. **Tech Lead decision (2026-12-03):** the API does NOT get `AIAD_WORKER_DB_PASSWORD`, and `deploy/compose.yaml` does not change. Do not use `create_worker_engine` in the API process.
- The narrow path (migration `0033_agent_credential_function.py`):
  - `revision = "0033"`, `down_revision = "0032"`. Before you open PR B, check the head on `origin/development` with `uv run alembic heads`. If it is not `0032`, stop and tell the Orchestrator. Never set `down_revision` to a revision that is not on `development`. After the migration, `uv run alembic heads` must show one head.
  - PR #194 (AIAD-172) holds a `0033_eval_tables.py` today. It merges `origin/development` after PR B merges, renames its file to `0034_eval_tables.py` and sets `down_revision = "0033"` (the AIAD-172 log records this). Do not touch PR #194.
  - `app.agent_source_credential(p_source text) RETURNS bytea`, `LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp`, owned by `aiad_owner` (the migration role). Follow the style of `0027_link_suggestion_admin.py` (`_HEAD`, `_ROLE`, `_TENANT`).
  - The tenant comes only from `NULLIF(current_setting('app.tenant_id', true), '')`, which `tenant_session` sets from the server-side session. The function takes no tenant argument.
  - Check order: first it raises SQLSTATE `42501` when the tenant is not set or `app.roles` does not contain `management`. Then it raises `22023` when `p_source` is not one of `jira`, `notion`, `moco`, `hubspot`.
  - It returns only `ciphertext` of the one row `(tenant_id, p_source)`, or NULL when that row does not exist. No other column, no other row, no list function.
  - `REVOKE ALL ON FUNCTION ... FROM PUBLIC`, then `GRANT EXECUTE ON FUNCTION ... TO aiad_app`. No grant to `aiad_worker`. No new table grant and no new policy on `app.connector_credential`. The existing Admin grants of migration 0011 stay as they are.
  - `downgrade()` drops the function.
- Application side: a new `make_agent_open_connector(engine, settings)` in `sync/factories.py`, next to `make_open_connector`, so both share the build step after the credential read. It reads the ciphertext with `SELECT app.agent_source_credential(:source)` in a `tenant_session(engine, context)` as `aiad_app`, then decrypts it with `unseal(key, tenant_id, source, blob)` from `aiad.sync.credentials` (the AAD binds the blob to tenant and source). It reads `app.connector.config` and the excluded pages in the same session: `aiad_app` already reads both for Management (policies of 0008 and 0013).
- Any failure (no row, function error, decrypt error, bad config, source error) ends in the existing `_lookup` handler, which returns "The source is not available." to the model. Log only the exception class. Never fail the turn because of a missing source.
- PR B body: `Tech Lead check: live-lookup credentials reach the API through app.agent_source_credential (SECURITY DEFINER, tenant from app.tenant_id, management role, one source, ciphertext only; AIAD-301).`

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or the PRs.
- Provider calls keep `store=False` (the `SdkProvider` already sends it). EU endpoint only (`OPENAI_BASE_URL`, ADR-005 amendment); do not add a default host.
- Two PRs into `development` (see "Split into two PRs"), Conventional Commits, each under about 450 changed lines.
- The migration adds one function only: no change to existing rows, grants or policies.
- No new runtime dependency. Stack per ADR-001.

## Out of scope
- Changes to `cli.py`, `eval/runner.py` or `deploy/deploy.sh` (PR #194 and AIAD-174 own them).
- A dashboard ID in the chat request and `propose_widget` in chat turns: AIAD-302.
- Any change to `deploy/` (no worker password in the `api` service, Tech Lead 2026-12-03).
- The model call timeout from `AI_ANSWER_TIMEOUT_SECONDS`: `run_events` keeps its default of 30 s. Answer latency (REQ-072) is measured by AIAD-172, not here.
- Audit of refused tool calls (PR #192 review finding 4): a separate backlog item.
- Any change to AIAD-141, AIAD-167 or AIAD-168 items.

## Smoke after the Dev deploy
- The existing `eval` step in `deploy/deploy.sh` runs `aiad eval --cases N` in the `api` container after the health check. AIAD-174 will set `EVAL_SMOKE_CASES=10` on Dev; until then, Dev runs the full eval set in that step. The step starts to run when PR #194 merges, and PR #194 merges only after this task is `done`. That step is the post-deploy smoke for the composed agent; it fails the deploy on a failed run.
- Until then, the deploy `health` step covers the start: a bad AI config fails `create_app`, so the health step fails.

## Done when
### PR A (`feat/AIAD-301-agent-composition-root`)
- [ ] Given `AI_PROVIDER` is not set, when a Management user posts a message, then the API answers 503 "The AI assistant is not configured." (REQ-035).
- [ ] Given `AI_PROVIDER` is set and a fake `ModelProvider` that streams two text chunks and usage, when a Management user posts a message to `create_app(...)` with no `chat_turns` override, then the SSE stream has `token` events before `done`, and `app.audit_event` has one row with the fake token counts (REQ-035, REQ-060). The fake replaces only the provider; graph, checkpointer, guard, audit callback and tools are the real ones.
- [ ] Given the tenant is at its cap, when the turn runs, then the model gets no call (REQ-060).
- [ ] Given a turn, when the composed tool set is listed, then it is exactly `get_metric`, `run_curated_sql`, `search_knowledge`, `resolve_entity` (one test, so a lost tool fails CI).
- [ ] Unit tests for `ProviderChatModel`: message and tool conversion, text streaming, tool-call chunk, usage on the final message (REQ-035).
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/api/test_chat_wiring.py tests/agent/test_chat_model.py tests/api/test_chat.py`

### PR B (`feat/AIAD-301-agent-source-credential`)
Credential tests (`tests/db/test_agent_credential.py`). Fixture: tenant A has stored credentials for `jira` and `notion`; tenant B has stored credentials for `jira` and `hubspot`, with ciphertext bytes that differ from tenant A. Each case has exactly one expected result:
- [ ] Given a Management session of tenant A, when `app.agent_source_credential('jira')` runs as `aiad_app`, then it returns one `bytea` value equal to tenant A's `jira` ciphertext (REQ-039, REQ-070).
- [ ] Given a Management session of tenant A, when it runs with `'hubspot'` (stored only in tenant B), then it returns NULL (REQ-070, ADR-003).
- [ ] Given a Management session of tenant A, when it runs with `'moco'` (stored in no tenant), then it returns NULL.
- [ ] Given a Management session of tenant A, when it runs with `'github'`, then it raises SQLSTATE `22023`.
- [ ] Given a session of tenant A without the `management` role, when it runs with `'jira'`, then it raises SQLSTATE `42501`.
- [ ] Given a session with no `app.tenant_id`, when it runs with `'jira'`, then it raises SQLSTATE `42501`.
- [ ] Given `aiad_app` without the Admin role, when it runs `SELECT * FROM app.connector_credential`, then it gets no row (REQ-070).
- [ ] Given the migrated catalog, then for `app.agent_source_credential(text)`: `pg_proc.prosecdef` is true; `pg_proc.proconfig` contains `search_path=pg_catalog, pg_temp`; `pg_get_userbyid(proowner)` is `aiad_owner`; `has_function_privilege('aiad_app', ..., 'EXECUTE')` is true; `has_function_privilege('aiad_worker', ..., 'EXECUTE')` is false; `aclexplode(proacl)` has no row with grantee `0` (PUBLIC) (REQ-070).

Live-lookup tests (`tests/api/test_chat_live_lookup.py`):
- [ ] Given the fake model asks for `live_lookup_jira` and a fake `open_connector` returns a result, when the turn ends, then the answer used the tool result and the saved checkpoint has no lookup result (REQ-039, REQ-040).
- [ ] Given no stored credential, a function error or a ciphertext that does not decrypt, when the model calls a live lookup, then the tool result is "The source is not available." and the turn still ends with `done` (REQ-039).
- [ ] Given a turn, when the composed tool set is listed, then it is exactly the four PR A tools plus `live_lookup_jira`, `live_lookup_teamos`, `live_lookup_moco`, `live_lookup_hubspot` (update the PR A tool-set test).
- [ ] `uv run alembic upgrade head` and `uv run alembic downgrade -1` run on the test database; `uv run alembic heads` shows one head (`0033`).
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/db/test_agent_credential.py tests/api/test_chat_live_lookup.py tests/api/test_chat_wiring.py tests/api/test_chat.py`

### Both PRs
- [ ] Tests: names contain the requirement IDs (`REQ-035`, `REQ-039`, `REQ-040`, `REQ-060`, `REQ-070`). Integration tests carry `pytestmark = pytest.mark.integration` and use the `db` fixture like `tests/api/test_chat.py`. Coverage >= 80% on changed lines.
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; merge checklist of the `code-host` skill green. PR B also needs `Tech Lead: approve` on its `Tech Lead check:` line.
- [ ] Item AIAD-301 moved through `in_progress` → `in_review` (with the PR A link, then the PR B link) → `done` with `node scripts/backlog.mjs`. It moves to `done` only when PR B merges.
