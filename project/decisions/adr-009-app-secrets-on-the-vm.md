---
status: accepted   # proposed | accepted | superseded
date: 2026-11-10
---
# ADR-009: App secrets in `/opt/stacks/aiad-<env>/.env` on the VM (exception to "secrets only in GitHub/Azure")

## Context
`CLAUDE.md` and `docs/ai-usage-policy.md` section 3 say that secrets live only in GitHub or Azure environment secrets. PRD section 7 puts the app secrets of each environment in `/opt/stacks/aiad-<env>/.env`, which IT Operations manages. Admins enter source credentials in the app (REQ-002). Requirements served: REQ-002, REQ-070, REQ-084. Open question: OQ-02.

## Decision
- **App secrets** (database passwords, Entra client secret, session secret, OpenAI key, SMTP password, credential encryption key) live only in `/opt/stacks/aiad-<env>/.env`. IT Operations fills them from `deploy/.env.example` (names only). File owner: the environment's deploy user; mode `600`. Each environment has its own values.
- **Source credentials** that Admins enter (MOCO, Jira, Notion, HubSpot; Asana since the Amendment 2026-12-17) are stored encrypted (AES-256-GCM, `cryptography` AESGCM, random nonce per value) in `app.connector_credential`, tenant-scoped with RLS. The key `CREDENTIALS_ENCRYPTION_KEY` lives in `.env`. (Amended 2026-11-16, AIAD-112: the key is 32 random bytes in standard base64 with padding, 44 characters, one value per environment; IT Operations backs it up with the `.env` backup, because a lost key makes the stored credentials unreadable.) The API never returns a secret value. (OAuth tokens: see Amendment 2026-12-07 and Amendment 2026-12-17.)
- **Deploy secrets** stay in GitHub as repository secrets (GitHub Free has no environment secrets for private repositories): `AIAD_DEPLOY_KEY_DEV`, `AIAD_DEPLOY_KEY_STAGING`, `AIAD_DEPLOY_KEY_PROD`, `AIAD_HOST`, `AIAD_KNOWN_HOSTS` (later `AIAD_PROD_HOST`, `AIAD_PROD_KNOWN_HOSTS`). The PRD names `AIAD_DEPLOY_KEY`; one key per environment needs the suffix.
- No secret is in the Compose file, the images, the repository, logs or prompts. Logging redacts known secret names. CI runs a secret scan on every PR.
- Rotation: at handover, after any suspected leak, and when a person with access leaves.

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **`.env` on the VM, owned by IT Ops (chosen, PRD)** | Secrets never leave the server; no secret store to run; IT Ops controls them | Exception to `CLAUDE.md`; plain text on disk (protected by file mode and disk access) |
| GitHub repository secrets pushed at deploy time | Matches `CLAUDE.md` | On GitHub Free every workflow can read every repository secret; secrets would travel to the VM on each deploy |
| Azure Key Vault or HashiCorp Vault | Audit and rotation features | New service and identity setup; no Azure hosting in this project |

## Consequences
- The Tech Lead records the exception; `docs/ai-usage-policy.md` section 3 needs an update.
- Backups of `.env` are IT Ops' job (VM-level backup).
- The database dump contains encrypted source credentials only; the key is not in the dump.

## Amendment 2026-12-07 (AIAD-379): Notion OAuth tokens, refresh, `state` and the data flow
- **Status:** accepted. Tech Lead decisions of 2026-12-07 on OQ-51 to OQ-57 (option (a)), relayed by the main session. The Tech Lead's merge of this PR records the decision (Tech Lead merge path). The build of REQ-096 starts only after the merge.
- **Requirements:** REQ-096, REQ-097, REQ-002, REQ-068, REQ-070, REQ-077. Open questions: OQ-52 a, OQ-57 a. Design sketch: `docs/architecture.md` §5.2 "Notion OAuth".

### Context
REQ-096 lets an Admin connect TeamOS with Notion OAuth instead of an API key. The Decision above covers API keys only. OAuth adds an access token and a refresh token per tenant, a client secret per environment and a `state` value per flow. Notion facts (Notion developer documentation, read on 2026-12-07):
- The authorize URL `https://api.notion.com/v1/oauth/authorize` takes `client_id`, `redirect_uri`, `response_type=code`, `owner=user` and `state`. Notion documents no PKCE parameter.
- `POST https://api.notion.com/v1/oauth/token` with HTTP Basic auth (client ID and client secret) exchanges a code (`grant_type=authorization_code`) or refreshes (`grant_type=refresh_token`). Each refresh gives a new access token and a new refresh token. The documented response has no `expires_in`, and the documentation gives no token lifetime.
- The response also holds `bot_id`, `workspace_id`, `workspace_name`, `workspace_icon`, `duplicated_template_id` and `owner` (the Notion user who approves, as a user object).
- `POST https://api.notion.com/v1/oauth/revoke` revokes a token.
- The capabilities are a setting of the integration, not a parameter of the request.

