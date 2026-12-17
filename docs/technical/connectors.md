# Connectors

This page describes every source connector of AIAD on development, including AIAD-211 (migration 0056) and AIAD-227 (migration 0057).

- **Design:** `docs/architecture.md`, sections 5, 5.0, 5.1 and 5.2. ADR-007 holds the queue design. ADR-009 holds the credential design.
- **Code:** `backend/src/aiad/connectors/` (one folder per source) and `backend/src/aiad/sync/` (the shared core).
- **Hosts and regions:** `docs/architecture.md`, section 17.

## 1. Built connectors

| Source (name in the app) | Code | Access stored | Read scope | Host allow-list |
| --- | --- | --- | --- | --- |
| MOCO (`moco`) | `connectors/moco/` | API key (`secret`); base URL | Areas set per tenant. On by default: users, absences, time entries. Off by default: employments, clients, projects, invoices, planned billing, cost rates. | `*.mocoapp.com` |
| Jira (`jira`) | `connectors/jira/` | Email (`account`); API token (`secret`); base URL | Selected projects only. The TAL project is never read. Sprints, issues, status changes. Worklogs are never stored. | `*.atlassian.net` |
| TeamOS, Notion (`notion`) | `connectors/teamos/` | Integration token (`secret`), or OAuth (AIAD-384) | Projects database; optional clients database; shared pages. Excluded pages are skipped. | `api.notion.com` |
| HubSpot (`hubspot`) | `connectors/hubspot/` | Private app token (`secret`) | Owners, companies and deals. On development the records stay in `raw.record`; the core mapping is not built. Contact details are never stored. | `api.hubapi.com` |

The host allow-list is in `backend/src/aiad/sync/http.py`. A base URL that does not match its allow-list fails before any request.

**Not built on development:**

- Claude usage connector (REQ-044) and GitHub activity connector (REQ-045), both Could.
- Webhooks (REQ-014, Could). No webhook route exists.
- Jira and HubSpot OAuth (REQ-097), Asana (REQ-098, REQ-099) and the MOCO guided key step (REQ-100): planned on 2026-12-17, not built (`docs/architecture.md` §5.3 and §5.4, `docs/plan.md`).
- For Notion OAuth: the refresh in the connection test and in the live lookup, the refresh before the token expires, and token revocation (architecture, section 5.2; ADR-009 item 8).

## 2. Connector contract

The contract is the `Connector` protocol in `backend/src/aiad/sync/contract.py`.

| Method | Purpose |
| --- | --- |
| `describe()` | Entities and the allowlist of stored fields. |
| `check_access()` | One smallest read per entity type. Returns a failure class. |
| `backfill(cursor)` | Pages through 24 months. Saves a checkpoint after each page. |
| `incremental(cursor, since)` | Reads changes since the first start of the run chain that led to the last successful run, minus 10 minutes. |
| `reconcile()` | Compares source IDs with stored IDs. Returns IDs to delete. |
| `live_lookup(kind, ref)` | Reads one item for the agent. Stores nothing. |

The source client (`backend/src/aiad/sync/http.py`) allows GET, plus POST only on the read-only search paths that each connector lists in its `POST_ALLOWLIST`:

- TeamOS (Notion): `POST /v1/search`.
- HubSpot: `POST /crm/v3/objects/companies/search` and `POST /crm/v3/objects/deals/search`.
- MOCO and Jira: GET only.

Any other method or path raises `ForbiddenMethodError` before the request is sent. A test records every request and fails on any other write.

## 3. MOCO entities

The MOCO connector reads these entities, in this run order:

`user`, `customer`, `project`, `employment`, `absence`, `time_entry`, `invoice`, `planned_billing`, `cost_rate`.

Each entity belongs to an area. The areas are in `backend/src/aiad/connectors/moco/areas.py`:

| Area | Entities |
| --- | --- |
| `users` | `user` |
| `absences` | `absence` |
| `time_entries` | `time_entry` |
| `employments` | `employment` |
| `clients` | `customer` |
| `projects` | `project`, `task`, `budget` |
| `invoices` | `invoice` |
| `planned_billing` | `planned_billing` |
| `cost_rates` | `cost_rate` |

Rules (architecture, section 5.1):

- An unknown area name, or a value that is not `true` or `false`, stops the run before any request.
- An off area sends no request and stores nothing.
- Switching an area off deletes nothing.
- The CLI `aiad moco-areas set` changes the areas. The Admin API does not expose them.

## 4. Stored configuration

The config of each source is in `app.connector.config`. The keys are top-level (architecture, section 5.0):

