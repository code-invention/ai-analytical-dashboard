---
status: accepted   # proposed | accepted | superseded
date: 2026-11-10
---
# ADR-007: Connector contract, Postgres job queue with fair lanes, and the outbox

## Context
PRD 4.1, 4.2, section 6 and Appendix A fix a worker container with APScheduler, webhook jobs in a Postgres table, a Postgres-backed queue with an outbox in v1, and dlt for the raw layer (marked "proposed"). Connectors must respect rate limits per tenant and source, run backfills on a low-priority lane, rotate between tenants and store only allowlisted fields. Requirements served: REQ-001 to REQ-015, REQ-044, REQ-045, REQ-058, REQ-063, REQ-075, REQ-077, REQ-085. Open question: OQ-14.

## Decision
- **Connector contract** (Python protocol): `describe()` (entities, stored fields allowlist), `test_connection()`, `backfill(cursor)`, `incremental(cursor)`, `reconcile()`, `live_lookup(kind, ref)`. The core runs scheduling, cursors, sync run logs, rate budgets and retries; connectors only fetch and map.
- **Raw layer without dlt in v1.** Connectors write allowlisted payloads to `raw.record` (tenant, source, entity, source ID, payload JSONB, hash, synced_at) through one function that drops every field outside the allowlist. dlt stays a later option.
- **Queue:** table `app.job` (tenant, lane `high|low`, kind, payload, dedupe key, run_after, attempts, lease). Workers dequeue with `FOR UPDATE SKIP LOCKED`: high lane first, then the tenant with the oldest `last_served_at` within the lane. One of the worker slots serves only the high lane, so a backfill never blocks an incremental sync. Retries use exponential backoff; idempotent upserts keyed by (tenant, source, entity, source ID).
- **APScheduler** only enqueues jobs (hourly incremental per connector, reconciliation at 02:00 Europe/Berlin, daily audit purge). Jobs survive restarts because they live in the queue.
- **Outbox:** `publish()` writes the standard event envelope (Appendix A.1) to `app.outbox_event` in the same transaction as the data change. A dispatcher turns events into follow-up jobs (index update, curated refresh, link suggestions).
- **Rate budgets:** per (tenant, source): read remaining-request headers, back off on HTTP 429 with `Retry-After`, keep a reserve. AIAD uses at most 50% of the remaining quota per window; backfills run outside 08:00–18:00 Europe/Berlin when possible (OQ-14).
- **Webhooks (Could):** verify signature, write a job, fetch the current record; polling stays as backup.

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **Own Postgres queue + connector contract (chosen)** | No extra service; transactional with data; fair-lane logic is ~200 lines | Throughput limit (fine below ~100 events/s, PRD A.1) |
| dlt for the raw layer | Ready REST sources, incremental state, schema handling | Schema evolution adds columns for any new payload field (risk for the never-store list, REQ-077); own tables without `tenant_id` and RLS; another abstraction for one developer |
| Celery/RQ with Redis, or Kafka-compatible broker | Mature task features | Extra service and memory on a 16 GB VM; no transaction with Postgres; PRD defers a broker to the product phase |

## Consequences
- The transport behind `publish()` can change to a broker later without connector changes (PRD A.1).
- One worker container (one APScheduler instance). Scaling to more workers needs only more queue consumers, not scheduler changes.
- A synthetic-data test proves that never-store fields never reach `raw` or `core` (REQ-077).