### Decision
1. **Registration and app secrets (OQ-57 a).** One Notion public integration with one redirect URI per environment. The Tech Lead registers it.
   - Redirect URI pattern: `https://<environment host>/api/admin/connectors/teamos/oauth/callback`. Dev, Staging and Production each register one exact URI with their own host. No wildcard.
   - App secrets in `/opt/stacks/aiad-<env>/.env` (IT Operations, read by `api` and `worker`): `NOTION_OAUTH_CLIENT_ID`, `NOTION_OAUTH_CLIENT_SECRET` (secret) and `NOTION_OAUTH_REDIRECT_URI`. The client ID and the secret are the same in all environments. The redirect URI is different.
   - The API sends `NOTION_OAUTH_REDIRECT_URI` as it is. It never builds the URI from the `Host` header of the request.
   - When one of the three values is empty, the dialog offers the API key path only, and `oauth/start` returns a 404 problem.
2. **Capabilities.** The integration has "Read content" only. It has no "Update content", no "Insert content" and no comment capability (REQ-002, REQ-067).
   - User capability: "No user information". The TeamOS connector keeps people as Notion user IDs only, so it needs no names or emails.
   - The Admin selects the pages in the Notion page picker. The help text tells the Admin to share only the TeamOS databases. The excluded-pages check (REQ-057) stays the guard.
   - A change of the capabilities needs a new amendment.
3. **Token storage.** The tokens use the same table `app.connector_credential`, row `(tenant_id, 'notion')`. So a source has one access: an API key or OAuth tokens, never both.
   - A migration adds the column `kind text NOT NULL DEFAULT 'api_key' CHECK (kind IN ('api_key', 'oauth'))`. `kind` is not secret. The overview and the connectors read it without a decryption.
   - For `kind = 'oauth'`, the encrypted JSON holds `access_token`, `refresh_token`, `bot_id` and `obtained_at`. It holds `expires_at` only when Notion sends `expires_in`. The encryption does not change: AES-256-GCM, `CREDENTIALS_ENCRYPTION_KEY`, random nonce, AAD `tenant_id:source`.
   - AIAD does not store `owner` (name, avatar, possibly email), `workspace_id`, `workspace_name`, `workspace_icon` or `duplicated_template_id`. The callback drops them in memory and never logs them (REQ-077, PII inventory §9).
4. **Expiry and refresh.** One module (`sync/oauth_tokens.py`) gives the access token to each Notion caller: the worker connectors, the connection test and the database list in the `api`, and the live lookup. No other code reads the tokens.
   - Notion sends no expiry. So AIAD refreshes on demand: when a Notion API call returns 401, the caller refreshes once and sends the call again once. When a response has `expires_in`, AIAD also refreshes 5 minutes before `expires_at`.
   - The refresh goes to the fixed host `api.notion.com` through a small OAuth client (timeout 10 s). It does not use the read-only connector client, and the POST allowlist of that client does not change.
   - Single flight: the refresh runs in one transaction. The transaction first takes `pg_advisory_xact_lock(hashtext('aiad.oauth.refresh:' || current_setting('app.tenant_id') || ':notion'))`, the same key pattern as the existing locks (`pg_advisory_xact_lock` takes a bigint, not text).
   - In the lock, the module reads the ciphertext again on the path of the caller. `aiad_worker` and an Admin read the row of `app.connector_credential` (policies of migration 0011). The live lookup of a Management chat user cannot read the table, so it reads through `app.agent_source_credential('notion')` (migration 0033).
   - When the ciphertext changed, another process refreshed: the module uses the new token and does not call Notion. Otherwise it calls Notion, writes the new access token and refresh token with `app.store_refreshed_token`, and commits at once. The transaction does no other work: no other read, no other write and no Notion data call.
   - The transaction sets `statement_timeout` and `idle_in_transaction_session_timeout` to 30 s with `set_config(…, true)`. This is longer than the 10 s of the refresh call, so the database does not end the transaction while the call waits. A hung process does not hold the lock for longer than 30 s.
   - Leftover risk: the lock and the compare-and-swap only stop two AIAD processes from racing. They do not protect the new tokens. Notion rotates the refresh token when it answers. When AIAD fails after the Notion response and before the COMMIT (process killed, connection dropped, a statement or idle-in-transaction timeout), the new tokens are lost, and the stored refresh token no longer works. The next 401 leads to a refresh with `invalid_grant`, so the run fails with `access_ended` (item 5), and the Admin must connect TeamOS again. When the module still runs (for example a failed COMMIT), it logs the result class `refresh_not_saved`, without a token value. AIAD accepts this risk: the window is short, the card shows the effect, and the Admin can repair it.
   - Write path: `aiad_worker` has SELECT only, and a Management chat user has no admin role. A SECURITY DEFINER function `app.store_refreshed_token(p_source text, p_old bytea, p_new bytea) RETURNS boolean` writes the new ciphertext. It adds no table grant and no policy. It uses the hardening of the existing definer functions (migrations 0005, 0006, 0007 and 0033):
     - Owner `aiad_owner`. Fixed `SET search_path = pg_catalog, pg_temp`; all names are schema-qualified.
     - `REVOKE ALL ON FUNCTION app.store_refreshed_token(text, bytea, bytea) FROM PUBLIC`, then `GRANT EXECUTE` to `aiad_worker` and `aiad_app` only.
     - It takes the tenant from `NULLIF(current_setting('app.tenant_id', true), '')`. A NULL tenant raises SQLSTATE 42501, as in migration 0033.
     - The caller must be `aiad_worker` (`session_user`), or have the `admin` or `management` role in `app.roles`. Otherwise it raises SQLSTATE 42501.
     - `p_source` must be on an allowlist: `'notion'` now (the REQ-097 amendment adds `jira` and `hubspot`). A NULL or other value raises SQLSTATE 22023, as in migration 0033.
     - It updates only the row of the tenant and `p_source` with `kind = 'oauth'` and `ciphertext = p_old`, and sets `updated_at = now()`. It returns false for all other rows.
   - A refresh writes no audit row, because it is no Admin action. The log holds the source and the result class only.
