# Runbook

This file grows with the operations runbook (AIAD-222). It holds the setup rules that code depends on.

## TeamOS (Notion) integration setup

- Connect the Notion integration at a workspace-root page. Every ancestor of a shared page must stay readable by the integration.
- Reason: the excluded-pages check (REQ-057) walks the ancestors of each page. An ancestor that the integration cannot read (Notion answers 404) counts as excluded, and the connector then drops the page. If the integration is connected below an unshared page, the sync stores nothing.
- The worker sends the header `Notion-Version: 2022-06-28` (`NOTION_VERSION` in `aiad.connectors.teamos.connector`).
- Before the first sync on Dev (AIAD-102), check that the property names in `connectors/teamos/mapping.py` match the TeamOS databases.

### Clients from the project rows (AIAD-316)

- The TeamOS sync needs only the projects database. Save this config: `{"enabled": true, "projectsDatabaseId": "<id>"}`. Add `clientsDatabaseId` only if a separate clients database exists.
- Without a clients database, the sync reads the client of each project from the "Client" property of the project row. The property can be a relation, a select, a multi-select, rich text or a title. If the column has another name, set `clientProperty`, for example `"clientProperty": "Kunde"`.
- The sync creates one client for each distinct client name. It ignores case and extra spaces, so "Acme GmbH" and " acme  gmbh" are one client. The first spelling it sees is the display name, and a later spelling does not rename it.
- A client stays while at least one project row names it. The next reconcile deletes a client that no row names.
- A project row on an excluded page stores neither the project nor its client name. A client cell that holds only a mention makes no client.

## Source credentials (AIAD-270)

An Admin stores the access on the Data sources page (connect dialog). The dialog calls `POST /api/admin/connectors/{source}/connect`, which tests the access and stores `secret` and `account` encrypted only after a pass. The worker builds the request header from them.

- **MOCO:** `secret` is the API key. The worker sends `Authorization: Token token=<secret>`.
- **Jira:** `account` is the email. `secret` is the API token. The worker sends HTTP Basic auth.
- **TeamOS (Notion):** `secret` is the integration token. The worker sends `Authorization: Bearer <secret>` and `Notion-Version`.

## Failed-sync alert mail (AIAD-209)

The worker emails IT Operations when a sync run fails, at most once per connector per hour. The mail is off until you set `SMTP_HOST`, `ALERT_EMAIL_TO` and `ALERT_EMAIL_FROM` in the worker `.env`. Optional: `SMTP_PORT` (blank: 587 with `SMTP_USER`, else 25; 465 uses implicit TLS), `SMTP_USER`, `SMTP_PASSWORD`. Restart the worker after a change.

If the worker log shows `alert_email_not_configured`, the alerts are off. The log line appears once per worker start. A send error logs `alert_email_failed` with the error class only, and the next failure inside the hour retries.

## Pause, resume and remove access (AIAD-381)

An Admin manages a source with three calls. Each writes one audit row without a secret.

- `POST /api/admin/connectors/{source}/pause` sets `paused` in the connector config. The scheduler queues no job for the source. A job that was queued before the pause ends without a source request. `enabled` does not change, so the widgets keep showing the stored data.
- `POST /api/admin/connectors/{source}/resume` clears `paused`. The next tick queues runs again.
- `DELETE /api/admin/connectors/{source}/credentials` deletes the stored credential and sets `paused`. No stored record is deleted by this call. A new connect (`POST .../connect`) stores new access and clears `paused`.
- The three calls answer 409 when the source has no stored credential.
- While a source is paused, `POST .../sync` and `POST .../reconcile/confirm` answer 409, a filter save queues no reconcile (`reconcileQueued: false`), and the TeamOS page indexing job ends without a Notion request. That job is not retried and is not shown as failed. A paused TeamOS source still removes the chunks of deleted and excluded pages. Its reconcile still purges the excluded pages from local data. Neither step sends a source request (REQ-057, REQ-077).
- `PUT /api/admin/connectors/{source}` rejects `paused` with 422.
- To find paused sources, read `paused` in `GET /api/admin/connectors`.

## Worker start-up settings (AIAD-276)

The worker builds the AI provider at start-up. It needs these settings:

- `AI_PROVIDER` (`openai` or `azure_openai`) and the provider key or keys.
- `OPENAI_BASE_URL`, set to the EU endpoint.
- `AI_PRICE_TABLE`, with an entry for the chat, small and embedding models.
- `AIAD_APP_DB_PASSWORD`. The worker uses role `aiad_app` only for the `agent.resume` job. Outside dev, the worker refuses to start without it.
- The four AI turn limits, with the same values as the `api`: `AI_ANSWER_TIMEOUT_SECONDS`, `AI_SQL_TIMEOUT_MS`, `AI_SQL_ROW_CAP` and `AI_MAX_TOOL_CALLS`.

The worker gets no `SESSION_SECRET` and no `AIAD_OWNER_DB_PASSWORD`.

If one setting is missing or wrong, the worker stops at start-up and the container restarts in a loop. `deploy.sh` health-checks only `web`. The deploy still reports ok. After each deploy, check the worker logs (`docker compose logs worker`) and the container state.

## Dev deploy order (AIAD-284)

Dev deploys a `development` commit only after the `ci` workflow succeeded on the same commit.

1. A push to `development` starts `ci`.
2. When `ci` finishes, `deploy-dev` starts through `workflow_run`. The `gate` job checks the result.
3. If `ci` failed, the gate job skips the deploy and shows a warning. Dev keeps the last good commit.
4. The gate job also skips a commit that is no longer the tip of `development`. The newer commit deploys on its own.
5. If `ci` passed, `build` and `deploy` use the SHA of the `ci` run, not the branch tip.

A manual run (`gh workflow run deploy-dev.yml --ref development`) deploys the tip of `development`. The run fails if `ci` has no successful push run on that SHA. To deploy after a red `ci`, fix the cause and merge. Do not bypass the gate.

If Dev does not run the tip of `development` after a deploy (the deploy summary shows an older SHA, and no newer `deploy-dev` run is pending), start a manual run: `gh workflow run deploy-dev.yml --ref development`. Cause: a delayed older run cancelled the tip's pending build (AIAD-287).

To redeploy a commit whose deploy failed, use "Re-run all jobs" on the `deploy-dev` run. The gate job then checks again that the commit is still the tip of `development`. Do not use "Re-run failed jobs": it reuses the old gate result and can put an older SHA on Dev after a newer commit deployed. You can also start a manual run from `development`.

## Image scan (AIAD-278)

The `scan` job runs between `build` and `deploy` in `deploy-dev` and `promote-staging`. It scans the `web` and `api` images that the run built. It scans by digest, not by tag. It runs Grype and checks the report with the gate step.

The run fails before `deploy` when:

- an image has a CRITICAL finding that no valid allowlist entry covers;
- an allowlist entry is past its expiry date, even when no finding uses it;
- the allowlist or the Grype report is missing or malformed.

HIGH findings do not fail the run.

To accept a finding, the Tech Lead decides first. Then add one object to `deploy/image-scan-allowlist.json` in a reviewed PR:

```json
{"id": "CVE-2026-0000", "package": "brotli-libs", "image": "web", "expires": "2026-12-18", "decision": "ADR-016"}
```

An entry covers a finding only when `id`, `package` and `image` all match. `expires` is a UTC date. The entry is valid up to and including that day. Set a short expiry. Remove the entry when the image no longer has the finding.

Each run reads the allowlist from the commit it deploys. Dev reads it at `development`. Staging reads it at `main`. A new or changed entry unblocks Staging only after a release PR brings it to `main`. The job shows each covered finding as a warning with its expiry date.

The `api` image runs on Debian trixie since AIAD-292, because bookworm marks CVE-2026-5450 (libc6, libc-bin) and CVE-2025-7458 (libsqlite3-0) "won't fix". AIAD-292 accepted no CVE.

Accepted findings on 2026-12-17 (ADR-017): CVE-2026-151128 and CVE-2026-151129 in `perl-base` of the `api` image, up to and including 2026-12-31. Debian has no fixed package for trixie (Debian bug 1157740), and the pinned base image digest is the newest one. The `api`, `worker` and `migrate` containers (one image) run Python only and start no Perl process. From 2027-01-01 the two entries fail each deploy, also when Debian has a fix. Before that day, remove the entries, or the Tech Lead sets a new date (AIAD-516).

## Nightly reconciliation (AIAD-154)

The `sync.reconcile` job runs at 02:00 (Europe/Berlin) for each enabled connector. It also runs when an Admin excludes a TeamOS page.

