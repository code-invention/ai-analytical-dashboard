# Asana as a data source, and the easiest connection for every source

- **Date:** 2026-12-17
- **Status:** approved by the Tech Lead on 2026-12-17 ("start implementing the attached plan", main session). The decisions of section 11 follow the recommendations (OQ-58 in `docs/open-questions.md`). The specification of package 0 is AIAD-511: REQ-097 to REQ-100 in `docs/requirements.md`, ADR-009 Amendment 2026-12-17, `docs/architecture.md` §5.3 and §5.4, and the tasks AIAD-491 to AIAD-510 with AIAD-468 and AIAD-469 (`docs/plan.md`). Where this document and the specification differ, the specification wins.
- **Asked by:** Tech Lead, 2026-12-16 and 2026-12-17 (direct session, no orchestrator).
- **Related:** REQ-087 to REQ-097, ADR-009 (Amendment 2026-12-07), `docs/technical/connectors.md`.
- **Checked:** a second reader compared this document with the code on 2026-12-17. Section 14 lists what changed.

## 1. Intent

The Tech Lead wants two things.

1. **Asana is a data source in AIAD.** The EW-Tec tenant will probably use Asana. Asana must be an option on the Data sources page and must work in the same way as the other sources. No information about how EW-Tec uses Asana is available now.
2. **Each source connects in the easiest way that is possible.** A non-technical Admin must not create tokens or API keys when the provider gives a better way. Where a key stays necessary, the step must be as easy as possible.

The reason is the same as for the Data sources page (Tech Lead, 2026-12-07): AIAD goes to Admins without technical skills.

## 2. Goals, non-goals and anti-goals

**Goals**

- An Admin connects Asana, Jira, HubSpot and TeamOS with "Connect with <provider>": sign in, approve, done. The Admin types no token and no address.
- Asana has the full flow of a source: card, connect, test, choose what to sync, first import, scheduled sync, reconciliation and "Manage".
- Asana projects go into the shared model (`core`), so an Admin links them to clients on the mapping screens.
- Asana tasks are imported and kept current as records, ready for a later metric.
- MOCO keeps its API key, because MOCO gives no other way. The key step becomes shorter and guided.
- One shared OAuth module serves all providers. The security rules of ADR-009 apply to each provider in the same way.

**Non-goals**

- No mapping of Asana tasks and Asana people into `core`, no Asana dashboard widget, no Asana section in Client 360 and no Asana live lookup for the AI agent. These wait until EW-Tec says how it works in Asana (see 7.6).
- No Asana webhooks. No source has a webhook route today (REQ-014, Could).
- No per-user logins to the sources. One Admin connects a source once for the tenant, as today.
- No Marketplace or App Directory listing at Asana, Atlassian or HubSpot.

**Anti-goals**

- A connection method that puts the tokens of a tenant into a system of a third party.
- A dialog that asks for the password of a source.
- Four copies of the security-critical OAuth code.
- A change in how the Notion connection works for tenants that use it now.
- Asana data that changes the Jira figures of a tenant.

## 3. Findings

### 3.1 What each provider offers

| Source | OAuth for its data API | What Code Invention does once | Limits and catches |
| --- | --- | --- | --- |
| Asana | Yes. Authorization code flow. Read scopes per resource (`projects:read`, `tasks:read`, `workspaces:read`). | Registers one app in the Asana developer console. Distribution "Any workspace". No Asana review. | Access token: 1 hour. An Enterprise admin can block or approve apps. |
| TeamOS (Notion) | Yes. Built (AIAD-384, AIAD-385). | Registers one public integration (ADR-009, item 1). | Open: refresh in the test and in the live lookup (AIAD-468), revocation (AIAD-469). |
| Jira | Yes. OAuth 2.0 (3LO). | Registers one app in the Atlassian developer console and enables sharing. No review is necessary. | The approval page says that Atlassian did not review the app. API calls go to `api.atlassian.com/ex/jira/{cloudId}`. Refresh tokens rotate and end after 90 days without use. |
| HubSpot | Yes. | Creates one app on the HubSpot developer platform. | Private distribution: 10 allow-listed accounts. Marketplace type before a listing: 25 accounts and a warning that the user must accept. Access token: 30 minutes. The user must be a super admin or have "HubSpot Marketplace access". |
| MOCO | No. The REST API accepts API keys only. | Nothing. | See 3.2 for the MOCO MCP server. |