5. **Refresh failure.**
   - Terminal: the refresh returns `invalid_grant` (a workspace owner removed the connection, or the refresh token ended), or a call returns 401 again after a successful refresh. The run fails with the new failure class `access_ended`. The overview shows `sync_failed`. The card says: "The Notion access ended. Connect TeamOS again." The connection test returns `access_ended` too.
   - The stored tokens stay until a new connect replaces them or the Admin removes the access. They give no access to Notion.
   - `invalid_client` (a wrong client ID or secret in `.env`): the failure class is `access_rejected`. The failed-run alert (REQ-063) informs IT Operations.
   - Network error, timeout, 429 or 5xx: the stored tokens do not change. The normal retry of the job applies (`unreachable`, `rate_limited`).
   - The live lookup returns "not available" on each refresh failure.
6. **The `state` store.** A new table `app.oauth_state` has `state_hash bytea PRIMARY KEY` (SHA-256 of the state), `session_hash bytea NOT NULL REFERENCES app.web_session (session_hash) ON DELETE CASCADE` (the hashed session ID), `tenant_id`, `source` and `created_at`. RLS: own tenant and the admin role. `aiad_app` has SELECT, INSERT and DELETE only (no UPDATE).
   - `start`: the API makes a state of 32 random bytes (`secrets.token_urlsafe(32)`). It deletes the older states of the same session and source and the expired states of the tenant. It stores the hash only and returns 302 to the authorize URL. The plain state is never stored or logged.
   - Retention: each row holds a hashed session ID, so a row must not stay after it is no longer needed. The callback deletes the state (one use). The foreign key deletes the states of a session when its row in `app.web_session` goes: at logout (`app.session_delete`), at the tenant switch and at the deletion of an expired session. The daily retention job of the worker (audit and chat retention) also calls `app.purge_oauth_state()`. This SECURITY DEFINER function (owner `aiad_owner`) has the fixed `search_path` and the `REVOKE ALL … FROM PUBLIC` of item 4, and EXECUTE for `aiad_worker` only. It deletes the states older than 10 minutes in all tenants and returns the count.
   - `callback`: one statement `DELETE … WHERE state_hash = $1 AND session_hash = $2 AND tenant_id = $3 AND source = 'notion' AND created_at > now() - interval '10 minutes' RETURNING …`. So a state works once, also with two parallel callbacks. No row: AIAD saves nothing and redirects to step 1 with a plain error.
   - The callback needs a valid session with the admin role and the same active tenant (`AdminContext`). The session cookie is SameSite=Lax, so the browser sends it on the top-level GET from Notion. The state check is the CSRF check of this GET (REQ-068).
7. **Callback and the data flow.**
   - With `error` (for example `access_denied`): AIAD deletes the state, saves nothing and redirects to step 1. Step 1 says that the Admin stopped the Notion connection and that AIAD saved nothing.
   - With a valid state and a `code`: the API exchanges the code on the server (timeout 10 s, `redirect_uri` = `NOTION_OAUTH_REDIRECT_URI`). It saves the tokens with `kind = 'oauth'`, clears `paused` and writes the audit row `connector.access_saved` or `connector.access_replaced` (REQ-002). Then it redirects with 303 to `/admin/data-sources?connect=teamos&step=2`. Step 2 runs the test of REQ-090 with the stored access.
   - This is an exception to "test before save" (§8 of the architecture). The code works once, and a successful exchange proves the access. The test in step 2 shows which databases the Admin shared. A failed test shows the result, and the Admin selects the pages again in Notion or removes the access.
   - The browser never receives a token. The 303 location holds no value from Notion. The callback response has `Referrer-Policy: no-referrer` and `Cache-Control: no-store`. The `api` log and the `web` access log record the callback path without the query string, so `code` and `state` never go into a log.
