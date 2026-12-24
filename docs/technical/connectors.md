# Connectors

This page describes every source connector of AIAD on development, including AIAD-211 (migration 0056), AIAD-227 (migration 0057), and Asana and the sign-in connections of 2026-12-17 (migrations 0062 and 0063).

- **Design:** `docs/architecture.md`, sections 5 and 5.0 to 5.4. ADR-007 holds the queue design. ADR-009 holds the credential design and, in its Amendment 2026-12-17, the sign-in design.
- **Code:** `backend/src/aiad/connectors/` (one folder per source) and `backend/src/aiad/sync/` (the shared core).
- **Hosts and regions:** `docs/architecture.md`, section 17.

## 1. Built connectors

| Source (name in the app) | Code | Access stored | Read scope | Host allow-list |
| --- | --- | --- | --- | --- |
| MOCO (`moco`) | `connectors/moco/` | API key (`secret`); base URL | Areas set per tenant. On by default: users, absences, time entries. Off by default: employments, clients, projects, invoices, planned billing, cost rates. | `*.mocoapp.com` |
| Jira (`jira`) | `connectors/jira/` | Email (`account`); API token (`secret`); base URL. Or a sign-in (section 7; closed) | Selected projects only. The TAL project is never read. Sprints, issues, status changes. Worklogs are never stored. | `*.atlassian.net` |
| TeamOS, Notion (`notion`) | `connectors/teamos/` | Integration token (`secret`), or a sign-in (section 7; open) | Projects database; optional clients database; shared pages. Excluded pages are skipped. | `api.notion.com` |
| HubSpot (`hubspot`) | `connectors/hubspot/` | Private app token (`secret`), or a sign-in (section 7; closed) | Owners, companies and deals, in `raw.record` and in `core` (`core.company`, `core.deal`, `core.person_identity`, and `core.person` for new owners and for persons that only one HubSpot owner stands for; AIAD-289). The stages of the deal pipelines (names and display order), in `raw.record`; the name of the stage goes to `core.deal` (AIAD-530). Contact details are never stored. | `api.hubapi.com` |
| Asana (`asana`) | `connectors/asana/` | Personal access token (`secret`), or a sign-in (section 7) | The selected projects of one workspace and their tasks. The task name, the description, the comments and the custom fields are never stored. No user is read. | `app.asana.com` |

The host allow-list is in `backend/src/aiad/sync/http.py`. A base URL that does not match its allow-list fails before any request. A Jira sign-in access calls the Atlassian gateway `https://api.atlassian.com/ex/jira/<cloudId>` (section 7). The gateway is not in the allow-list, so an Admin cannot enter it as a base URL.

**Not built on development:**

- Claude usage connector (REQ-044) and GitHub activity connector (REQ-045), both Could.
- Webhooks (REQ-014, Could). The route is built and off by default (`WEBHOOKS_ENABLED`).
- Asana people in `core` and an Asana live lookup (decision D1, architecture section 5.3). Asana tasks are in `core.work_item` since AIAD-532, and the task metrics read them through `curated.v_work_item` since AIAD-533.

**Built, and closed until a check with the registered app:** the sign-in for Jira and HubSpot (section 7).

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
- MOCO, Jira and Asana: GET only.

HubSpot stage names: each run reads `GET /crm/v3/pipelines/deals` in full, before the owners. The access test does not read this path, because the sync works without it. If HubSpot answers 403 (the access does not cover the pipelines), the worker logs `hubspot_pipelines_refused`, the run goes on, and the deals keep the stage ID. Any other error fails the run. After a 403, the nightly reconcile leaves `pipeline_stage` out of its list, so it does not take the stored stages as deleted and the delete guard does not stop the run. If HubSpot lists the stages and a whole pipeline is gone, the delete guard can stop the HubSpot reconcile until an Admin confirms, as for every other entity.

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

## 4. Asana entities

The Asana connector reads two entities (architecture, section 5.3). Each request names its fields with `opt_fields`, so Asana returns no other field.