An OAuth connection is also safer than a key. An Asana personal access token and a Jira API token have all the rights of their user. An OAuth connection has only the read scopes that AIAD asks for.

### 3.2 MCP is not a connection method for AIAD

- An MCP server is a tool interface for AI assistants. The sign-in behind it is the same OAuth sign-in. It is not a simpler one.
- AIAD imports 24 months of data, then reads the changes each hour, then reconciles each night. MCP tools have no bulk contract and no "changes since" contract. Asana says that its tool set "may evolve over time".
- Asana: an MCP app needs the same registration as a normal app. A token of an MCP app does not work on the Asana REST API.
- MOCO: the MCP server is in beta. An account setting must be on first. The published tool list has no tool for absences, and absences are one of the three MOCO areas that AIAD imports. MOCO also tells users to put no relay service between the AI tool and MOCO.
- Atlassian: MCP calls use Rovo credits and have their own limits.

MCP can be useful later for the live lookups of the AI agent. This plan does not use it.

### 3.3 Other ways that this plan rejects

| Way | Why not |
| --- | --- |
| A connection broker (for example Nango) | Code Invention must still register its own app at each provider. The tokens of each tenant then live in one more system, against ADR-009. AIAD has the secure flow already (Notion). |
| MOCO email and password in the AIAD dialog (MOCO session endpoint) | AIAD then handles a password. It does not work for accounts with single sign-on. The result is a personal key with write rights, not a read-only account key. |
| Each tenant registers its own OAuth app | This is harder than a token. Atlassian says that such apps do not comply with its security requirements. |

### 3.4 What the code looks like today

- Four sources: `moco`, `jira`, `notion` (API name `teamos`) and `hubspot`. A source is a folder in `backend/src/aiad/connectors/` plus entries in about 15 shared modules.
- The OAuth code is for Notion only:
  - `sync/oauth_tokens.py` has the Notion host, the settings names, the lock key and the SQL with `'notion'`.
  - `admin/notion_oauth.py` has the fixed routes `/api/admin/connectors/teamos/oauth/…`.
  - `sync/factories.py` uses the Notion client for each refresh.
  - The database function `app.store_refreshed_token` accepts `'notion'` only (migration 0052).
  - `ConnectDialog.tsx` shows the OAuth button for Notion only, with a fixed link.
- `sync/http.py` refreshes a token one time in the life of a client. A second 401 ends the run with `access_ended`. This is correct for Notion, whose tokens have no documented expiry. It is wrong for a token that lives 30 or 60 minutes when a backfill runs longer.
- Only the worker refreshes a token. The connection test, the lists in the dialog and the agent lookup do not (AIAD-468).
- The delivery figures read every row of `core.issue`. The issue aggregate (`metrics/refresh.py`) and the view `curated.v_project_risk` (migration 0057) have no source filter. The metric `delivery_health` uses sprints and the issue type Bug. So an Asana task in `core.issue` changes the Jira figures: it counts as an open issue that is never overdue.
- Only the MOCO connector creates people (`core.person`, with a name). The Jira connector has no user entity; it only reads existing identities.
- The Jira connector reads boards and sprints from the Jira Software API (`/rest/agile/1.0/board`, `…/sprint`).
- The AI agent has a live lookup tool for each of the four sources. The HubSpot tool reads a contact and its notes, emails, meetings and calls.

## 4. Approaches