| Source | Keys |
| --- | --- |
| All | `paused` (set by the pause and resume endpoints). `enabled` is not a key. It is the `enabled` column of `app.connector`. |
| MOCO | `baseUrl`; `areas` (CLI only) |
| Jira | `baseUrl`; `projects` (list of project keys, never TAL); `sprintField` (default `customfield_10020`) |
| TeamOS | `projectsDatabaseId` (required for a sync); `clientsDatabaseId` (optional); `clientProperty` (default `Client`) |

The credentials are stored encrypted in `app.connector_credential` (AES-256-GCM, key from `CREDENTIALS_ENCRYPTION_KEY`).

## 5. Access test

`POST /api/admin/connectors/{source}/connect` and `POST /api/admin/connectors/{source}/test` run the access test. The test returns one of these failure classes:

`access_rejected`, `permission_missing`, `address_not_found`, `rate_limited`, `unreachable`, `timeout`, `not_a_database` (TeamOS) and `access_ended` (TeamOS OAuth).

The plain-language messages are in `backend/src/aiad/admin/access_messages.py`. A message holds no secret, no source ID and no stack trace. The total time limit of the test is 20 seconds.

## 6. Schedules and limits

| Setting | Default | Effect |
| --- | --- | --- |
| `SYNC_POLL_INTERVAL_MINUTES` | 60 | Incremental runs for each connector. |
| Reconcile | 02:00 Europe/Berlin | Fixed in `backend/src/aiad/sync/scheduler.py`. |
| `RECONCILE_MAX_DELETE_PERCENT` | 20 | A reconcile that would delete more than this share of an entity stops. |
| `BACKFILL_QUIET_HOURS` | 08:00-18:00 | A backfill waits for the end of this window when it can. |
| `SOURCE_QUOTA_SHARE` | 0.5 | AIAD uses at most this share of the remaining quota of a source. |
| `WORKER_CONCURRENCY` | 3 (minimum 2) | Worker slots. One slot serves the high lane only. |

Queue lanes: `high` for incremental, reconcile and index update jobs. `low` for backfill and re-embed jobs. The dequeue order is in `backend/src/aiad/sync/queue.py` and ADR-007.

Rate budget for MOCO: at most 60 of 120 requests in two minutes (architecture, section 5).

A failed sync run sends one alert per connector per hour by email to IT Operations. The alert holds the tenant, the source and the error class only. See `ALERT_EMAIL_TO`, `ALERT_EMAIL_FROM` and the `SMTP_*` settings.

Every change of access, selection, pause state and first import writes one `admin_change` row to `app.audit_event`. The row holds the action and the source only.

## 7. Data flow after a sync

1. The connector writes allowlisted fields to `raw.record`.
2. The core mapping writes the canonical rows in `core` (MOCO, Jira, TeamOS). HubSpot stops at `raw.record` on development.
3. The worker refreshes the curated aggregates (`aggregate.refresh`).
4. The worker indexes changed TeamOS pages (`index.update`). See `knowledge-index.md`.

## 8. Live lookups (agent tools)

The agent tool `live_lookup_<source>` reads one item from a source on demand. It stores nothing.

| Source | Reads on demand |
| --- | --- |
| MOCO | Time entry descriptions and contact details. |
| Jira | Comments, attachments, full history, linked issues. |
| TeamOS | Latest page version. Excluded pages return nothing. |
| HubSpot | Contacts, notes, emails and activity history. |

TAL and excluded pages return nothing (REQ-039, REQ-057).

## 9. Environment variables used by connectors

The api and the worker read `CREDENTIALS_ENCRYPTION_KEY` (S), `NOTION_OAUTH_CLIENT_ID`, `NOTION_OAUTH_CLIENT_SECRET` (S) and `NOTION_OAUTH_REDIRECT_URI`. The worker reads `SYNC_POLL_INTERVAL_MINUTES`, `BACKFILL_QUIET_HOURS`, `SOURCE_QUOTA_SHARE`, `WORKER_CONCURRENCY`, `RECONCILE_MAX_DELETE_PERCENT`, the `SMTP_*` settings (password is S) and `ALERT_EMAIL_TO` and `ALERT_EMAIL_FROM`. Values and defaults: `docs/architecture.md`, section 12.

## 10. Open points

- The HubSpot core mapping is not built. `core.company` and `core.deal` stay empty on development.
- `SCHEDULER_TIMEZONE` and `RECONCILE_CRON` are passed by `deploy/compose.yaml`. No code reads them. The reconcile time is fixed in code.
