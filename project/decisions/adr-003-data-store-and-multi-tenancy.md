---
status: accepted   # proposed | accepted | superseded
date: 2026-11-10
amended: 2026-12-04 (the worker also uses aiad_app for the agent resume job; a one-off Staging evaluation container uses the aiad_owner password)
---
# ADR-003: PostgreSQL 16 + pgvector with row-level security for multi-tenancy

## Context
AIAD stores data of three tenants (Code Invention, EW-Tec, futurebrains). The database must enforce tenant isolation for every query, including AI queries (PRD 4.10, section 5). PRD section 7 fixes PostgreSQL 16 + pgvector with the schemas `raw`, `core`, `curated` and `app`. Data volumes are small (estimate: under 5 GB per environment). Requirements served: REQ-016, REQ-019, REQ-021, REQ-022, REQ-053, REQ-054, REQ-055, REQ-066, REQ-067, REQ-077, REQ-082.

## Decision
- One PostgreSQL 16 database per environment with pgvector. Shared tables with a non-null `tenant_id` on every table in `raw`, `core`, `curated` and `app`.
- Every table has `ENABLE` and `FORCE ROW LEVEL SECURITY`. Policies compare `tenant_id` with `current_setting('app.tenant_id', true)`. Business tables also require `'management' = ANY(app.roles)`; the inactive roles (employee, team lead, client) have designed policies on `app.person_id`, `app.team_ids` and `app.client_ids`.
- The API and the worker open each transaction with `set_config('app.tenant_id', …, true)`, `app.user_id` and `app.roles` (the parameterised form of `SET LOCAL`). The settings end with the transaction, so a pooled connection keeps no tenant context. The worker job wrapper sets `app.tenant_id` from the job and `app.roles = 'worker'`. The write policies on the `raw`, `core` and `curated` aggregate tables apply `TO aiad_worker` with a tenant match only. *(Changed on 2026-12-04: the agent resume job in the worker connects as `aiad_app` and sets the user ID and the user's roles from `app.user_account`, not `app.roles = 'worker'`. See Amendment 2026-12-04.)*
- For an AI tool call, the API sets the settings as `aiad_app` and then runs `SET LOCAL ROLE aiad_ai` in the same transaction. The API executes the model SQL as exactly one statement (psycopg extended protocol), and the sqlglot check accepts only one SELECT (it rejects `SET`, `RESET`, `SET ROLE`, other statement types and multiple statements). These two controls block `SET app.*`, `RESET ROLE` and `SET ROLE aiad_app`. A migration revokes EXECUTE on `pg_catalog.set_config(text,text,boolean)` from PUBLIC and grants it only to `aiad_app`, `aiad_worker` and `aiad_owner` (migrations and the backup script, because `pg_dump` calls `set_config`). The revoke blocks the remaining path: a `set_config` call inside a SELECT. *(Changed on 2026-12-04: the agent resume job in the worker runs the same tool calls with the same controls, as `aiad_app` and then `SET LOCAL ROLE aiad_ai`. See Amendment 2026-12-04.)*
- Database roles: `aiad_owner` (migrations only, owns the objects), `aiad_app` (API), `aiad_worker` (sync and jobs), `aiad_ai` (SELECT on `curated` views only), `aiad_curated_owner` (owns the curated views; no BYPASSRLS). No application role is superuser or has BYPASSRLS. *(Changed on 2026-12-04: the `worker` service also uses `aiad_app` for the agent resume job, and a one-off Staging evaluation container uses the `aiad_owner` password. See Amendment 2026-12-04.)*
- `curated` holds views and aggregate tables, not materialized views, because materialized views do not support row-level security. The worker refreshes the aggregate tables after each sync.
- The audit log table is append-only for `aiad_app` (INSERT, SELECT). Only the function `app.purge_audit()` deletes entries older than 12 months.
- The LangGraph checkpointer tables live in a separate schema `agent` (DDL copied from the pinned library into Alembic migration 0024, owned by `aiad_owner`, no `tenant_id` column; the application never calls `setup()`). A policy on the `thread_id` prefix (`<tenant_id>:<user_id>:<session_id>`) gives them row-level security too.

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **Shared tables + RLS (chosen, PRD)** | One schema to migrate; database-enforced isolation; adding a tenant is configuration only (REQ-085) | Every query depends on correct policies; tests must prove isolation |
| Schema per tenant | Strong separation; simple queries | Migrations run per schema; the AI role and curated views multiply; onboarding needs DDL |
| Database per tenant | Strongest isolation; per-tenant backup | Three databases per environment on a 16 GB VM; cross-tenant operations (job queue) get complex |

## Consequences
- The isolation suite (REQ-066) runs in CI against PostgreSQL with synthetic data for three tenants. It queries every `core`, `curated`, `app` and `agent` table and every data endpoint as a user of each tenant, and it checks that a pooled connection without settings returns no rows. A grant test lists the privileges of `aiad_ai` and `aiad_app` (REQ-067, REQ-055). A settings test calls `set_config` as `aiad_ai` and expects "permission denied". A parser test feeds `SET`, `RESET ROLE`, `SET ROLE aiad_app` and two-statement inputs and expects a rejection.
- Exception to REQ-066 (AIAD-128): `aiad_worker` reads and leases `app.job` rows of all tenants (and `app.outbox_event`, architecture 3.2) so one worker pool can dequeue fairly. It gets one policy per command, no `FOR ALL`, no `tenant_id` update, and sets the job's tenant before any data work. `aiad_app` stays tenant-scoped.
- Policies use settings, not database users per person, so connection pooling stays simple.
- pgvector HNSW indexes serve the knowledge index; `tsvector` columns serve full-text search (REQ-022).

## Amendment 2026-12-04: `aiad_app` in the worker, `aiad_owner` in the Staging evaluation container
- **Status:** accepted. Tech Lead decision of 2026-12-04, relayed by the main session. The Tech Lead's merge of this PR records the decision.
- The text above stays as it was decided. This amendment changes the role mapping of the "Database roles" line and the two lines above it (each marked). Grants, policies, role memberships and migrations do not change.
- **Work items.** AIAD-309 (resume handler), AIAD-310 (management evaluation set per tenant on Staging) and AIAD-312 (resume wiring and deploy) are planned work items. PR #206 creates them. Until PR #206 merges, their items and briefs exist only on the branch `docs/AIAD-176-resume-followups`. This amendment refers to them by key only.

**Context.**
- The role line maps `aiad_app` to the API, `aiad_worker` to sync and jobs, and `aiad_owner` to migrations only. Architecture §3.3 already lists two more `aiad_owner` uses: the backup script and the operator CLI.
- Today these containers hold the database passwords (`deploy/compose.yaml`):
  - `db` (long-running): the `aiad_owner`, `aiad_app` and `aiad_worker` passwords. `db-init/01-roles.sh` uses them at initdb to create the roles.
  - `migrate` (one-off, `docker compose run --rm migrate`, started by `deploy/deploy.sh`): the `aiad_owner` password.
  - `api`: the `aiad_app` password. `worker`: the `aiad_worker` password.
- Two new tasks do not fit this mapping:
  1. The approval resume job (ADR-006, Amendment 2026-12-04; handler AIAD-309, wiring AIAD-312). After a widget decision, the worker resumes the paused agent turn. The turn reads the user account, the proposal, the checkpointer tables in `agent` and the curated views through the agent tools. All of these are under RLS with tenant, user and roles. `aiad_worker` has no grants on `agent`, is not a member of `aiad_ai`, and its policies are tenant-only.
  2. The per-tenant management evaluation set on Staging (AIAD-310, REQ-080). Today `aiad eval --set management` (`backend/src/aiad/cli.py`) opens the owner engine for one query only: it reads the live, non-eval tenants from `app.tenant` (`status = 'live' AND NOT is_eval`) across all tenants.

**Decision.**
- (a) **The `worker` service also connects as `aiad_app`**, for the data work of the `agent.resume` job only. The worker still claims, leases, completes and fails jobs as `aiad_worker`, because the claim spans all tenants (exception to REQ-066 above, AIAD-128). The handler opens its own transactions as `aiad_app`. It sets `app.tenant_id` from the job, and `app.user_id` and `app.roles` from the user's `app.user_account` row. It reads the decision from `app.widget_proposal`. It never takes the roles or the decision from the payload, and the payload user ID must match the proposal's user. The agent tools then run `SET LOCAL ROLE aiad_ai` as in the API. The deploy gives the `worker` service `AIAD_APP_DB_PASSWORD` (AIAD-312, `deploy/compose.yaml`).
- (b) **On Staging only, a one-off evaluation container may use the `aiad_owner` password outside migrations.** `deploy/deploy.sh` starts it with `docker compose run --rm` to run the per-tenant management evaluation set (AIAD-310). Limits:
  - Among the application services, only that short-lived container gets `AIAD_OWNER_DB_PASSWORD`. It ends when the run ends.
  - The application services `api`, `worker` and `web` never hold the owner password.
  - The existing holders do not change: `db` (initdb, `db-init/01-roles.sh`) and the one-off `migrate` service.
  - No other use: not on Dev, not on Production, and not for other commands in that container.

**Reasons.**
- (a) RLS stays the isolation control for the resume. With `aiad_app`, the resume has exactly the rights of the user's chat turn in the API, under the same policies. The alternatives are worse: new grants on `agent` and `app` and an `aiad_ai` membership for `aiad_worker` widen a cross-tenant role; a resume in the API process is not durable (a restart loses it) and has no retry. The worker job queue (ADR-007) gives durability, an attempt cap and backoff.
- (b) The current CLI needs the owner engine for its tenant list query. A one-off container keeps the BYPASSRLS password out of every long-running application service. Staging is the only environment where REQ-080 requires the per-tenant management set.

**Alternative considered for (b): no owner password for the evaluation.** The CLI reads the tenant list through `app.worker_tenants()` (SECURITY DEFINER, EXECUTE granted to `aiad_worker`, migration 0010). For each tenant, it then reads `status` and `is_eval` through `aiad_app` with that tenant's context. This needs no new grant, only a CLI change in AIAD-310. It follows least privilege more closely than (b), because no container outside `db` and `migrate` holds the owner password. The Tech Lead chose (b). The Tech Lead can still choose this alternative before AIAD-310 starts; then (b) does not apply.

**Limits.**
- (a) The `worker` uses `aiad_app` only for the `agent.resume` job. Sync, outbox, retention and every other job stay on `aiad_worker`.
- (b) Outside migrations, the backup script and the operator CLI, the owner password is used only in the one-off Staging evaluation container, and only for the management evaluation set.
- No new grant, policy, role membership or BYPASSRLS role.

**Risks.**
- Wider credential spread. Today the `api` and `db` hold the `aiad_app` password; now the `worker` also holds it. A compromised worker can act as any user of any tenant through `aiad_app` (it already can write `raw`, `core` and `curated` of all tenants through `aiad_worker`).
- The owner password (BYPASSRLS, DDL) reaches one more container on Staging: the one-off evaluation container. `deploy/deploy.sh` already passes it to the one-off `migrate` container, so the deploy environment does not change.
- A code change can use the `aiad_app` engine in the worker for other jobs, or the owner password for other commands, without a new decision.

**Mitigations.**
- (a) The worker builds the `aiad_app` engine only for the `agent.resume` handler (registered in `build_registry`). The handler sets the tenant context in every transaction (`set_config(..., true)`), so a pooled connection keeps no context. It verifies the user's Management role from `app.user_account` before any proposal read or model call. It never writes a widget, a decision or a decision audit row (REQ-067). The isolation suite and the grant tests (REQ-066, REQ-067, REQ-055) do not change and still pass.
- (b) The owner password stays in the app secrets on the VM (ADR-009 applies). `deploy/compose.yaml` gives it to the one-off evaluation service and to no application service.
- (b) **Staging only is enforced in the deploy script.** `deploy/deploy.sh` sets `env_name` from the deploy user (`deploy-dev` or `deploy-staging`). It starts the evaluation service only when `env_name=staging`. `deploy.sh` accepts no other deploy user, so it never runs for Production.
- (b) AIAD-310 adds deploy tests (`deploy/tests/`). One test fails when an application service (`api`, `worker`, `web`) in `deploy/compose.yaml` references `AIAD_OWNER_DB_PASSWORD`. One test proves that `deploy.sh` does not start the evaluation service for `env_name=dev`. The container writes no answer text of real data (`app.eval_run` keeps scores only).
- Both: changes to `deploy/` are always-check paths. A new use of either password needs a new ADR amendment, which is a Tech Lead merge path.

**Consequences.**
- AIAD-312 adds `AIAD_APP_DB_PASSWORD` to the `worker` service and `worker` to the "Used by" column of the `aiad_app` row in architecture §3.3. If (b) applies, AIAD-310 adds the one-off evaluation container to the `aiad_owner` row in §3.3.
- AIAD-312 must not merge before this amendment. AIAD-310 must not merge before this amendment.