| | Approach | Trade-off |
| --- | --- | --- |
| **A (chosen)** | First one shared OAuth module from the Notion code. Then Asana on top of it. Then Jira and HubSpot OAuth. Then the MOCO key step. | The first visible result (the Asana card) comes after the module. Each later provider is small. One place to review for security. |
| B | Asana first with a pasted token only. OAuth later. | Fastest Asana card. But it ships the step that the Tech Lead wants to remove, and the Asana tenant must connect again later. |
| C | Copy the Notion OAuth code for each provider. | Fast for the first copy. Four copies of state, storage, refresh and callback code to keep correct. |

The Tech Lead asked for a plan and left the method to the main session. The main session chooses A. The Asana backend does not wait for the app registration: it runs with a pasted token on development until the Asana app exists.

## 5. Part A: the connection rule

**Rule:** step 1 of the connect dialog offers the best method that the provider has.

1. **OAuth first.** "Connect with <provider>" is the main action for each source whose provider has OAuth and whose environment has the app settings.
2. **API key second.** "Use an API key instead" stays under it, as REQ-089 says. It is the path for an environment without app settings and for a company that blocks third-party apps.
3. **Guided key** for a source without OAuth (MOCO).

After the sign-in, AIAD finds what it can and asks only for what it cannot find.

| Source | The Admin does today | The Admin does after this plan |
| --- | --- | --- |
| TeamOS | Clicks "Connect with Notion" and selects the pages. | The same. |
| Asana | (not available) | Clicks "Connect with Asana", signs in and approves. Then selects the projects. AIAD finds the workspace. |
| Jira | Types the site address, the email of the service user and an API token from the Atlassian account settings. | Clicks "Connect with Jira", signs in and approves the site. Then selects the projects. AIAD finds the site. |
| HubSpot | Creates a private app in HubSpot, sets three read scopes and copies the token. | Clicks "Connect with HubSpot", signs in and selects the account. |
| MOCO | Types the address and an API key. | Types the account name, follows three short steps with a direct link, and pastes the key. |

## 6. Part B: one shared OAuth module

ADR-009, item 9 already says that Jira and HubSpot OAuth use the same pattern as Notion. This part makes the pattern one module. It needs a second amendment of ADR-009.

### 6.1 Provider table

One table in code describes each provider. The rest of the module has no provider name in it.

| | Notion | Asana | Jira | HubSpot |
| --- | --- | --- | --- | --- |
| Stored source name | `notion` | `asana` | `jira` | `hubspot` |
| Name in the API path | `teamos` | `asana` | `jira` | `hubspot` |
| Authorize URL | `api.notion.com/v1/oauth/authorize` | `app.asana.com/-/oauth_authorize` | `auth.atlassian.com/authorize` (C) | `app.hubspot.com/oauth/authorize` |
| Token URL | `api.notion.com/v1/oauth/token` | `app.asana.com/-/oauth_token` | `auth.atlassian.com/oauth/token` | `/oauth/v3/token` (host: C) |
| Client ID and secret | HTTP Basic, JSON body | In the body, form-encoded | In the body, JSON | In the body, form-encoded |
| Scopes | None. Capabilities are a setting of the integration. | `workspaces:read projects:read tasks:read` | `read:jira-work read:jira-user read:board-scope:jira-software read:sprint:jira-software read:project:jira offline_access` (C) | `oauth crm.objects.owners.read crm.objects.companies.read crm.objects.deals.read` (see D6) |
| Extra authorize parameters | `owner=user` | None | `audience=api.atlassian.com`, `prompt=consent` (C) | None |
| Access token life | Not documented | 1 hour | `expires_in` (1 hour expected, C) | 30 minutes |
| Refresh token | Rotates at each refresh | Long-lived. Rotation is not documented. | Rotates. Ends after 90 days without use. | Long-lived. Rotation is not documented. |
| Revoke URL | `api.notion.com/v1/oauth/revoke` | `app.asana.com/-/oauth_revoke` | (C) | (C) |