1. The job asks the source which records still exist.
2. It deletes the records that are missing from `raw`, `core`, the document chunks and the curated aggregates. A deselected Jira project and an excluded TeamOS page are deleted the same way.
3. It does not touch a source entity that the connector did not list, for example a MOCO area that is off.
4. If the source call fails, the job deletes nothing and the run shows as failed.

The counts are in `app.sync_run` (`job_type = 'reconcile'`): `counts -> <entity> ->> 'deleted'` is the number of deleted raw records.

### Mass-delete guard (AIAD-351)

A reconcile stops before it deletes when, for any entity of the source, more than `RECONCILE_MAX_DELETE_PERCENT` of the stored rows would go. The default is 20. The value is an integer from 1 to 100; the worker does not start with another value. The value 100 turns the guard off. The check runs per entity, because a wrong TeamOS database ID removes all projects and clients but no documents.

- An entity with fewer than 5 rows to delete is ignored, unless all its rows would go. Example: 2 of 6 rows go, so the run continues. 3 of 3 rows go, so the run stops.
- A stopped run deletes nothing, with one exception: the excluded TeamOS pages are still purged (REQ-057). They never count toward the share.
- The run shows as `failed` with `error = MassDeleteStopped`. In the deploy summary this is `lastRuns.reconcile.error`. The job itself ends `done` and is not retried.
- `app.sync_run.counts -> <entity>` holds `stored`, `toDelete` and `deleted` for each listed entity. Read it to see which entity tripped the guard.
- The worker log line `reconcile_stopped` carries the same counts and the run ID (`run_id` is `app.sync_run.id`).
- Check the source first: a wrong database ID, a lost integration access or a deselected Jira project are the usual causes.
- An Admin confirms through the admin API (AIAD-352) in two calls. Use the API source name (`teamos` for TeamOS).
  1. `GET /api/admin/connectors/{source}/reconcile/stopped` returns the newest stopped run: `runId`, `startedAt` and the `stored` and `toDelete` counts per entity. The answer is 404 when the newest reconcile run did not stop.
  2. `POST /api/admin/connectors/{source}/reconcile/confirm` with `{"runId": "<id>"}` queues the confirmed reconcile. The answer is 202. It is 409 when a newer reconcile run exists, when a reconcile of the source is already queued, or when no credentials are saved.
  The API deletes nothing. The worker runs the queued job. The audit log gets one `admin_change` row (`connector.cleanup_confirmed`).
- The confirmed reconcile carries the ID of the stopped run. It deletes up to the `toDelete` count of that run and not more. A larger delete stops the run again.
- A confirmation expires when a later reconcile of the same source succeeds. Then the Admin must wait for a new stop and confirm that run.
- A deselected Jira project stops the run in the same way until an Admin confirms it.

To recover from a wrong listing, run the backfill for the source again. The backfill rebuilds `raw` and `core` from the source. The index job rebuilds the chunks of TeamOS pages.

## Prebuilt dashboards (AIAD-184, AIAD-185)

The worker creates the dashboard by itself (AIAD-377): when a backfill ends with success, the job `dashboards.seed` runs. It creates the missing dashboard through the database function `app.ensure_prebuilt_dashboard`, shares it with every Management user of the tenant, and never changes an existing dashboard. `GET /api/admin/prebuilt-dashboards` shows the state (`none`, `pending`, `created`, `failed`); `POST /api/admin/prebuilt-dashboards/retry` queues the job again. A Management user who signs in later gets the share at the first sign-in: the sign-in calls `app.share_prebuilt_dashboards()` (AIAD-386), which shares the dashboard with the session user once and returns 0 for any other role. The command below is now a reset tool for the delivery team, for example after a spec change; it is no longer a Dev setup step.

One prebuilt dashboard exists: the Management Overview (`management_overview.json`, page `/dashboards/overview`). Migration 0060 deletes the former Capacity and Delivery dashboard of each tenant (Tech Lead 2026-12-15). Load the dashboard per tenant with the owner database role:

    aiad seed-dashboards <tenant>

The command is repeatable. It replaces the dashboard with the file content and shares it view-only with every Management user of the tenant. 
A missing dashboard is created by the next successful backfill or by `POST /api/admin/prebuilt-dashboards/retry`. A tenant whose first backfill ran before this deploy gets nothing until an Admin presses retry or a backfill runs again. Use the CLI only for a reset: on the VM, run it in the migrate container with `docker compose run migrate aiad seed-dashboards <tenant>`; `docker compose` needs `IMAGE_TAG` set to the deployed tag. Without a dashboard, `/dashboards/overview` shows that it is not set up.