8. **Revocation.**
   - "Remove access" with `kind = 'oauth'`: the API calls `POST /v1/oauth/revoke` with the access token (timeout 10 s). Then it deletes the row and sets `paused` (§5.2). A failed revoke does not stop the deletion. The log holds the failure class. The warning tells the Admin to remove the AIAD connection in the Notion settings too.
   - Notion sends no expiry, so the access token can already be invalid. When the revoke returns 401, the API refreshes once under the lock of item 4 and calls the revoke again with the new access token. When the refresh returns `invalid_grant`, the access already ended: the API does not revoke again and deletes the row.
   - Build-time check: the build task finds out with a test integration whether `POST /v1/oauth/revoke` accepts the refresh token. If it does, the API revokes with the refresh token after the 401 instead of a refresh. The task records the result in its PR.
   - Replace: when the new access is an API key or has a different `bot_id`, the API revokes the old OAuth token after it saves the new access. AIAD no longer stores the old tokens, so a 401 gives no refresh: the API revokes with the old refresh token if the build-time check allows it. Otherwise it logs the failure class, and the warning tells the Admin to remove the old connection in the Notion settings. With the same `bot_id`, it does not revoke.
   - A workspace owner can remove the connection in Notion at any time. Item 5 applies.
   - Suspected leak of the client secret: the Tech Lead makes a new secret in the Notion integration settings, and IT Operations updates the `.env` of each environment. Encryption key: rotation as in the Decision above.
9. **REQ-097 (deferred).** Jira and HubSpot OAuth use the same pattern (`kind`, token module, state table, `access_ended`, revocation), with their own `<SOURCE>_OAUTH_*` names and read scopes only. Their amendment confirms the details. (That amendment is the Amendment 2026-12-17 below. It also ends the deferral and adds Asana.)

### Sequence diagram
```mermaid
sequenceDiagram
  autonumber
  actor A as Admin (browser)
  participant API as web + api
  participant D as db
  participant N as Notion
  participant K as worker
  A->>API: GET /api/admin/connectors/teamos/oauth/start
  API->>D: insert hash(state), session hash, tenant
  API-->>A: 302 to authorize URL (client_id, redirect_uri, state)
  A->>N: sign in, approve "Read content", select pages
  N-->>A: 302 to redirect URI with code and state (or error)
  A->>API: GET .../oauth/callback with code and state
  API->>D: DELETE state (hash, session, tenant, 10 min) RETURNING
  alt no row, or error
    API-->>A: 303 to step 1, nothing saved
  else valid state and code
    API->>N: POST /v1/oauth/token (Basic auth, code)
    N-->>API: access_token, refresh_token, bot_id, owner, ...
    API->>D: save encrypted tokens and bot_id (kind oauth), audit row
    API-->>A: 303 to step 2 (test of REQ-090)
  end
  K->>N: Notion API call with access token
  N-->>K: 401
  K->>D: BEGIN, advisory lock (hashtext key), read ciphertext again
  K->>N: POST /v1/oauth/token (refresh_token)
  alt new tokens
    K->>D: app.store_refreshed_token(old, new), COMMIT at once
  else invalid_grant
    K->>D: sync run failed (access_ended)
  end
```

### Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **Tokens in `app.connector_credential` with `kind` (chosen)** | One encryption path and one RLS policy set; one access per source | Needs a write function for the refresh |
| New table `app.oauth_token` | Clear shape for tokens | Second encryption and RLS path; a source can have two accesses |
| **`state` in `app.oauth_state` (chosen)** | One DELETE makes it single use; bound to session and tenant | One more small table |
| `state` in a signed cookie | No table | Single use needs a server record anyway |
| Refresh by a scheduled job | Callers never refresh | Notion sends no expiry, so a job cannot know when |
| Test in the callback before the save | Same rule as the API key path | The callback waits up to 20 s; the unsaved tokens need a store between two requests |

### Consequences
- Migrations: the column `kind`, the functions `app.store_refreshed_token` and `app.purge_oauth_state`, and the table `app.oauth_state`. The grant test and the isolation suite cover them (REQ-066): no EXECUTE for PUBLIC, the fixed `search_path`, SQLSTATE 42501 for a NULL tenant and for a caller without the role, SQLSTATE 22023 for a source off the allowlist.
- The message list of §5.2 gets the failure class `access_ended`. The overview of the OpenAPI contract gets `accessKind` and `oauthAvailable`.
- `deploy/.env.example` gets the three names (devops-engineer). IT Operations fills the values once per environment.
- The `web` access log format changes for the callback path.
- The client secret is the same in all environments (OQ-57 a). A leak on Dev needs a new secret in every environment.
- Tests: state missing, wrong, used, expired, of another session or of another tenant; states deleted at logout and by the retention job; two parallel refreshes; `invalid_grant` gives `access_ended`; a crash after the Notion refresh response and before the COMMIT (the stored row does not change, the next 401 gives `access_ended`, no token goes into a log); a revoke that returns 401; no token in responses, browser storage or logs (REQ-068, REQ-070).