(C) = the builder confirms the value with a test app before the code relies on it.

The rule for each scope list: only read scopes, and only those that the calls of the connector need. The ADR amendment records the final list of each provider.

### 6.2 What changes

1. **Routes.** `GET /api/admin/connectors/{source}/oauth/start` and `…/callback` replace the fixed TeamOS routes. The path for `teamos` stays the same, so the redirect URI that is registered at Notion stays valid.
2. **Settings.** Three settings for each provider, as ADR-009 item 9 says: `ASANA_OAUTH_CLIENT_ID`, `ASANA_OAUTH_CLIENT_SECRET`, `ASANA_OAUTH_REDIRECT_URI`, and the same for `JIRA_` and `HUBSPOT_`. When one of the three is empty, the dialog offers the API key path only, and `oauth/start` returns 404. `deploy/compose.yaml` passes them to `api` and `worker`.
3. **Overview.** `oauthAvailable` in the connector overview is true for each source whose provider is enabled in the provider table and has its three settings.
4. **Token client.** One client sends the code exchange and the refresh in the format of the provider (6.1). It talks to the fixed token host of the provider only.
5. **Refresh token.** When a refresh response has a new refresh token, AIAD stores it. When it has none, AIAD keeps the stored one. This covers the providers that rotate and those that do not.
6. **Lock and storage.** The advisory lock key and the SQL take the source as a parameter. A migration adds `asana`, `jira` and `hubspot` to the allow-list of `app.store_refreshed_token`.
7. **Expiry (new behaviour, necessary for Asana and HubSpot).**
   - The source client refreshes before a request when `expires_at` is less than 5 minutes away (ADR-009 item 4 decides this; it is not built).
   - A 401 leads to one refresh for that token. A 401 on a token that a refresh just returned ends the access (`access_ended`).
   - A client can refresh more than one time in a run. Today it cannot.
8. **All callers refresh (AIAD-468, now for each provider).** The worker, the connection test, the lists in the dialog and the agent lookup get the token through the module and can refresh it. Without this, the test fails one hour after an Asana sign-in.
9. **Dialog.** Step 1 shows "Connect with <provider>" for each source with `oauthAvailable`. The link, the texts and the return states (`stopped`, `failed`) come from the source. The key form stays behind "Use an API key instead".
10. **Unchanged.** The `state` table and its rules, the encrypted storage, `kind = 'oauth'`, the audit rows, the `access_ended` class, the log rules and the callback headers (ADR-009 items 3, 5, 6 and 7).

The existing Notion tests stay and must pass without a change in their expectations. They are the proof that Notion works as before.

### 6.3 Account rule for the sign-in

OQ-52 (a) says that the Admin signs in as the read-only service user of the tenant. It is a help text, not a technical block. This plan keeps the rule as a help text. See decision D2 for the wording.

## 7. Part C: Asana as a source

### 7.1 Access

- **OAuth path:** scopes `workspaces:read`, `projects:read` and `tasks:read`. No write scope and no scope for user details.
- **API key path:** an Asana personal access token, sent as `Authorization: Bearer`. The help text says that a personal access token has all the rights of its user and that the OAuth path is better.
- **Host allow-list:** `app.asana.com`. The API paths start with `/api/1.0`.
- **Methods:** GET only. The POST allow-list is empty.

### 7.2 What to sync (step 3)

- AIAD reads the workspaces of the account. One workspace: AIAD uses it and shows its name. More than one: the Admin selects one. A tenant has one Asana workspace.
- AIAD lists the projects of the workspace that are not archived. The Admin selects the projects, with a "Select all" control. This is the same step as the Jira project choice.
- Stored config in `app.connector.config`: `workspaceGid` and `projects` (list of project IDs).
- A later change of the selection uses the confirm step of REQ-091 and the removal rule of AIAD-383, as for Jira.