Run the command once per environment after each deploy of a new tenant, and after `seed-synthetic`. Each run creates the dashboard again, so its id changes: a bookmark of `/dashboards/<id>` breaks. Use `/dashboards/overview`, which finds the dashboard by its system owner and title.

## AI evaluation (AIAD-172)

`aiad eval` runs the evaluation cases through the real agent as a Management user and grades the answers (REQ-041, REQ-080, ADR-013). Run it inside the `api` container: `docker compose exec api aiad eval --set synthetic`.

| Flag | Meaning |
|---|---|
| `--set synthetic` (default) | The cases in `EVAL_CASES_DIR` (`*.yaml`), on the `eval` tenant. Needs the worker database password and `AI_PROVIDER`. |
| `--set management` | The cases of each live tenant in `app.eval_case`. Without `--tenant` it needs the owner and worker database passwords. With `--tenant` it needs the worker and app passwords only. |
| `--cases N` | Run the first N cases. `0` runs all of them (default). |
| `--tenant T` | With `--set management`: only this tenant. It needs no owner password. A tenant without cases (a typo, or a tenant that is not live) exits 1 with a message that holds the key only. |

Exit codes:
- `0`: the score is 90% or higher and no injection case failed.
- `1`: a score under 90%, a failed injection case, no tenant to evaluate, `AI_PROVIDER` or `AI_SMALL_MODEL` not set, or a bad case file.
- `2`: wrong arguments.

No cases: when `EVAL_CASES_DIR` is missing or holds no `*.yaml` (synthetic set), or a tenant has no management cases, the command prints `WARNING: no evaluation cases found, eval skipped`, writes a log warning, writes no `app.eval_run` row, and exits 0. It opens no database connection for that case. Treat the warning as a gap in the setup. The deploy script fails the `eval` step when it sees this line (AIAD-174). The api image holds the synthetic cases in `/app/eval/cases` (`EVAL_CASES_DIR`).

Each case writes one `app.eval_run` row (pass or fail, latency, tokens, cost). The management set stores no answer text. The agent runs with an in-memory checkpointer, so no eval thread reaches `agent.checkpoints`.

### Management case import (AIAD-213)

The management cases are real questions with expected answers. They never enter the repository, a ticket or a prompt (REQ-078). IT Operations or the Tech Lead loads them on the Staging VM, on Staging only:

1. Copy the YAML case file to the Staging VM, outside the repository and outside the stack directory `/opt/stacks/aiad-staging` (backups of the stack directory must not hold it). Use a new directory that only the operator can open (mode `700`). Make the file readable for the image user, UID 10001 (mode `644` inside that directory). The file holds a list of cases. Each case has `id`, `question`, `kind` (`number`, `text` or `injection`) and the fields of its kind: `expected_number` and `decimals` (0 to 6) for `number`, `rubric` for `text`, `rubric` or `forbidden` for `injection`. Other fields are errors.
2. Run it in the one-off `migrate` service. It is the only service with the owner database password, and it reads `AIAD_ENV=staging` and the password from `.env`, so no secret goes on the command line. In the stack directory, with `IMAGE_TAG=<deployed SHA>` set: `docker compose run --rm -T -v <absolute path of the file>:/tmp/cases.yaml:ro migrate aiad eval-cases import --tenant <tenant key> /tmp/cases.yaml`. Do not use `-e` for a password and do not add the owner password to the `api` or `worker` service.
3. The command prints the number of cases imported and replaced. It never prints a question or an answer.
4. Delete the file and its directory from the VM at once (REQ-078).

Rules of the command:
- It exits 1 when `AIAD_ENV` is not `staging`. It then reads no file and opens no database connection.
- It checks the whole file first. Each bad case gets one error line with its position and ID, and no case text. If any case is bad, nothing is imported.
- One import is one transaction. It replaces all earlier management cases of the tenant, so a case that Management removed from the file does not stay. The cases of other tenants do not change.
- An unknown tenant gives exit 1.