| Entity | Stored fields | Goes to |
| --- | --- | --- |
| `project` | ID, name, archived flag, start date, due date, created and modified time | `raw.record` and `core.project` (`source = 'asana'`) |
| `task` | ID, the IDs of its selected projects, subtype, completed flag, completed time, created and modified time, due date (no section name since AIAD-527, no assignee since AIAD-540) | `raw.record`, and `core.work_item` with one row in `core.work_item_project` for each selected project (subtype, completed flag and time, created time and due date only; AIAD-532) |

Rules:

- A tenant has one Asana workspace. The Admin selects the projects in step 3 of the connect dialog.
- A task in two selected projects is one record. The record lists only the selected projects.
- When the Admin deselects a project, or Asana deletes it, the reconcile removes that project from each stored task that stays in another selected project: the project ID and the section name of that project leave the record (AIAD-514), and the link of the work item to that project leaves `core.work_item_project`. The reconcile does not do this when its delete guard stops the run.
- A backfill reads, for each selected project, the open tasks and the tasks that were completed in the last 24 months. An incremental run reads the project again and then the tasks that changed.
- A project that Asana deleted (answer 404) is skipped, and the reconcile removes it with its tasks. An answer 403 fails the run, and nothing is removed.
- A sync run fails when Asana returns none of the selected projects.
- The access test reads the workspaces, then one project and one task. It calls no user endpoint.

## 5. Stored configuration

The config of each source is in `app.connector.config`. The keys are top-level (architecture, section 5.0):

| Source | Keys |
| --- | --- |
| All | `paused` (set by the pause and resume endpoints). `enabled` is not a key. It is the `enabled` column of `app.connector`. |
| MOCO | `baseUrl`; `areas` (CLI only) |
| Jira | `baseUrl`; `projects` (list of project keys, never TAL); `sprintField` (default `customfield_10020`); `cloudId` (sign-in access only; the server writes it from the list of sites) |
| TeamOS (shown as "Notion") | `projectsDatabaseId` (required for a sync); `moreProjectsDatabaseIds` (optional, up to 19); `clientKeyDatabaseId` (the server writes it when the first projects database changes); `clientsDatabaseId` (optional); `clientProperty` (default `Client`). A projects database that is added after the first import queues a backfill, because an incremental run does not read its older rows |
| Asana | `workspaceGid` (string of digits); `projects` (list of Asana project IDs, strings of digits). A sync needs both. One `PUT` sends both: the server refuses a new workspace without its projects. |

The credentials are stored encrypted in `app.connector_credential` (AES-256-GCM, key from `CREDENTIALS_ENCRYPTION_KEY`). The column `kind` is `api_key` or `oauth`. A sign-in access stores the access token, the refresh token and the expiry time. For Notion it also stores the ID of the Notion bot. AIAD stores no name and no email of the person who signed in.

## 6. Access test

`POST /api/admin/connectors/{source}/connect` and `POST /api/admin/connectors/{source}/test` run the access test. The test returns one of these failure classes:

`access_rejected`, `permission_missing`, `address_not_found`, `rate_limited`, `unreachable`, `timeout`, `not_a_database` (TeamOS) and `access_ended` (a sign-in access that the provider ended).

The plain-language messages are in `backend/src/aiad/admin/access_messages.py`. A message holds no secret, no source ID and no stack trace. The total time limit of the test is 20 seconds.

## 7. Sign-in connections (OAuth)

One shared module serves each provider (architecture, section 5.4; ADR-009 Amendment 2026-12-17).

| File | Holds |
| --- | --- |
| `sync/oauth_providers.py` | The provider table: one entry for Notion, Asana, Jira and HubSpot with the URLs, the scopes, the PKCE flag, the revoke call and the token that it takes (Notion: access token, Asana: refresh token), and the flag `enabled`. No other file of the OAuth module has a provider fact. |
| `sync/oauth_tokens.py` | The code exchange, the refresh and the one function that gives the access token to each caller. |
| `sync/oauth_revoke.py` | The revoke call on "Remove access" and after a replacement, and the warning texts. |
| `admin/oauth.py` | `GET /api/admin/connectors/{source}/oauth/start` and `.../oauth/callback`. |