## Amendment 2026-12-17 (AIAD-511): one shared OAuth module for Notion, Asana, Jira and HubSpot
- **Status:** accepted. The Tech Lead approved the design document `docs/superpowers/specs/2026-12-17-asana-and-oauth-connections-design.md` on 2026-12-17 (main session). The Tech Lead's merge of this PR records the decision (Tech Lead merge path). The build of the shared module (AIAD-491) starts only after the merge.
- **Requirements:** REQ-096, REQ-097, REQ-099, REQ-002, REQ-067, REQ-068, REQ-070, REQ-077. Open questions: OQ-58 (decisions D2, D3, D5 and D6), OQ-57 a. Design: `docs/architecture.md` §5.4.
- **Relation to the Amendment 2026-12-07:** this is the amendment that its item 9 names. Its items 3 (storage), 5 (refresh failure), 6 (`state` store) and 7 (callback and data flow) stay as they are and now apply to each provider. Its items 1, 4, 8 and 9 change as written below.

### Context
The Tech Lead decided on 2026-12-17 that each source connects in the easiest way that its provider has, and that Asana is a source. Asana, Atlassian and HubSpot have OAuth for their data API. MOCO has API keys only. The OAuth code is for Notion only today: `sync/oauth_tokens.py` has the Notion host, the settings names, the lock key and the SQL with `'notion'`; `admin/notion_oauth.py` has fixed routes; `app.store_refreshed_token` accepts `'notion'` only (migration 0052). `sync/http.py` refreshes one time in the life of a client. This is correct for Notion, which documents no token expiry. It is wrong for a token that lives 30 or 60 minutes when a first import runs longer. Only the worker refreshes; the connection test, the lists in the dialog and the agent lookup do not (AIAD-468).

Provider facts (developer documentation of each provider, read on 2026-12-17). **(C)** marks a value that the build task confirms with a test app before the code relies on it. The task writes the confirmed value into its PR, and the Tech Lead adds it to this table. Until then the code holds the value of this table, and the provider is not enabled (decision item 1), so a value that is not confirmed cannot reach a sign-in.

| | Notion | Asana | Jira (Atlassian) | HubSpot |
| --- | --- | --- | --- | --- |
| Stored source name | `notion` | `asana` | `jira` | `hubspot` |
| Name in the API path | `teamos` | `asana` | `jira` | `hubspot` |
| Authorize URL | `https://api.notion.com/v1/oauth/authorize` | `https://app.asana.com/-/oauth_authorize` | `https://auth.atlassian.com/authorize` (C) | `https://app.hubspot.com/oauth/authorize` |
| Token URL | `https://api.notion.com/v1/oauth/token` | `https://app.asana.com/-/oauth_token` | `https://auth.atlassian.com/oauth/token` | `https://api.hubapi.com/oauth/v3/token` (C) |
| Client ID and secret | HTTP Basic, JSON body | In the body, form-encoded | In the body, JSON | In the body, form-encoded |
| Scopes | None: capabilities are a setting of the integration | `workspaces:read projects:read tasks:read` | `read:jira-work read:jira-user read:board-scope:jira-software read:sprint:jira-software read:project:jira offline_access` (C) | `oauth crm.objects.owners.read crm.objects.companies.read crm.objects.deals.read` |
| Extra authorize parameters | `owner=user` | None | `audience=api.atlassian.com`, `prompt=consent` (C) | None |
| PKCE (S256) | Not documented: not used | Documented and recommended: used | Not used until confirmed (C) | Not used until confirmed (C) |
| Access token life | Not documented | 1 hour | From `expires_in` (1 hour expected, C) | 30 minutes |
| Refresh token | Rotates at each refresh | Long-lived; rotation not documented | Rotates; ends after 90 days without use | Long-lived; rotation not documented |
| Revoke call | `POST https://api.notion.com/v1/oauth/revoke` | `POST https://app.asana.com/-/oauth_revoke` | None until confirmed (C); none known | None until confirmed (C) |
| A replacement keeps the old grant when | The `bot_id` is the same | The refresh token value is the same (C) | The refresh token value is the same (C) | The refresh token value is the same (C) |
| Identity of the approving user in a response | `owner` | `data` (ID, name, email) | None in the token response | None in the token response |

### Decision
1. **One module, one provider table.** One table in code (`sync/oauth_providers.py`) has one entry for each provider with the values of the table above. No other part of the OAuth code has a provider name, a provider host or a provider-specific branch. A new provider is one new entry and its three settings.
   - Each entry has a flag `enabled`. It is true only when the sign-in path of that provider is complete in the code: Notion from the start, Asana with AIAD-503, HubSpot with AIAD-505, Jira with AIAD-507. A provider that is not enabled has no sign-in, also when IT Operations already entered its three settings: `oauthAvailable` is false, and `oauth/start` and `oauth/callback` return a 404 problem. So an early setting cannot open a path that is not complete (Jira: a stored token without a site; HubSpot: before the lookup rule of item 3).