### 7.3 Entities and stored fields

| Entity | Stored fields | Not stored |
| --- | --- | --- |
| `project` | ID, name, archived flag, start date, due date, created and modified time | Notes, members, custom fields |
| `task` | ID, the IDs of its selected projects, the section name in each of them, assignee ID, subtype (task, milestone, approval), completed flag, completed time, created and modified time, due date | Task name, description, comments, attachments, custom fields, subtasks |

- A task can be in more than one project in Asana. AIAD keeps one record for each task. The record lists the selected projects of the task. A project that is not selected is not listed.
- The task name is not stored, as the Jira issue summary is not stored (REQ-077).
- No user entity. The assignee is an Asana user ID only. AIAD reads no name and no email from Asana.
- The PII inventory in `docs/architecture.md` gets a row for the assignee ID.

### 7.4 Sync

- **Backfill:** for each selected project, `GET /tasks` with `project` and `completed_since` = 24 months ago. Asana then returns all open tasks and the tasks completed in the window.
- **Incremental:** for each selected project, first `GET /projects/{gid}` (one request: a new name, new dates or the archive flag reach the project record), then `GET /tasks` with `project` and `modified_since`. (Changed in the review of PR 429: without the project request, a renamed or archived project stays as the backfill stored it.)
- **Reconcile:** the IDs of the selected projects, and the IDs of the tasks in them. A task that left all selected projects goes. The mass-delete guard applies.
- **Pages:** `limit=100` and the `offset` token of Asana. An offset token expires. When Asana refuses a stored token, the connector starts the project again from its first page.
- **Access test:** `GET /workspaces`, then the smallest read of each entity type. (Changed in the review of PR 429: `GET /users/me` needs a user scope that AIAD does not ask for.)
- **Rate budget:** the default budget (60 requests in a minute, half of it used) is under the Asana limit of 150 requests in a minute for a free workspace.

### 7.5 Mapping into `core`

- **Projects** go to `core.project` with `source = 'asana'`: name, status from the archived flag, start and end date from the project dates.
- Asana joins the sources for the link suggestions (`LINK_SOURCES` in `sync/hooks.py`). So an Admin links Asana projects to clients on the existing mapping screen.
- **Tasks** stay in `raw.record`. They do not go to `core.issue` in this plan. This is the same state as the HubSpot companies and deals today.

Why tasks wait:

- Nothing reads Asana tasks from `core` until an Asana metric exists.
- The mapping needs answers that depend on how a tenant works in Asana: what "status" means (sections or completion), which project a task with several projects belongs to, and how assignees become people.
- A task in `core.issue` changes the Jira figures today (3.4).

### 7.6 What Asana does not get now

| Item | Why it waits | What the later package must do |
| --- | --- | --- |
| Tasks in `core`, with a metric and a dashboard widget | The definition depends on how EW-Tec works in Asana. `delivery_health` is specific to Jira. | First limit the issue aggregate and `curated.v_project_risk` to Jira, or give Asana its own table. Then define the Asana metric. |
| People | AIAD has no rule for an Asana user. Only MOCO creates people, and a person needs a name. | Decide which Asana users become people (members only, or guests too), which fields AIAD stores, and who removes a user who left. Add the scope `users:read`; each tenant then approves again. |
| Client 360 section | It needs the metric. | |
| Agent live lookup tool | It needs a decision on which Asana text the agent may read. | The connector has the `live_lookup` method of the contract and returns "not available". |
| Text of tasks in the knowledge index | It needs a decision on which Asana text AIAD may store. | |

### 7.7 The page

- Card: name "Asana", kind "Work management", line "Imports projects and tasks.", counts for projects and tasks.
- Logo: `asana.svg` from `simple-icons`, the same origin as the Jira, HubSpot and Notion marks. `frontend/src/assets/sources/README.md` gets a row.
- Order of the cards: MOCO, TeamOS, Jira, Asana, HubSpot.
- "Manage" has "Change what to sync", as for Jira and TeamOS.
- The mapping screens show the name "Asana" for an Asana project.

