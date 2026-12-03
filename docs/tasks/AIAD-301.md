# AIAD-301: Compose the AI agent at runtime: shared builder for the API lifespan and the CLI

**Story:** AIAD-47 · **Requirement IDs:** REQ-035, REQ-039, REQ-040, REQ-060, REQ-069, REQ-070, REQ-072, REQ-079, REQ-041 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — The task reads the model provider secret, adds a data migration with a SECURITY DEFINER function that releases one source credential to the API, and sends personal data to the model provider. The PR merges only after the merge checklist in the `code-host` skill is all green (ADR-014). Write a `Tech Lead check:` line for the credential path in the PR body (see "Live lookups").
**Depends on:** none open. It builds only on merged tasks: AIAD-144 (model layer), AIAD-159 (checkpointer), AIAD-160 (audit callback), AIAD-161 (graph), AIAD-162 (chat API), AIAD-163, AIAD-164, AIAD-165, AIAD-166 (tools), AIAD-169 (caps), AIAD-175 (propose_widget).
**Blocks:** AIAD-172 (PR #194 must not merge before this task is `done`), AIAD-302 (dashboard ID in chat, turns on `propose_widget`).
**Branch:** `feat/AIAD-301-agent-composition-root` off `development`
**ADRs:** ADR-005 (model provider), ADR-006 (agent framework), ADR-003 (RLS and roles), ADR-014 (merge rules)
**Requested by:** Tech Lead, 2026-12-03.

## Goal
One shared builder composes the LangGraph agent from `Settings`. The API lifespan calls it and sets `app.state.chat_turns`, so a real `POST /api/chat/sessions/{id}/messages` turn streams an answer on Dev. The `aiad` CLI can call the same builder, so `aiad eval` (AIAD-172, PR #194) runs the same agent as the API.

## Problem today (verified on `origin/development`, 2026-12-03)
- `backend/src/aiad/api/chat.py` reads `app.state.chat_turns` (function `_factory`). Nothing in `backend/src` sets it. So every chat turn on Dev returns 503 "The AI assistant is not configured."
- No code calls `build_live_lookup_tools` (AIAD-166) or `build_moco_hubspot_tools` (AIAD-167, PR #193). The PR #193 review marks REQ-039 AC1 as unmet because of this.
- `ai_provider.build_provider()` returns a provider-neutral `ModelProvider` (`chat`, `chat_stream`, `embed`). `agent/graph.build_graph()` needs a LangChain `BaseChatModel`. No adapter between them exists.
- PR #194 adds `aiad eval`. Its `_turn_factory()` in `backend/src/aiad/eval/runner.py` raises `NotImplementedError`. `deploy/deploy.sh` runs `aiad eval --cases N` as soon as `aiad eval --help` works, so PR #194 alone breaks every Dev deploy.

No other task covers this wiring. The briefs of AIAD-161, AIAD-162, AIAD-170 and AIAD-172 and `docs/architecture.md` §2 and §6 assume a composition root but do not assign it.

## Context
- Files to add:
  - `backend/src/aiad/agent/chat_model.py`: `ProviderChatModel(BaseChatModel)`, a thin LangChain adapter over `ModelProvider`.
  - `backend/src/aiad/agent/compose.py`: the shared builder (signature below).
  - `backend/migrations/versions/0034_agent_credential_function.py`: the narrow credential path (see "Live lookups").
  - `backend/tests/agent/test_chat_model.py`, `backend/tests/api/test_chat_wiring.py`, `backend/tests/db/test_agent_credential.py`.
- Files to change: `backend/src/aiad/main.py` (lifespan); `backend/src/aiad/sync/factories.py` only to share the connector build step with a new agent `open_connector` (see "Live lookups"); `backend/src/aiad/agent/tools/live_lookup.py` only if a small source adapter fits there better than in `compose.py`. Do not change `deploy/`.
- Interfaces to use (all exist on `development`):
  - `aiad.ai_provider.build_provider(settings, http_client=None) -> ModelProvider`; `ModelProvider.chat_stream(messages, tools)` yields text `ChatChunk`s, then one chunk with `tool_calls`, then one chunk with `usage`. Messages and tools are OpenAI-shaped dicts.
  - `aiad.ai_provider.PriceTable.parse(settings.ai_price_table).cost_usd(model, tokens_in, tokens_out)`: the `CostFn` of the audit callback.
  - `aiad.agent.graph.build_graph(model, tools, checkpointer, *, max_tool_calls, guard_check)`.
  - `aiad.agent.checkpointer.open_checkpointer(conninfo, tenant_id, user_id)`: async context manager, one connection per user as `aiad_app`. It takes a libpq conninfo string, not the SQLAlchemy URL: derive it from `settings.database_url()` (for example `url.set(drivername="postgresql").render_as_string(hide_password=False)`). Never log it.
  - `aiad.agent.guard.CapGuard(engine).guard_check(context)` (AIAD-169). Use the `CapGuard` that `create_app` already puts on `app.state.cap_guard`; do not build a second one in the API (its cache is per instance).
  - `aiad.audit.callback.AuditCallback(AuditWriter(engine), cost_usd, tenant_id, user_id)` (AIAD-160): one new callback per turn.
  - Tools: `build_get_metric_tool(open_session, tenant_id)`, `build_run_curated_sql_tool(engine, context, timeout_ms=settings.ai_sql_timeout_ms, row_cap=settings.ai_sql_row_cap)`, `build_search_knowledge_tool(open_session, embed)`, `build_resolve_entity_tool(open_session)`, `build_live_lookup_tools(jira, teamos)`, `make_propose_widget(user_id=..., dashboard_id=..., load_current=...)`. `open_session` is `lambda: tenant_session(engine, context)` from `aiad.tenancy.context`. `embed` returns the vector of one text: `(await provider.embed([text])).vectors[0]`.
  - `aiad.api.chat.Turn(graph, callbacks)` and `TurnFactory = Callable[[TenantContext], AbstractAsyncContextManager[Turn]]`. PR #194 already imports `TurnFactory` from `aiad.api.chat`; keep both names there.
  - `aiad.agent.stream._events` streams `token` events from `on_chat_model_stream`. So `ProviderChatModel` must implement `_astream` (not only `_agenerate`), or the user sees the answer only at the end.
- Requirement text: `docs/requirements.md` (`### REQ-035`, `### REQ-039`, `### REQ-040`, `### REQ-060`, `### REQ-069`, `### REQ-072`, `### REQ-079`, `### REQ-041`).
- Design: `docs/architecture.md` §2 (agent inside `api`), §6 (agent, tools), §12 (env vars: `AI_PROVIDER`, `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `OPENAI_PROJECT_ID`, `AZURE_OPENAI_*`, `AI_CHAT_MODEL`, `AI_SMALL_MODEL`, `AI_EMBEDDING_MODEL`, `AI_PRICE_TABLE`, `AI_ANSWER_TIMEOUT_SECONDS`, `AI_MAX_TOOL_CALLS`, `AI_SQL_TIMEOUT_MS`, `AI_SQL_ROW_CAP`).
- Model provider secret: `OPENAI_API_KEY` (with `AI_PROVIDER=openai`), or `AZURE_OPENAI_API_KEY` (with `AI_PROVIDER=azure_openai`). `Settings` reads them; `deploy/compose.yaml` passes them to the `api` service from the VM `.env`. The Tech Lead set the key on Dev on 2026-12-03. Do not ask for it and do not add a new secret name.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Design
### Builder (`agent/compose.py`)
```python
def build_turn_factory(
    settings: Settings,
    engine: AsyncEngine,                 # aiad_app engine
    *,
    cap_guard: CapGuard,
    provider: ModelProvider | None = None,         # test seam: the fake model sits here
    open_connector: OpenConnector | None = None,   # test seam for live lookups
) -> TurnFactory | None
```
- Returns `None` when `settings.ai_provider is None`. `create_app` then leaves `app.state.chat_turns` unset, and the chat API keeps the 503 "not configured" answer.
- When `AI_PROVIDER` is set, build the provider once (`build_provider` already fails fast on a missing model price). A bad config fails the API start, so the deploy health step fails, not the first question.
- The returned factory is an async context manager per turn. For one `TenantContext` it: opens the checkpointer for the tenant and user, builds the tools for that context, builds the graph with `max_tool_calls=settings.ai_max_tool_calls` and `guard_check=cap_guard.guard_check(context)`, and yields `Turn(graph, (AuditCallback(...),))`.
- Tool set: `get_metric`, `run_curated_sql`, `search_knowledge`, `resolve_entity`, `live_lookup_jira`, `live_lookup_teamos`. No `propose_widget` here: AIAD-302 adds the dashboard ID to the chat request and binds `propose_widget` in this builder when it is present. Add `build_moco_hubspot_tools(moco, hubspot)` if PR #193 (AIAD-167) is merged when you start. If it is not merged, leave a one-line `# AIAD-167:` marker where it goes and write the line to add in the PR body; AIAD-167 then adds it.
- The CLI uses the same function: `build_turn_factory(settings, create_async_engine(settings.database_url()), cap_guard=CapGuard(engine))`. Do not change `cli.py` or `eval/runner.py` here: PR #194 owns them and replaces its `_turn_factory()` body with this call after a rebase.

### Model adapter (`agent/chat_model.py`)
- `ProviderChatModel(provider, model_name)` converts LangChain messages to OpenAI-shaped dicts (system, user, assistant with `tool_calls`, tool with `tool_call_id`) and LangChain tools to OpenAI function tools (`langchain_core.utils.function_calling.convert_to_openai_tool`).
- `bind_tools` stores the converted tools; `_astream` maps text `ChatChunk`s to `AIMessageChunk(content=...)`, the tool-call chunk to `tool_call_chunks`, and the usage chunk to `usage_metadata` (`input_tokens`, `output_tokens`, `total_tokens`). `_agenerate` collects `_astream`. The audit callback reads `usage_metadata` (`audit/callback.py`, `_usage`), so caps and the audit log get real token counts.
- `_llm_type` returns the provider name. No prompt or answer text in any log or exception (`ModelProviderError` already carries none).
- No new dependency: `langchain-core` is in the lock file.

### Live lookups
- `build_live_lookup_tools` needs `LiveSource` objects. Use a small adapter that opens the connector per call: `async with open_connector(tenant_id, source) as c: return await c.live_lookup(kind, ref)`. Sources: `jira`, `notion` (TeamOS), and `moco`, `hubspot` with AIAD-167.
- Why a new path: `app.connector_credential` allows SELECT for `aiad_app` only with the Admin role, and for `aiad_worker` (migration 0011). A Management chat user is not Admin. **Tech Lead decision (2026-12-03):** the API does NOT get `AIAD_WORKER_DB_PASSWORD`, and `deploy/compose.yaml` does not change. Do not use `create_worker_engine` in the API process.
- The narrow path (migration `0034_agent_credential_function.py`):
  - `app.agent_source_credential(p_source text) RETURNS bytea`, `LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp`, owned by `aiad_owner` (the migration role). Follow the style of `0027_link_suggestion_admin.py` (`_HEAD`, `_ROLE`, `_TENANT`).
  - The tenant comes only from `NULLIF(current_setting('app.tenant_id', true), '')`, which `tenant_session` sets from the server-side session. The function takes no tenant argument.
  - It raises SQLSTATE `42501` when the tenant is not set or `app.roles` does not contain `management`. It raises `22023` when `p_source` is not one of `jira`, `notion`, `moco`, `hubspot`.
  - It returns only `ciphertext` of the one row `(tenant_id, p_source)`, or NULL. No other column, no other row, no list function.
  - `REVOKE ALL ON FUNCTION ... FROM PUBLIC`, then `GRANT EXECUTE ON FUNCTION ... TO aiad_app`. No new table grant and no new policy on `app.connector_credential`. The existing Admin grants of migration 0011 stay as they are.
  - `downgrade()` drops the function.
  - Migration slot: `0034` (`0034_agent_credential_function.py`). Today `0032` is the head on `development`, and open PR #194 (AIAD-172) holds `0033`. The order may shift: #194 cannot merge before this task, so `0033` is not on `development` when this PR merges. Before the merge, check the head on `origin/development`: if it is still `0032`, rename this migration to `0033` with `down_revision = "0032"`, tell the Orchestrator, and #194 then renumbers its file to `0034` on its rebase (the AIAD-172 log records this). Never set `down_revision` to a revision that is not on `development`. `uv run alembic heads` must show one head.
- Application side: a new `make_agent_open_connector(engine, settings)` in `sync/factories.py`, next to `make_open_connector`, so both share the build step after the credential read. It reads the ciphertext with `SELECT app.agent_source_credential(:source)` in a `tenant_session(engine, context)` as `aiad_app`, then decrypts it with `unseal(key, tenant_id, source, blob)` from `aiad.sync.credentials` (the AAD binds the blob to tenant and source). It reads `app.connector.config` and the excluded pages in the same session: `aiad_app` already reads both for Management (policies of 0008 and 0013).
- Any failure (no row, function error, decrypt error, bad config, source error) ends in the existing `_lookup` handler, which returns "The source is not available." to the model. Log only the exception class. Never fail the turn because of a missing source.
- PR body: `Tech Lead check: live-lookup credentials reach the API through app.agent_source_credential (SECURITY DEFINER, tenant from app.tenant_id, management role, one source, ciphertext only; AIAD-301).`

### AIAD-168 guards (PR #192, in review)
PR #192 puts its guards inside `build_graph`: it fixes the tool allowlist from the `tools` argument, refuses `run_curated_sql` calls that name sensitive columns, and wraps every tool result as a data block (`agent/data_blocks.wrap`). It also changes `prompts.py`. Nothing to wire: the builder calls `build_graph` with the full tool set of the turn, so the guards apply to API and CLI turns alike. Rules for this task: pass the complete tool list in one `build_graph` call (never add tools later), and do not wrap tool results a second time in the builder. If #192 merges first, rebase and run the injection tests (`tests/agent/test_injection.py`) with the wiring test.

### API lifespan (`main.py`)
- In `create_app`, add a keyword `chat_turns: TurnFactory | None = None` (test seam). In the lifespan, before `yield`: `app.state.chat_turns = chat_turns or build_turn_factory(settings, engine, cap_guard=app.state.cap_guard)`. Keep `create_app` signature changes to that one keyword.
- Existing tests in `tests/api/test_chat.py` set `app.state.chat_turns` directly. They must stay green unchanged.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- Provider calls keep `store=False` (the `SdkProvider` already sends it). EU endpoint only (`OPENAI_BASE_URL`, ADR-005 amendment); do not add a default host.
- One PR into `development`, Conventional Commits. Aim for under 400 changed lines. Expected size: about 330 lines of code (adapter, builder, lifespan, migration, agent `open_connector`) and about 280 lines of tests, so about 600 lines. Ask the Orchestrator for a size exception in the PR body. If it grows past about 700 lines, move the live-lookup part (migration, agent `open_connector`, source adapter and their tests) into a follow-up PR and tell the Orchestrator; do not split otherwise.
- The migration adds one function only: no change to existing rows, grants or policies.
- No new runtime dependency. Stack per ADR-001.

## Out of scope
- Changes to `cli.py`, `eval/runner.py` or `deploy/deploy.sh` (PR #194 and AIAD-174 own them).
- A dashboard ID in the chat request and `propose_widget` in chat turns: AIAD-302.
- Any change to `deploy/` (no worker password in the `api` service, Tech Lead 2026-12-03).
- The model call timeout from `AI_ANSWER_TIMEOUT_SECONDS`: `run_events` keeps its default of 30 s.
- Any change to AIAD-141, AIAD-167 or AIAD-168 items.

## Smoke after the Dev deploy
- The existing `eval` step in `deploy/deploy.sh` (AIAD-174 sets `EVAL_SMOKE_CASES=10` on Dev) runs `aiad eval --cases N` in the `api` container after the health check. It starts to run when PR #194 merges, and PR #194 merges only after this task. That step is the post-deploy smoke for the composed agent; it fails the deploy on a failed run.
- Until then, the deploy `health` step covers the start: a bad AI config fails `create_app`, so the health step fails.

## Done when
- [ ] Given `AI_PROVIDER` is not set, when a Management user posts a message, then the API answers 503 "The AI assistant is not configured." (REQ-035).
- [ ] Given `AI_PROVIDER` is set and a fake `ModelProvider` that streams two text chunks and usage, when a Management user posts a message to `create_app(...)` with no `chat_turns` override, then the SSE stream has `token` events before `done`, and `app.audit_event` has one row with the fake token counts (REQ-035, REQ-060). The fake replaces only the provider; graph, checkpointer, guard, audit callback and tools are the real ones.
- [ ] Given a Management session of tenant A and stored credentials for `jira` and `notion` in tenants A and B, when `app.agent_source_credential('jira')` runs as `aiad_app`, then it returns only tenant A's `jira` ciphertext. Tenant B's row, another source, an unknown source and a session without the `management` role give no credential (NULL or SQLSTATE 42501/22023). The result has one `bytea` value and no other column. `aiad_app` without the Admin role still gets no row from `SELECT * FROM app.connector_credential` (REQ-039, REQ-070, ADR-003).
- [ ] Given no stored credential, a function error or a ciphertext that does not decrypt, when the model calls a live lookup, then the tool result is "The source is not available." and the turn still ends with `done` (REQ-039).
- [ ] Given the fake model asks for `live_lookup_jira` and a fake `open_connector` returns a result, when the turn ends, then the answer used the tool result and the saved checkpoint has no lookup result (REQ-039, REQ-040).
- [ ] Given the tenant is at its cap, when the turn runs, then the model gets no call (REQ-060).
- [ ] Given a turn, when the composed tool set is listed, then it has exactly the tools named in "Builder" (one test, so a lost tool fails CI).
- [ ] Unit tests for `ProviderChatModel`: message and tool conversion, text streaming, tool-call chunk, usage on the final message.
- [ ] `uv run alembic upgrade head` and `uv run alembic downgrade -1` run on the test database; `uv run alembic heads` shows one head.
- [ ] Tests: names contain the requirement IDs (`REQ-035`, `REQ-039`, `REQ-060`). Integration tests carry `pytestmark = pytest.mark.integration` and use the `db` fixture like `tests/api/test_chat.py`. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/api/test_chat_wiring.py tests/agent/test_chat_model.py tests/db/test_agent_credential.py tests/api/test_chat.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; merge checklist of the `code-host` skill green; `Tech Lead: approve` on the `Tech Lead check:` line.
- [ ] Item AIAD-301 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
