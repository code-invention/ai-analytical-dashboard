# Alerts and reports

Status date: 2026-12-15.

## 1. Summary

| Name | Trigger | Receiver | Status in code |
|---|---|---|---|
| Failed-sync mail | A sync run ends with an error | `ALERT_EMAIL_TO` | Implemented (AIAD-209) |
| Backup failure mail | A step of `backup.sh` fails | `BACKUP_ALERT_EMAIL` | Implemented (AIAD-215) |
| Freshness report | An operator runs `aiad freshness-report` | Operator, from stdout | Command only. No schedule. No mail. |
| Health endpoint | A probe calls `GET /health` | An uptime monitor | Endpoint exists. No monitor config in the repository. |
| Monthly uptime report (REQ-074) | Month end | IT Operations | Not implemented |
| Disk at 80% (REQ-063) | Disk use | IT Operations | Not in the repository. Host monitoring (architecture, section 10) |
| Container restart (REQ-063) | A restart | IT Operations | Not in the repository. Host monitoring (architecture, section 10) |
| AI usage or cap alert | Not defined | Not defined | Not implemented |

No alert code sends mail except `backend/src/aiad/sync/alerts.py` and `deploy/backup.sh`.

## 2. Failed-sync mail (AIAD-209)

Trigger:
- `record_run` in `backend/src/aiad/sync/runs.py` closes a run with an error. A cancel at shutdown does not count.
- A reconcile stop counts too. `MassDeleteStopped` is raised inside `record_run` (`reconcile.py`). The mail is sent for it.

Receiver: `ALERT_EMAIL_TO`. The sender is `ALERT_EMAIL_FROM`.

Content:
- Subject: `AIAD sync failed: <tenant> / <source>`.
- Body: tenant, source and error class. No record content and no error message text (REQ-077).

Limit: one mail for each tenant and source each hour. The table `app.alert_log` holds the claim (migration `0055`). A failed send marks the row `failed`. The next failure sends again.

Active only when `SMTP_HOST`, `ALERT_EMAIL_TO` and `ALERT_EMAIL_FROM` are all set. Otherwise the worker logs `alert_email_not_configured` at the first failed sync after each start.

Mail transport (`alerts.py`):
- Port 465: implicit TLS.
- Other ports: STARTTLS when the server offers it. A login without STARTTLS is refused.
- The whole send stops after 30 seconds.

Error classes:

| Class | Meaning | Response |
|---|---|---|
| `SourceAccessRejected` | The source answered 401 or 403 (`runs.py`) | The Admin stores the access again on the Data sources page |
| `SourceAccessEnded` | The provider ended a sign-in access and refused the refresh (`sync/oauth_tokens.py`) | The Admin selects "Manage", then "Replace access", and signs in again. See `../runbook.md`, "An access that ended" |
| `MassDeleteStopped` | A reconcile would delete more than `RECONCILE_MAX_DELETE_PERCENT` of the rows | Check the source first: a wrong database ID, lost integration access or a deselected Jira project. Then see `../runbook.md`, "Mass-delete guard" |
| Other class name | The exception class of the failed run | Follow the steps below |

Response steps:
1. Note the tenant, the source and the error class from the mail.
2. Read the run status: `docker compose run --rm -T migrate aiad data-status`. Check `lastRuns` for the source. For the user and `IMAGE_TAG`, see `README.md`, "How to run a `docker compose` command on the VM".
3. Read the worker log: `docker compose logs worker`. Look for `alert_email_failed`, `alert_log_failed` and `reconcile_stopped`.
4. For an error class not in the table, give the class, the tenant, the source and the time to the delivery team.

## 3. Backup failure mail (AIAD-215)

Trigger: `deploy/backup.sh` exits with a non-zero code. The mail names the failed step.

Receiver: `BACKUP_ALERT_EMAIL`.

Content:
- Subject: `AIAD backup failed (<YYYYMMDD>)`.
- Body: the backup date and the failed step. It says to read the host log.

Limit: one mail for each failed run. When `BACKUP_ALERT_EMAIL` is not set, the backup fails at step `settings` and the script sends no mail. Only the host log shows it. A backup that never starts sends no mail: check the log each week.

Steps: `settings`, `dump`, `uploads`, `upload`, `retention` and `done`. If `mail` fails, the script logs `backup: alert mail failed`. Then no mail reaches IT Operations. Check the host log.

Response: see the table "Common failures" in `backup-restore.md`.

## 4. Freshness report (AIAD-210, REQ-075)

Command, run in the `migrate` service because it reads as `aiad_owner`:

```
docker compose run --rm -T migrate aiad freshness-report --week <YYYY-Www>
```

Rules (`backend/src/aiad/sync/freshness_report.py`):
- A polled source is fresh for an hour when a successful backfill or incremental run ended less than 60 minutes before that hour started.
- The target is 95% of the 168 hours of the week.
- The deletion age is the age of the newest successful reconcile at the end of the week.

Output: one line for each enabled connector. Tenants appear as `tenant-1`, `tenant-2`, and so on. No tenant name is printed.

Exit codes: `0` when every source meets 95%. `1` when one source does not. `2` for a week value that is not valid.

No code runs this command on a schedule. No code sends its output by mail. The team runs it by hand. The repository does not show who runs it.

## 5. Health endpoint and uptime

`GET /health` (`backend/src/aiad/health.py`):
- `200` when `SELECT 1` on the database answers within 2 seconds.
- `503` otherwise.
- The body is `{"status":"ok"}` in both cases.

The `web` container proxies `/health` to `api` (`deploy/README.md`).

Rate limit: `web` limits outside calls to `/health` to 10 requests per second, with a burst of 20 (`frontend/nginx.conf`). A `429` means throttled, not down. Do not alert on one `429`.

Uptime monitor: architecture, section 10, says an uptime check runs on each `/health`. For Dev and Staging it runs from the office network. The repository has no monitor config.

Monthly uptime report (REQ-074): not implemented. No code computes it. The target is at least 99% of business hours (Monday to Friday, 08:00 to 18:00 CET) with `/health` at `200`.

## 6. Disk and container restart (REQ-063)

Not implemented in the repository. Architecture, section 10, gives these checks to IT Operations host monitoring:
- Disk at 80% or more.
- Container restarts (Docker events).

REQ-063 does not name a channel. Open item OQ-27.

Data point, not an alert: the deploy summary shows `worker.restartCount` and `worker.state` (AIAD-315). A rising restart count means a restart loop. See `../runbook.md`, "Data status in the deploy summary".

## 7. AI usage and caps

Not implemented as an alert. No code sends mail for AI usage or AI caps. The Admin API has routes for AI usage and AI caps (`main.py`). No requirement ID for an alert on usage or caps was found.