### 7.8 Places that a new source touches

Backend: `connectors/asana/` (connector, field allow-list, core mapping of projects), `sync/http.py`, `sync/factories.py`, `sync/connector_config.py`, `sync/hooks.py`, `sync/reconcile.py`, `admin/connectors.py` (form check, config keys, project list route, confirmed removal), `admin/access_messages.py`, `synthetic/generator.py`.

Frontend: `features/data-sources/` (`api.ts`, `DataSources.tsx`, `strings.ts`, `SourceLogo.tsx`, `connect.ts`, `connect-strings.ts`, `SyncStep.tsx`, a project choice step, `sync.ts`, `sync-strings.ts`), `features/mapping/` (`strings.ts`, `SourceTag.tsx`).

Documents: `docs/requirements.md`, `docs/architecture.md` (sections 5, 9, 12 and 17), ADR-009, `docs/technical/connectors.md`, `docs/technical/data-model.md`, `docs/api/openapi.yaml`, `docs/user-guide.md`, `docs/traceability.md`.

## 8. Part D: Jira, HubSpot and MOCO

### 8.1 Jira OAuth (REQ-097)

- After the callback, AIAD reads `GET https://api.atlassian.com/oauth/token/accessible-resources`. One site: AIAD stores its `cloudId` and its address in the connector config. More than one site: step 2 asks the Admin to select the site.
- The Jira connector calls `https://api.atlassian.com/ex/jira/{cloudId}/…`. The host allow-list of `jira` gets `api.atlassian.com`. The connector gets a path prefix, because the base URL check keeps the host only.
- **Scopes.** The connector reads issues, projects and users from the Jira platform API, and boards and sprints from the Jira Software API. Atlassian says that the Jira Software API has no classic scopes. So the app needs the classic scopes and three granular scopes (6.1). The builder confirms with a test app that one app can hold both kinds. If it cannot, the app uses granular read scopes for all calls. The sprint read does not change.
- The site address stays in the config, because Client 360 builds its Jira links from it.
- A source that stays paused for more than 90 days loses its Jira access. The card then shows that the Admin must connect again.
- The help text prepares the Admin for the Atlassian note that Atlassian did not review the app.

### 8.2 HubSpot OAuth (REQ-097)

- The sync reads owners, companies and deals. The three read scopes of 6.1 cover it. These are the same scopes that the help text of the API key path asks for today.
- The agent tool `live_lookup_hubspot` reads a contact and its notes, emails, meetings and calls. It needs more scopes. With the three scopes, the tool answers "The source is not available." for a tenant that uses OAuth. See decision D6.
- The help text says which HubSpot role the Admin needs (super admin or "HubSpot Marketplace access").
- Distribution: see decision D3.

### 8.3 MOCO guided key

- The Admin types the account name only (`<name>.mocoapp.com`).
- The dialog shows three steps with the MOCO menu names: open "Settings > Extensions > API & Webhooks", create an account key with read-only access, paste it.
- A button opens the MOCO account in a new tab. The builder checks in a MOCO account if a direct link to the API page is stable.
- Follow-up outside the code: the Tech Lead can ask MOCO if OAuth for the REST API is planned.

## 9. Work packages, in order

Each package is one branch from `development` and one pull request that the Tech Lead merges. All packages have tests. The size is a first estimate.

