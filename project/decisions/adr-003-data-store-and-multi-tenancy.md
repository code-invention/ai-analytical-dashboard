---
status: accepted   # proposed | accepted | superseded
date: 2026-11-10
amended: 2026-12-04 (the worker also uses aiad_app for the agent resume job; aiad_owner stays migrations-only)
---
# ADR-003: PostgreSQL 16 + pgvector with row-level security for multi-tenancy

## Context
AIAD stores data of three tenants (Code Invention, EW-Tec, futurebrains). The database must enforce tenant isolation for every query, including AI queries (PRD 4.10, section 5). PRD section 7 fixes PostgreSQL 16 + pgvector with the schemas `raw`, `core`, `curated` and `app`. Data volumes are small (estimate: under 5 GB per environment). Requirements served: REQ-016, REQ-019, REQ-021, REQ-022, REQ-053, REQ-054, REQ-055, REQ-066, REQ-067, REQ-077, REQ-082.

## Decision
- One PostgreSQL 16 database per environment with pgvector. Shared tables with a non-null `tenant_id` on every table in `raw`, `core`, `curated` and `app`.
- Every table has `ENABLE` and `FORCE ROW LEVEL SECURITY`. Policies compare `tenant_id` with `current_setting('app.tenant_id', true)`. Business tables also require `'management' = ANY(app.roles)`; the inactive roles (employee, team lead, client) have designed policies on `app.person_id`, `app.team_ids` and `app.client_ids`.
- The API and the worker open each transaction with `set_config('app.tenant_id', …, true)`, `app.user_id` and `app.roles` (the parameterised form of `SET LOCAL`). The settings end with the transaction, so a pooled connection keeps no tenant context. The worker job wrapper sets `app.tenant_id` from the job and `app.roles = 'worker'`. The write policies on the `raw`, `core` and `curated` aggregate tables apply `TO aiad_worker` with a tenant match only. *(Changed on 2026-12-04: the agent resume job in the worker connects as `aiad_app` and sets the user ID and the user's roles from `app.user_account`, not `app.roles = 'worker'`. See Amendment 2026-12-04.)*
- For an AI tool call, the API sets the settings as `aiad_app` and then runs `SET LOCAL ROLE aiad_ai` in the same transaction. The API executes the model SQL as exactly one statement (psycopg extended protocol), and the sqlglot check accepts only one SELECT (it rejects `SET`, `RESET`, `SET ROLE`, other statement types and multiple statements). These two controls block `SET app.*`, `RESET ROLE` and `SET ROLE aiad_app`. A migration revokes EXECUTE on `pg_catalog.set_config(text,text,boolean)` from PUBLIC and grants it only to `aiad_app`, `aiad_worker` and `aiad_owner` (migrations and the backup script, because `pg_dump` calls `set_config`). The revoke blocks the remaining path: a `set_config` call inside a SELECT. *(Changed on 2026-12-04: the agent resume job in the worker runs the same tool calls with the same controls, as `aiad_app` and then `SET LOCAL ROLE aiad_ai`. See Amendment 2026-12-04.)*
- Database roles: `aiad_owner` (migrations only, owns the objects), `aiad_app` (API), `aiad_worker` (sync and jobs), `aiad_ai` (SELECT on `curated` views only), `aiad_curated_owner` (owns the curated views; no BYPASSRLS). No application role is superuser or has BYPASSRLS. *(Changed on 2026-12-04: the `worker` service also uses `aiad_app` for the agent resume job. See Amendment 2026-12-04.)*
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

## Amendment 2026-12-04: `aiad_app` in the worker for the agent resume job
- **Status:** accepted. Tech Lead decision relayed by the main session, 2026-12-04. The Tech Lead's merge of this PR records the decision.
- The text above stays as it was decided. This amendment changes the `aiad_app` mapping of the "Database roles" line and the two lines above it (each marked). The `aiad_owner` mapping does not change. Grants, policies, role memberships and migrations do not change.
- **Work items.** PR #206 created AIAD-309 (resume handler), AIAD-310 (management evaluation set per tenant on Staging) and AIAD-312 (resume wiring and deploy). The briefs of AIAD-309 and AIAD-312 are withdrawn. New briefs follow this amendment and ADR-006, Amendment 2026-12-04.

**Context.**
- The role line maps `aiad_app` to the API, `aiad_worker` to sync and jobs, and `aiad_owner` to migrations only. Architecture §3.3 already lists two more `aiad_owner` uses: the backup script and the operator CLI.
- Today these containers hold the database passwords (`deploy/compose.yaml`):
  - `db` (long-running): the `aiad_owner`, `aiad_app` and `aiad_worker` passwords. `db-init/01-roles.sh` uses them at initdb to create the roles.
  - `migrate` (one-off, `docker compose run --rm migrate`, started by `deploy/deploy.sh`): the `aiad_owner` password.
  - `api`: the `aiad_app` password and `SESSION_SECRET`. `worker`: the `aiad_worker` password.
- The worker loads the same `Settings` class as the API (`backend/src/aiad/config.py`). Outside `AIAD_ENV=dev`, its validation requires `AIAD_APP_DB_PASSWORD` and `SESSION_SECRET` in every process.
- The approval resume job does not fit the role mapping (ADR-006, Amendment 2026-12-04; handler AIAD-309, wiring AIAD-312). After a widget decision, the worker resumes the paused agent turn. The turn reads the user account, the proposal, the checkpointer tables in `agent` and the curated views through the agent tools. All of these are under RLS with tenant, user and roles. `aiad_worker` has no grants on `agent`, is not a member of `aiad_ai`, and its policies are tenant-only.

**Decision.**
- **The `worker` service also connects as `aiad_app`**, for the data work of the `agent.resume` job only. The worker still claims, leases, completes and fails jobs as `aiad_worker`, because the claim spans all tenants (exception to REQ-066 above, AIAD-128). The handler opens its own transactions as `aiad_app`. It sets `app.tenant_id` from the job, and `app.user_id` and `app.roles` from the user's `app.user_account` row. It reads the decision from `app.widget_proposal`. It never takes the roles or the decision from the payload, and the payload user ID must match the proposal's user. The agent tools then run `SET LOCAL ROLE aiad_ai` as in the API. The deploy gives the `worker` service `AIAD_APP_DB_PASSWORD` (AIAD-312, `deploy/compose.yaml`).
- **Only a process that signs or reads session cookies requires `SESSION_SECRET`.** The `api` signs and reads them, so it requires the secret. The `worker` and the CLI processes (the evaluation run included) sign and read no session cookie, so they do not require it and do not get it. AIAD-312 changes the `Settings` validation to this per-process rule: outside dev, the `api` process still refuses to start without `SESSION_SECRET`; the `worker` and CLI processes do not require it.
- **`aiad_owner` stays migrations-only**, plus the existing uses in architecture §3.3 (the backup script and the operator CLI). No application service (`api`, `worker`, `web`) and no evaluation container gets the owner password. The existing holders `db` (initdb) and the one-off `migrate` service do not change.

**Reasons.**
- RLS stays the isolation control for the resume. With `aiad_app`, the resume has exactly the rights of the user's chat turn in the API, under the same policies.
- The worker job queue (ADR-007) gives durability, an attempt cap and backoff.
- A secret that a process does not use must not be in that process. The session secret lets its holder forge a login session for any user.

**Alternatives considered for the resume.**
| Option | Pros | Cons |
| --- | --- | --- |
| **The worker uses `aiad_app` for the `agent.resume` job only (chosen)** | Same rights and the same RLS policies as the user's chat turn in the API; no new grant, role or migration | One more holder of the `aiad_app` password; the worker process must build a second engine |
| Widen `aiad_worker`: grants on `agent` and `app.widget_proposal`, membership in `aiad_ai` | One engine and one password in the worker | Widens a role that already reads and leases jobs of all tenants; new grants and policies need a migration and new isolation tests |
| Keep the resume in the API process | No password change | Not durable: a restart loses the resume; no attempt cap or backoff (ADR-006, Amendment 2026-12-04) |

**Option considered and dropped for the evaluation tenant list (AIAD-310).**
| Option | Pros | Cons |
| --- | --- | --- |
| **`app.worker_tenants()` (SECURITY DEFINER, EXECUTE granted to `aiad_worker`, migration 0010), then a per-tenant read of `status` and `is_eval` as `aiad_app` under RLS (chosen; AIAD-310 changes the CLI, item updated in PR #208)** | No new grant; no owner password outside migrations; least privilege | A CLI change |
| The `aiad_owner` password (BYPASSRLS) in a one-off `docker compose run --rm` evaluation container on Staging | No CLI change: the CLI already read the tenant list with the owner engine | One more holder of a BYPASSRLS and DDL password. The Tech Lead dropped it for least privilege (Tech Lead decision relayed by the main session, 2026-12-04) |

**Limits.**
- The `worker` uses `aiad_app` only for the `agent.resume` job. Sync, outbox, retention and every other job stay on `aiad_worker`.
- Only the `api` holds `SESSION_SECRET`. The `worker` and every CLI or evaluation container hold no `SESSION_SECRET`.
- No new grant, policy, role membership or BYPASSRLS role.

**Risks.**
- Wider credential spread. Today the `api` and `db` hold the `aiad_app` password; now the `worker` also holds it. A compromised worker can act as any user of any tenant through `aiad_app` (it already can write `raw`, `core` and `curated` of all tenants through `aiad_worker`).
- The one-off Staging evaluation container (AIAD-310) is another short-lived holder of the `aiad_app` password: it reads `status` and `is_eval` per tenant and runs the agent tools as `aiad_app`. It ends when the run ends.
- A code change can give the `aiad_app` engine in the worker to other jobs without a new decision.

**Mitigations.**
- **Technical control (acceptance check of AIAD-309 and AIAD-312).** `build_registry` gives the `aiad_app` engine to the `agent.resume` handler only. A test builds the registry and asserts that no other handler receives the `aiad_app` engine.
- The handler sets the tenant context in every transaction (`set_config(..., true)`), so a pooled connection keeps no context. It verifies the user's Management role from `app.user_account` before any proposal read or model call. It never writes a widget, a decision or a decision audit row (REQ-067). The isolation suite and the grant tests (REQ-066, REQ-067, REQ-055) do not change and still pass.
- Secondary, procedural only: the code reviewer examines a change to `deploy/` (an always-check path) with extra care. Since ADR-014, Amendment 2026-12-03 (AIAD-306), this does not hold the merge.

**Consequences.**
- AIAD-312 adds `AIAD_APP_DB_PASSWORD` to the `worker` service in `deploy/compose.yaml`, and no `SESSION_SECRET`.
- Acceptance checks of AIAD-312:
  - The registry test above passes.
  - Given `AIAD_ENV=staging` and no `SESSION_SECRET`, when the `worker` process loads its settings, then it starts. When the `api` process loads its settings, then it refuses to start.
  - A test of `deploy/compose.yaml` asserts that the `worker` service has no `SESSION_SECRET`.
  - A REQ-081 check for resumed turns (ADR-006, Amendment 2026-12-04, Limits).
- Architecture follow-ups for AIAD-312:
  - §1.2 (container diagram): the `worker` also runs the agent resume.
  - §2 ("Agent (inside `api`)" row and `worker` row): the agent also runs in the `worker` for the resume job.
  - §3.3: `worker` in the "Used by" column of the `aiad_app` row.
  - §6: the fair-share note (the limiter runs in the `api` process; resumed turns run in the `worker`).
- AIAD-312 must not merge before this amendment.
- AIAD-310 needs no ADR exception. The `aiad_owner` row in architecture §3.3 does not change.
- The AIAD-310 brief must not give the evaluation container `SESSION_SECRET`, because the per-process `Settings` rule of AIAD-312 also covers the CLI. The planner fixes the AIAD-310 item later.