2. **Registration and app secrets (changes item 1 of 2026-12-07).** Code Invention registers one app at each provider. The Tech Lead does this (AIAD-502 Asana, AIAD-504 HubSpot, AIAD-506 Atlassian), as for Notion.
   - Redirect URI: `https://<environment host>/api/admin/connectors/{asana|jira|hubspot}/oauth/callback`. Each environment registers one exact URI. No wildcard. If a provider allows only one redirect URL for an app, the Tech Lead registers one app for each environment, and the registration item records it.
   - App secrets in `/opt/stacks/aiad-<env>/.env` (IT Operations, read by `api` and `worker`): `ASANA_OAUTH_CLIENT_ID`, `ASANA_OAUTH_CLIENT_SECRET` (secret), `ASANA_OAUTH_REDIRECT_URI`, and the same three names with `JIRA_` and with `HUBSPOT_`. `deploy/compose.yaml` passes them, empty by default. A person adds the names to `deploy/.env.example` (agents cannot read `.env` files).
   - When a provider is not enabled (item 1) or one of its three values is empty, `oauthAvailable` of its source is false, the dialog offers the API key path only, and `oauth/start` and `oauth/callback` of that source return a 404 problem.
   - The API sends the redirect URI of the setting as it is. It never builds the URI from the request.
   - Asana: distribution "Any workspace". Atlassian: sharing on. HubSpot: private distribution with the HubSpot account ID of each tenant on the allow-list of the app (decision D3, OQ-58).
3. **Scopes.** Read scopes only, and only the scopes that the calls of the connector need (REQ-002, REQ-067). The scope lists of the table are the full lists. A change of a scope list needs a new amendment, because each tenant must then approve again.
   - Asana: no write scope and no scope for user details. The connector keeps the assignee as an Asana user ID only (REQ-098). The access test and the lists of the dialog call no user endpoint: `GET /users/me` needs a user scope. AIAD-503 confirms with the registered app that the three scopes cover each call of the connector, of the access test and of the dialog lists (C).
   - Jira: the connector reads issues, projects and users from the Jira platform API, and boards and sprints from the Jira Software API. The Jira Software API has no classic scopes, so the app holds the classic scopes and three granular scopes. The build task confirms that one app can hold both kinds. If it cannot, the app uses granular read scopes for all calls. The data that the connector reads does not change.
   - HubSpot: the three scopes of the sync, which are the scopes that the API key path asks for today (decision D6, OQ-58). The agent tool `live_lookup_hubspot` needs more scopes. For a tenant with an OAuth access it answers "The source is not available."
4. **Routes.** `GET /api/admin/connectors/{source}/oauth/start` and `…/oauth/callback` replace the fixed TeamOS routes. The path for `teamos` does not change, so the redirect URI that is registered at Notion stays valid.
   - `{source}` must be a source of the provider table. Any other value returns 404 before the API reads or writes a `state`.
   - `start` redirects to the authorize URL of the table only. No part of the redirect target comes from the request.
   - The `state` row has the stored source name (item 6 of 2026-12-07). The callback consumes a `state` only for the source of its own path, so a `state` of one provider does not work on the callback of another provider.
   - The success redirect goes to `/admin/data-sources?connect=<name in the API path>&step=2`, the failure redirect to `…&step=1&oauth=stopped` or `…&step=1&oauth=failed`, as today.
   - The path-only log rule of the `web` access log applies to the callback of each source (`frontend/nginx.conf`), so `code` and `state` never go into a log.
5. **PKCE (decision D5, OQ-58).** AIAD uses PKCE with the S256 method for each provider whose documentation has it (Asana now; Jira and HubSpot after the check (C)). Notion documents no PKCE parameter, so the Notion request does not change.
   - `start` makes a code verifier of 32 random bytes (`secrets.token_urlsafe(32)`). It sends the SHA-256 challenge to the provider and stores the verifier sealed (AES-256-GCM, `CREDENTIALS_ENCRYPTION_KEY`, AAD `tenant_id:oauth_state:<source>`) in a new nullable column `code_verifier bytea` of `app.oauth_state`.
   - The callback gets the verifier from the same `DELETE … RETURNING` that consumes the `state`, and sends it with the code. The verifier lives for 10 minutes at most and is never logged.
6. **Token client.** One client sends the code exchange and the refresh in the format of the provider: where the client ID and secret go, and JSON or form encoding. It talks to the fixed token host of the provider only, with a timeout of 10 s and without redirects. It does not use the read-only connector client, and no POST allow-list changes.
   - Result classes do not change: `invalid_grant`, `invalid_client`, `unreachable`. No message, log or error holds a token, a code, a verifier or a client secret.
7. **Storage (extends item 3 of 2026-12-07).** The tokens of each provider use `app.connector_credential`, row `(tenant_id, <stored source name>)`, `kind = 'oauth'`, with the same encryption. So a source has one access: an API key or OAuth tokens, never both.
   - The encrypted JSON holds `access_token`, `refresh_token`, `obtained_at` and, when the provider sends `expires_in`, `expires_at`. Notion keeps `bot_id`. No other response field is stored.
   - AIAD does not store and never logs the identity of the approving user (Notion `owner`, Asana `data`) or any name, avatar or email of a response (REQ-077, PII inventory §9).
   - Refresh token rule: when a refresh response has a new refresh token, AIAD stores it. When it has none, AIAD keeps the stored one. This covers the providers that rotate and those that do not.
   - A migration adds `asana`, `jira` and `hubspot` to the allow-list of `app.store_refreshed_token`. The other rules of the function do not change (item 4 of 2026-12-07).
   - The advisory lock key and the SQL take the stored source name as a parameter: `hashtext('aiad.oauth.refresh:' || tenant || ':' || source)`.