| # | Package | Size | Risk | Depends on |
| --- | --- | --- | --- | --- |
| 0 | **Specification.** New requirements (proposed: REQ-098 Asana source, REQ-099 Asana OAuth, REQ-100 MOCO guided key). REQ-097 is no longer deferred. ADR-009 amendment 2 (shared module, provider facts, expiry). Architecture sections. Backlog items and task briefs. | M | high (decision path) | This document approved |
| 1 | **Shared OAuth module, backend.** Provider table, generic routes, token client, lock and SQL by source, settings, overview flag, migration. Notion unchanged. | L | high | 0 |
| 2 | **Token expiry and refresh for all callers.** 6.2 items 7 and 8. Closes AIAD-468. | M | high | 1 |
| 3 | **OAuth in the dialog, generic.** 6.2 item 9. | S | high | 1 |
| 4 | **Asana connector, part 1.** Connector, field allow-list, factory, host, config, access messages, project list route. The import into `raw.record` works with a pasted token. | L | high | 0 |
| 5 | **Asana connector, part 2.** Projects into `core.project`, link suggestions, reconcile, synthetic data. | S | medium | 4 |
| 6 | **Asana on the Data sources page.** 7.7, with the API key path. | M | medium | 4 |
| 7 | **Asana OAuth.** Provider entry, settings, texts. | S | high | 2, 3, 6, the registered Asana app |
| 8 | **HubSpot OAuth.** | S | high | 2, 3, the HubSpot app, D3, D6 |
| 9 | **Jira OAuth.** 8.1. | M | high | 2, 3, the Atlassian app |
| 10 | **MOCO guided key.** 8.3. | S | low | none |
| 11 | **Revocation for all providers.** ADR-009 item 8, generalised. Closes AIAD-469. | M | high | 1 |
| 12 | **Documents.** Connectors page, user guide, runbook (app registration, settings), traceability. | S | low | each package updates its own part; this closes the rest |

Packages 4 to 6 can start before package 1 is merged, because they do not use OAuth. Package 10 is independent.

## 10. What the Tech Lead does

| Item | When | Detail |
| --- | --- | --- |
| Approve this document, then the specification of package 0 | First | |
| Register the Asana app | Before package 7 | Asana developer console. Scopes of 6.1. Distribution "Any workspace". One redirect URL for each environment: `https://<environment host>/api/admin/connectors/asana/oauth/callback`. |
| Register the HubSpot app | Before package 8 | HubSpot developer platform, OAuth. Scopes as decided in D6. Distribution as decided in D3. |
| Register the Atlassian app | Before package 9 | Atlassian developer console, OAuth 2.0 (3LO). Scopes of 6.1. Sharing enabled. |
| Put the client ID, the client secret and the redirect URI of each app into the settings of each environment | After each registration | As for Notion (ADR-009 item 1). The main session cannot read or write these settings. |
| Give an Asana workspace for the test | Before package 4 ends | A free workspace is enough. |

If a provider allows only one redirect URL for an app, the Tech Lead registers one app for each environment. The package records which case applies.

## 11. Decisions for the Tech Lead

| # | Decision | Recommendation |
| --- | --- | --- |
| D1 | How far Asana goes now. | As in section 7: connect, import projects and tasks, keep them current, and link Asana projects to clients. Tasks get their place in the shared model, and a figure on a dashboard, when EW-Tec says how it works in Asana. |
| D2 | The account for the sign-in. OQ-52 (a) says "the service user". A service user at Asana or Jira is a paid seat and is the hardest step that stays for a non-technical Admin. | Keep it a help text, with this wording: "Sign in with the AIAD service user if your company has one. If not, use an admin account that stays in the company." The OAuth connection has read scopes only. |
| D3 | HubSpot distribution. Private: no warning for the Admin, but Code Invention adds the HubSpot account ID of each tenant to an allow-list (10 accounts). Marketplace type: no allow-list, 25 accounts, but the Admin must accept a warning. | Private. The step is one line for Code Invention at onboarding, and the Admin sees no warning. |
| D4 | REQ-097 (Jira and HubSpot OAuth) is deferred since 2026-12-07. | This plan ends the deferral. |
| D5 | PKCE. Asana supports it and recommends it. Notion documents none. | Use PKCE (S256) for a provider that documents it. The ADR amendment of package 0 decides. |
| D6 | HubSpot scopes. The three sync scopes are the smallest access. The agent lookup of contacts, notes and emails needs more scopes, and these give access to personal data of contacts. A later change of the scopes makes each tenant approve again. | Start with the three sync scopes. They are what the API key path asks for today. Add the lookup scopes only if a tenant needs the HubSpot lookup. |

