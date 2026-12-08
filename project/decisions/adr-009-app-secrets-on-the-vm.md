---
status: accepted   # proposed | accepted | superseded
date: 2026-11-10
---
# ADR-009: App secrets in `/opt/stacks/aiad-<env>/.env` on the VM (exception to "secrets only in GitHub/Azure")

## Context
`CLAUDE.md` and `docs/ai-usage-policy.md` section 3 say that secrets live only in GitHub or Azure environment secrets. PRD section 7 puts the app secrets of each environment in `/opt/stacks/aiad-<env>/.env`, which IT Operations manages. Admins enter source credentials in the app (REQ-002). Requirements served: REQ-002, REQ-070, REQ-084. Open question: OQ-02.

## Decision
- **App secrets** (database passwords, Entra client secret, session secret, OpenAI key, SMTP password, credential encryption key) live only in `/opt/stacks/aiad-<env>/.env`. IT Operations fills them from `deploy/.env.example` (names only). File owner: the environment's deploy user; mode `600`. Each environment has its own values.
- **Source credentials** that Admins enter (MOCO, Jira, Notion, HubSpot) are stored encrypted (AES-256-GCM, `cryptography` AESGCM, random nonce per value) in `app.connector_credential`, tenant-scoped with RLS. The key `CREDENTIALS_ENCRYPTION_KEY` lives in `.env`. (Amended 2026-11-16, AIAD-112: the key is 32 random bytes in standard base64 with padding, 44 characters, one value per environment; IT Operations backs it up with the `.env` backup, because a lost key makes the stored credentials unreadable.) The API never returns a secret value. (OAuth tokens: see Amendment 2026-12-07.)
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
9. **REQ-097 (deferred).** Jira and HubSpot OAuth use the same pattern (`kind`, token module, state table, `access_ended`, revocation), with their own `<SOURCE>_OAUTH_*` names and read scopes only. Their amendment confirms the details.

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