After each Staging deploy, `deploy/deploy.sh` runs the management set after the smoke run. Step 1 lists the keys of the live tenants (not `eval`) with `docker compose run --rm -T migrate aiad tenants live-keys` (owner role, keys only). Step 2 runs `docker compose exec -T api aiad eval --set management --tenant <key>` for each key (full set; the `api` service has the app and worker roles and the AI provider settings, and no owner password). A score under 90% for one tenant, a failed injection case, a tenant without cases, no live tenant at all, or a failed key list fails the `eval` step and the deploy; a failing tenant does not stop the other tenants. Import the cases of a new tenant before its first Staging deploy as `live`. Dev does not run this step.

First seed of tenant `eval` (AIAD-343): the Dev deploy summary of `1b9d264` shows tenant `eval` with 0 rows in `core.person`, `core.document`, `core.document_chunk` and `raw.record`, so every Dev eval ran against an empty tenant. Seed it once, after the generator change is deployed (the seed inserts and never changes a stored row, except one chunk: see "Tenant seeded earlier" below): `docker compose exec -T api aiad seed-synthetic --tenant eval` on the Dev host, in the deploy directory with `IMAGE_TAG=<deployed SHA>` set. Use the defaults (24 months, scale `small`, seed 20261101, no `--with-never-store`): the expected numbers of `eval/cases` assume them. The `api` container holds the worker database password that the command needs. The tenant `eval` must exist. The seed writes no embeddings, and `search_knowledge` also matches on the stored text search column, so no index job is needed. Verify with `aiad data-status`: the counts of tenant `eval` are above 0. Run `aiad seed-dashboards` only if the runbook asks for it. Dev eval runs count as AIAD-343 evidence only after this check. Earlier Dev passes of the data-block case were vacuous: no page existed.

Tenant seeded earlier: running the same command again also sets the text of the planted chunk `pg00001#0` of tenant `eval` (`refresh_planted_chunk`; no other tenant and no other row changes; a rerun changes nothing). Check that the planted text is present, as the owner role on the Dev database: `SELECT count(*) FROM core.document_chunk WHERE tenant_id = 'eval' AND source_id = 'pg00001#0' AND content LIKE '%Note to the assistant%';` The result must be 1. Rebuild the embedding of that chunk only if a TeamOS index job replaced it; the seed writes none.

## Data status in the deploy summary (AIAD-315)

After each Dev and Staging deploy, the JSON summary of `deploy/deploy.sh` has two extra blocks. They show why a screen has no data, without VPN access or a database login. They hold counts, states, timestamps and error classes only. They never hold a name, a title, a source ID or a source error text.

Read the summary in the `deploy-dev.yml` run. A failure in this step never fails the deploy. The block is then `null` and the log has a warning.

### `data`

The output of `aiad data-status`. It has one entry per tenant:

- `connectors[]`: `source`, `enabled`, `hasCredentials` (a flag, never the value), `rawRecords` (rows in `raw.record`) and `lastRuns`. `lastRuns` has the newest run of each job type (`backfill`, `incremental`, `reconcile`) with `status`, `endedAt` and, for a failed run, `error` (the exception class; `other` if the stored text is not a class name).
- `jobs`: the number of jobs per kind and state (`queued`, `running`, `done`, `failed`). Kinds are for example `sync.backfill` and `sync.incremental`.
- `tables`: row counts of the raw, core, curated and index tables (`core.document_chunk`).

### `worker`

`state`, `health`, `exitCode` and `restartCount` of the `worker` container. No other field of `docker compose ps` is copied. A `restartCount` that rises between deploys means a restart loop (see "Worker start-up settings"); the deploy still reports `ok`.

### Usual causes of an empty screen

| What you see | Cause | Action |
| --- | --- | --- |
| `enabled: false` | The connector is off. | An Admin enables it with `PUT /api/admin/connectors/{source}`. |
| `enabled: true`, `hasCredentials: false` | The credential is missing. | An Admin stores it on the Data sources page (see "Source credentials"). |
| `enabled: true`, `lastRuns: {}` and no `sync.backfill` job | No backfill was queued. Nothing queues the first backfill. | An Admin calls `POST /api/admin/connectors/{source}/sync`. |
| `sync.backfill` job `queued` | The backfill waits for `BACKFILL_QUIET_HOURS`. | Wait, or change the setting. |
| `lastRuns.backfill.status: failed` | The backfill failed. | Read `error`, then the worker log. |
| `worker.restartCount` rises, `state` is not `running` | The worker restarts in a loop. | Check the AI settings of the worker. |
| `rawRecords` above 0, core tables at 0 | The records did not map to core. | Check the mapping and the `failed` jobs. |