## 12. Left to the builder

- The exact values marked (C) in 6.1, each confirmed with a test app.
- The file layout of the shared module and the names in the provider table.
- The cursor format of the Asana backfill.
- The exact wording of the new dialog texts, in English and in ASD-STE100. Each pull request shows its texts for review.
- Whether the Jira and the Asana project choice share one component.

## 13. Sources

- Asana: [OAuth](https://developers.asana.com/docs/oauth), [OAuth scopes](https://developers.asana.com/docs/oauth-scopes), [rate limits](https://developers.asana.com/docs/rate-limits), [share your app](https://developers.asana.com/docs/share-your-app), [MCP server](https://developers.asana.com/docs/integrating-with-asanas-mcp-server), [GET /tasks](https://developers.asana.com/reference/gettasks), [projects of a workspace](https://developers.asana.com/reference/getprojectsforworkspace), [pagination](https://developers.asana.com/docs/pagination), [personal access token](https://developers.asana.com/docs/personal-access-token)
- Atlassian: [OAuth 2.0 (3LO) apps](https://developer.atlassian.com/cloud/jira/platform/oauth-2-3lo-apps/), [Jira platform scopes](https://developer.atlassian.com/cloud/jira/platform/scopes-for-oauth-2-3LO-and-forge-apps/), [Jira Software scopes](https://developer.atlassian.com/cloud/jira/software/scopes-for-oauth-2-3LO-and-forge-apps/), [Rovo MCP tools](https://developer.atlassian.com/cloud/rovo-mcp/guides/supported-tools/)
- HubSpot: [working with OAuth](https://developers.hubspot.com/docs/apps/developer-platform/build-apps/authentication/oauth/working-with-oauth), [manage apps](https://developers.hubspot.com/docs/apps/developer-platform/build-apps/manage-apps-in-hubspot), [install limits](https://developers.hubspot.com/changelog/new-marketplace-distribution-app-install-limits), [remote MCP server](https://developers.hubspot.com/docs/apps/developer-platform/build-apps/integrate-with-the-remote-hubspot-mcp-server)
- MOCO: [API authentication](https://everii-group.github.io/mocoapp-api-docs/authentication), [MCP integration](https://www.mocoapp.com/en/integrations/70-moco-mcp)
- Notion: [MCP](https://developers.notion.com/guides/mcp/get-started-with-mcp)
- Nango: [register your own OAuth app (example)](https://nango.dev/docs/api-integrations/monday/how-to-register-your-own-monday-oauth-app)

## 14. What the check changed

A second reader compared the first draft with the code. Four statements of the draft were wrong, and one case was missing. The main session checked each point in the code and changed the plan.

| Draft | Code | Change |
| --- | --- | --- |
| Asana tasks go to `core.issue`; no metric reads them. | The issue aggregate and `v_project_risk` read all issues. Asana tasks change the Jira figures. | Tasks stay in `raw.record` (7.5). The later package has a rule (7.6). |
| Asana users match people "as for Jira". | Jira creates no people. Only MOCO does, with a name. | No Asana user entity and no `users:read` scope now (7.3, 7.6). |
| The Jira connector does not use the Jira Software API. | It reads boards and sprints from it. | Granular scopes added (6.1, 8.1). |
| No agent tool calls the HubSpot lookup. | The tool exists. | New decision D6 (8.2). |
| (missing) | An Asana task can be in more than one project. | One record for each task, with its selected projects (7.3). |