8. **Expiry and refresh (changes item 4 of 2026-12-07; new behaviour for Asana, Jira and HubSpot).**
   - Before a request, the source client asks the module for the access token. When `expires_at` is known and less than 5 minutes away, the module refreshes first under the lock.
   - A 401 leads to one refresh for the token that was refused. A 401 on a token that a refresh just returned ends the access (`access_ended`).
   - A client can refresh more than one time in a run, so a first import that runs longer than the life of one token finishes.
   - All callers get the token through the module and can refresh it: the worker connectors, the connection test, the lists in the dialog (TeamOS databases, Jira projects and sites, Asana workspaces and projects) and the agent live lookup (AIAD-468, now for each provider). The read path of each caller is the path of item 4 of 2026-12-07.
   - The leftover risk of item 4 of 2026-12-07 (a provider rotates the refresh token, and AIAD fails before the COMMIT) applies to each provider that rotates: Notion and Atlassian.
9. **Refresh failure (extends item 5 of 2026-12-07).** The classes and the rules are the same for each provider. The text names the source: "The Asana access ended. Connect Asana again.", "The Jira access ended. Connect Jira again.", "The HubSpot access ended. Connect HubSpot again." An Atlassian refresh token ends after 90 days without use, so a source that stays paused for more than 90 days needs a new sign-in.
10. **Revocation (changes item 8 of 2026-12-07; AIAD-469, now for each provider).** For a provider with a revoke call, "Remove access" and a replacement call it with the rules of item 8 of 2026-12-07 (timeout 10 s; a failure does not stop the deletion; the log holds the failure class). For a provider without a revoke call, AIAD deletes the stored tokens, and the warning tells the Admin where to remove the AIAD connection in the settings of the provider. The build task confirms the revoke call of Atlassian and of HubSpot (C).
    - **Replacement for Notion.** The `bot_id` rule of item 8 of 2026-12-07 does not change.
    - **Replacement for Asana, Jira and HubSpot.** AIAD stores no account identifier for these providers: the Asana token response identifies a person (REQ-077), and the Atlassian and HubSpot token responses have no identifier. So AIAD cannot tell "the same account" from "another account", and it does not try. It compares grants. Each sign-in gives new tokens. After AIAD saves the new access, it revokes the old grant with the old refresh token when the value of the old refresh token differs from the value of the new one. Equal values mean that the provider returned the same grant, and AIAD does not revoke. A replacement with an API key always revokes the old grant. AIAD compares the two values in memory, in the request that saves the new access. It stores nothing new and logs neither value.
    - This rule needs a revoke call that ends only the grant of the token that it gets (RFC 7009). The provider task confirms this with the registered app (C) before it enables the provider (AIAD-503 for Asana, AIAD-505 for HubSpot, AIAD-507 for Jira; AIAD-469 builds the code): after a second sign-in with the same account, the revoke of the first refresh token must leave the second access in use. If a provider ends both, AIAD does not revoke on a replacement for that provider, the warning tells the Admin where to remove an old connection in the settings of the provider, and the Tech Lead records this in the table.
11. **Jira after the sign-in.** The Atlassian token does not name a site. The API reads `GET https://api.atlassian.com/oauth/token/accessible-resources` with the new access.
    - One site: the API stores its `cloudId` and its address (`baseUrl`) in `app.connector.config`. More than one site: step 2 of the dialog asks the Admin to select one, and the API then stores that site. AIAD stores the site ID and the address only, not the site name or avatar.
    - With an OAuth access, the Jira connector calls `https://api.atlassian.com/ex/jira/{cloudId}/…`. The host allow-list of `jira` gets `api.atlassian.com`, and the connector gets a path prefix, because the base URL check keeps the host only. The whole `cloudId` must match `^[0-9a-f-]{36}$` (`re.fullmatch`) before it goes into a path.
    - The site address stays in the config, because Client 360 builds its Jira links from it.
12. **Account for the sign-in (decision D2, OQ-58).** The rule is a help text, not a technical block: "Sign in with the AIAD service user if your company has one. If not, use an admin account that stays in the company." It replaces the "service user" text of OQ-52 a for the sign-in.
13. **Not changed.** The `state` table and its rules, the encryption, `kind = 'oauth'`, the audit rows `connector.access_saved` and `connector.access_replaced`, the `access_ended` class, the log rules, the callback headers, and "one Admin connects a source once for the tenant". The existing Notion tests stay and must pass without a change in their expectations. They are the proof that Notion works as before.

### Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **One shared module with a provider table (chosen)** | One place to review for security; each later provider is small; Notion keeps its tests | The first visible result comes after the module |
| Copy the Notion OAuth code for each provider | Fast for the first copy | Four copies of the state, storage, refresh and callback code to keep correct |
| A connection broker of a third party (for example Nango) | Less OAuth code | Code Invention must still register each app; the tokens of each tenant then live in one more system, against the Decision above |
| Each tenant registers its own OAuth app | No app of Code Invention | Harder for the Admin than a token; Atlassian says that such apps do not comply with its security requirements |
| MCP servers of the providers as the import path | Sign-in without an app of Code Invention at some providers | Same OAuth behind it; no bulk and no "changes since" contract; the MOCO server is in beta and has no absences tool |
| **PKCE verifier sealed in `app.oauth_state` (chosen)** | Uses the existing seal and the single-use DELETE | One more column |
| PKCE verifier derived from the `state` with an HMAC | No column | A second use of a key, and a new construction to review |
| No PKCE | Less code | Asana recommends it; a stolen code alone would be enough with a leaked client secret |

### Consequences
- Migrations: the allow-list of `app.store_refreshed_token` (AIAD-491) and the column `app.oauth_state.code_verifier` (AIAD-492). The grant test and the isolation suite cover them (REQ-066): SQLSTATE 22023 for a source off the allow-list, and a refresh of tenant A never writes a row of tenant B for each source.
- `admin/notion_oauth.py` goes away; its routes come from the shared module. `sync/oauth_tokens.py` loses each Notion constant. `sync/http.py` loses the one-refresh rule.
- The overview returns `oauthAvailable` for each source. The OpenAPI contract gets the `{source}` routes and, for Jira, the site list.
- `frontend/nginx.conf` logs the callback path of each source without the query string (a Tech Lead check path).
- The client secret of each provider is the same in all environments, as for Notion. A leak on Dev needs a new secret in every environment.
- Tests: each Notion test of AIAD-384 unchanged; the code exchange and the refresh in each of the three body formats; a refresh response with and without a new refresh token; a refresh before `expires_at`; two refreshes in one run; a 401 after a refresh gives `access_ended`; a `state` of one source on the callback of another source; an unknown `{source}`; a missing, wrong or reused PKCE verifier; no token, code, verifier or approver identity in a response, a log or an audit row (REQ-068, REQ-070, REQ-077).

### Note 2026-12-17 (AIAD-503): for Asana, the flag goes on before the check with the registered app
- **Status:** accepted by the Tech Lead on 2026-12-17 (main session). The Tech Lead's merge of this PR records the decision (Tech Lead merge path).
- **Why:** the amendment asks for the check with the registered app before `enabled` is true (the paragraph on the provider facts, and item 10). The check needs a real sign-in on Dev. The sign-in routes answer 404 while the flag is false, so this order is not possible.
- **Decision:** for Asana only, AIAD-503 sets `enabled` to true first. The check on Dev follows at once, with synthetic projects only. Only Dev exists, and the scopes are read-only.
- **If the check fails:** `enabled` goes back to false. If only the revoke rule of item 10 fails, `revoke_on_replace` of Asana goes to false.
- **Before a release to `main`:** the check has passed, or the flag is false again.
- HubSpot (AIAD-505) and Jira (AIAD-507) keep the order of the amendment until the Tech Lead decides. *(Changed on 2026-12-22: HubSpot follows the Asana order. See the note of 2026-12-22.)*

### Note 2026-12-17 (AIAD-520): "Remove access" for Asana revokes the refresh token
- **Status:** proposed. The Tech Lead's merge of this PR accepts it (Tech Lead merge path).
- **Why:** item 10 uses the rules of item 8 of 2026-12-07, which send the access token. The Asana documentation says that its revoke call takes the refresh token only and rejects an access token. So "Remove access" did not end the Asana access at Asana.
- **Decision:** the provider table says which token the revoke call takes. Asana: the refresh token. Notion: the access token, as before. A refused refresh token gives the warning of item 10, with no refresh.
- **Open check on Dev:** the revoke call accepts the refresh token of the registered app, and the revoke of a first grant leaves a second sign-in in use (AIAD-503).

### Note 2026-12-22 (AIAD-505): for HubSpot, the flag goes on before the check with the registered app
- **Status:** proposed. The Tech Lead's merge of this PR accepts it (Tech Lead merge path).
- **Why:** the same reason as the note of 2026-12-17 for Asana. The check needs a real sign-in on Dev, and the sign-in routes answer 404 while the flag is false. On 2026-12-22 the Tech Lead asked to set up HubSpot "like we did asana".
- **Decision:** for HubSpot, AIAD-505 sets `enabled` to true first. The check on Dev follows, with the HubSpot account that registered the app and synthetic records only. Only Dev exists, and the four scopes are read-only (`oauth`, `crm.objects.owners.read`, `crm.objects.companies.read`, `crm.objects.deals.read`).
- **Registration:** the Tech Lead registered the app on 2026-12-22 with the HubSpot command-line tool (a project with private distribution and OAuth), in a HubSpot account that the Tech Lead created for it, as for Asana. A private app installs only in the accounts on its allow-list (at most 10), and the list offers only accounts that the owner's login can access. A client account needs its own decision before onboarding (decision D3).
- **If the check fails:** `enabled` goes back to false.
- **Before a release to `main`:** the check has passed, or the flag is false again.
- Jira (AIAD-507) keeps the order of the amendment until the Tech Lead decides.
