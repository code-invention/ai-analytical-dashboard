---
status: accepted   # proposed | accepted | superseded
date: 2026-11-10
---
# ADR-003: PostgreSQL 16 + pgvector with row-level security for multi-tenancy

## Context
AIAD stores data of three tenants (Code Invention, EW-Tec, futurebrains). The database must enforce tenant isolation for every query, including AI queries (PRD 4.10, section 5). PRD section 7 fixes PostgreSQL 16 + pgvector with the schemas `raw`, `core`, `curated` and `app`. Data volumes are small (estimate: under 5 GB per environment). Requirements served: REQ-016, REQ-019, REQ-021, REQ-022, REQ-053, REQ-054, REQ-055, REQ-066, REQ-067, REQ-077, REQ-082.

## Decision
- One PostgreSQL 16 database per environment with pgvector. Shared tables with a non-null `tenant_id` on every table in `raw`, `core`, `curated` and `app`.
- Every table has `ENABLE` and `FORCE ROW LEVEL SECURITY`. Policies compare `tenant_id` with `current_setting('app.tenant_id', true)`. Business tables also require `'management' = ANY(app.roles)`; the inactive roles (employee, team lead, client) have designed policies on `app.person_id`, `app.team_ids` and `app.client_ids`.
- The API and the worker open each transaction with `set_config('app.tenant_id', …, true)`, `app.user_id` and `app.roles` (the parameterised form of `SET LOCAL`). The settings end with the transaction, so a pooled connection keeps no tenant context. The worker job wrapper sets `app.tenant_id` from the job and `app.roles = 'worker'`. The write policies on the `raw`, `core` and `curated` aggregate tables apply `TO aiad_worker` with a tenant match only.
- For an AI tool call, the API sets the settings as `aiad_app` and then runs `SET LOCAL ROLE aiad_ai` in the same transaction. The API executes the model SQL as exactly one statement (psycopg extended protocol), and the sqlglot check accepts only one SELECT (it rejects `SET`, `RESET`, `SET ROLE`, other statement types and multiple statements). These two controls block `SET app.*`, `RESET ROLE` and `SET ROLE aiad_app`. A migration revokes EXECUTE on `pg_catalog.set_config(text,text,boolean)` from PUBLIC and grants it only to `aiad_app`, `aiad_worker` and `aiad_owner` (migrations and the backup script, because `pg_dump` calls `set_config`). The revoke blocks the remaining path: a `set_config` call inside a SELECT.
- Database roles: `aiad_owner` (migrations only, owns the objects), `aiad_app` (API), `aiad_worker` (sync and jobs), `aiad_ai` (SELECT on `curated` views only), `aiad_curated_owner` (owns the curated views; no BYPASSRLS). No application role is superuser or has BYPASSRLS.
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