**Build status (2026-12-17).** The Notion and Asana sign-ins are open when the environment has their settings. The Asana values marked (C) are not confirmed yet: AIAD-503 checks them with the registered app on Dev, and the flag goes back to `False` if the check fails. The entries of Jira and HubSpot have `enabled = False`. Their routes answer 404, and `oauthAvailable` in the connectors overview is false. The Tech Lead registered the apps at Asana (AIAD-502) and Atlassian (AIAD-506) on 2026-12-17; the HubSpot app is not registered (AIAD-504). The provider task then checks the values marked (C) with the registered app and sets `enabled = True` (AIAD-505, AIAD-507). Until then, the tests use a fake provider.

Rules:

- A sign-in is available for a source when its provider is enabled and the environment has the three settings of the provider (section 11).
- The `state` value is single-use, lasts 10 minutes and works only on the callback of its own source (`app.oauth_state`, hashed). Asana also uses PKCE; the code verifier is stored sealed in the same row (migration 0063).
- AIAD asks for read scopes only. Asana: `workspaces:read`, `projects:read`, `tasks:read`. HubSpot: `oauth`, `crm.objects.owners.read`, `crm.objects.companies.read`, `crm.objects.deals.read`. Jira: `read:jira-work`, `read:jira-user`, `read:board-scope:jira-software`, `read:sprint:jira-software`, `read:project:jira`, `offline_access`.
- Each caller refreshes: the worker, the access test, the lists in the dialog and the agent lookup. The module refreshes when the token expires in less than 5 minutes, and one time after a 401. A provider that refuses the refresh ends the access: the run stores `SourceAccessEnded`, and the card shows "The <provider> access ended. Connect <source> again."
- A refresh stores the new token set through `app.store_refreshed_token` (allow-list of sources in migration 0062).
- Revocation: "Remove access" and a replacement call the revoke URL of the provider when the table has one (Notion, Asana). When the call fails, or the table has no call (Jira, HubSpot), the API still removes or replaces the access, and its answer carries a `warning` that tells the Admin where to remove the AIAD connection at the provider. After a sign-in, the redirect carries `revoke=failed` or `revoke=none` for the same purpose.

**Jira.** After the callback, the API reads the sites that the access covers. With one site it stores `cloudId` and `baseUrl`. With more than one, `GET /api/admin/connectors/jira/sites` gives the dialog the ID and the address of each site and the flag `selectionKept`, and `PUT /api/admin/connectors/jira` with `cloudId` stores the choice. The server accepts only an ID from that list. The stored projects and the sprint field belong to one site: a change of the site removes them, and a sign-in that removes them writes the audit row `connector.selection_changed`. Without a `cloudId`, the connector of a sign-in access does not start.

**HubSpot.** The agent tool `live_lookup_hubspot` needs scopes that the sign-in does not ask for. For a tenant with a sign-in access it answers "The source is not available."

**MOCO.** MOCO has no sign-in for other apps. Step 1 of the dialog asks for the account name, builds `<name>.mocoapp.com` and shows three steps to the API key (REQ-100). This is frontend only; the connect call did not change.

## 8. Schedules and limits

| Setting | Default | Effect |
| --- | --- | --- |
| `SYNC_POLL_INTERVAL_MINUTES` | 60 | Incremental runs for each connector. |
| Reconcile | 02:00 Europe/Berlin | Fixed in `backend/src/aiad/sync/scheduler.py`. |
| `RECONCILE_MAX_DELETE_PERCENT` | 20 | A reconcile that would delete more than this share of an entity stops. |
| `BACKFILL_QUIET_HOURS` | 08:00-18:00 | A backfill waits for the end of this window when it can. |
| `SOURCE_QUOTA_SHARE` | 0.5 | AIAD uses at most this share of the remaining quota of a source. |
| `WORKER_CONCURRENCY` | 3 (minimum 2) | Worker slots. One slot serves the high lane only. |

Queue lanes: `high` for incremental, reconcile and index update jobs. `low` for backfill and re-embed jobs. The dequeue order is in `backend/src/aiad/sync/queue.py` and ADR-007.

Rate budget for MOCO: at most 60 of 120 requests in two minutes (architecture, section 5). Asana uses the default budget (60 requests in a minute, half of it used), which is under the Asana limit of 150 requests in a minute for a free workspace.

A failed sync run sends one alert per connector per hour by email to IT Operations. The alert holds the tenant, the source and the error class only. See `ALERT_EMAIL_TO`, `ALERT_EMAIL_FROM` and the `SMTP_*` settings.

Every change of access, selection, pause state and first import writes one `admin_change` row to `app.audit_event`. The row holds the action and the source only.

## 9. Data flow after a sync

1. The connector writes allowlisted fields to `raw.record`.
2. The core mapping writes the canonical rows in `core` (MOCO, Jira, TeamOS, HubSpot, and the projects of Asana). The Asana tasks stop at `raw.record` on development.
3. The worker refreshes the curated aggregates (`aggregate.refresh`).
4. The worker indexes changed TeamOS pages (`index.update`). See `knowledge-index.md`.

## 10. Live lookups (agent tools)

The agent tool `live_lookup_<source>` reads one item from a source on demand. It stores nothing.

| Source | Reads on demand |
| --- | --- |
| MOCO | Time entry descriptions and contact details. |
| Jira | Comments, attachments, full history, linked issues. |
| TeamOS | Latest page version. Excluded pages return nothing. |
| HubSpot | Contacts, notes, emails and activity history. Not available with a sign-in access (section 7). |
| Asana | Nothing. The agent has no Asana lookup tool (decision D1). |

TAL and excluded pages return nothing (REQ-039, REQ-057).

## 11. Environment variables used by connectors

The api and the worker read `CREDENTIALS_ENCRYPTION_KEY` (S), `NOTION_OAUTH_CLIENT_ID`, `NOTION_OAUTH_CLIENT_SECRET` (S) and `NOTION_OAUTH_REDIRECT_URI`. They read the same three settings for each other provider: `ASANA_OAUTH_CLIENT_ID`, `ASANA_OAUTH_CLIENT_SECRET` (S), `ASANA_OAUTH_REDIRECT_URI`, `JIRA_OAUTH_CLIENT_ID`, `JIRA_OAUTH_CLIENT_SECRET` (S), `JIRA_OAUTH_REDIRECT_URI`, `HUBSPOT_OAUTH_CLIENT_ID`, `HUBSPOT_OAUTH_CLIENT_SECRET` (S) and `HUBSPOT_OAUTH_REDIRECT_URI`. The redirect URI is `https://<environment host>/api/admin/connectors/<asana, jira or hubspot>/oauth/callback`. These nine settings are empty until IT Operations adds the values of the registered apps. `deploy/compose.yaml` passes them to both services. The worker reads `SYNC_POLL_INTERVAL_MINUTES`, `BACKFILL_QUIET_HOURS`, `SOURCE_QUOTA_SHARE`, `WORKER_CONCURRENCY`, `RECONCILE_MAX_DELETE_PERCENT`, the `SMTP_*` settings (password is S) and `ALERT_EMAIL_TO` and `ALERT_EMAIL_FROM`. Values and defaults: `docs/architecture.md`, section 12.

## 12. Open points

- The sign-in for Jira and HubSpot is closed until the checks with the registered apps (section 7). The values marked (C) in the provider table are not confirmed.
- The Atlassian app is not shared: only its owner and its contributors can sign in. It is open if AIAD must report the stored Jira account IDs to Atlassian first (`docs/runbook.md`, "Jira: sharing the app").
- No sync ran against a real Asana workspace yet (AIAD-501).
- A person adds the nine setting names to `deploy/.env.example` (a permission rule keeps that file from the agents).
- `SCHEDULER_TIMEZONE` and `RECONCILE_CRON` are passed by `deploy/compose.yaml`. No code reads them. The reconcile time is fixed in code.
