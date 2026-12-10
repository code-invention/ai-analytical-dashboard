---
key: AIAD-209
type: task
title: Email IT Operations on failed sync runs, at most once per connector per hour
status: in_progress
parent: AIAD-75
labels:
  - backend
  - risk:high
  - sprint-3
estimate: S
rank: 3190
---
## Goal
The worker sends an email through the EU mail service (`SMTP_*`, `ALERT_EMAIL_*`) when a sync run fails, with tenant, source and error class and no record content, and records it in `app.alert_log`.

Brief: [docs/tasks/AIAD-209.md](../../tasks/AIAD-209.md) · Requirements: REQ-063 · Sprint: 3 · Branch: `feat/AIAD-209-failed-sync-alerts`

## Areas likely touched
- `backend/src/aiad/sync/alerts.py`
- `backend/migrations/versions/<NNNN>_alert_log.py` (new; `<NNNN>` is the next free revision; `/sprint` gives the number in the delegation message)
- `backend/tests/sync/test_alerts.py`

## Acceptance checks
- Given three failures of one connector within an hour, when they end, then one email is sent (REQ-063).
- Given the email, when read, then it holds tenant, source and error class only.

## Dependencies
- AIAD-138

## Log
- 2026-11-10 (planner): created
- 2026-11-10 (orchestrator): risk:medium -> risk:high (PR #6 review round 1: data migration, personal data or production config)
- 2026-12-09 (planner): fixed migration number replaced with the next free revision; approval wording updated to the code-host merge checklist (ADR-014 as amended) (sprint-3 planning)
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (orchestrator): Decision 2026-12-09 (Orchestrator under the standing instruction): (1) one row per (tenant, source) in app.alert_log, claimed with one atomic upsert on the primary key; the window is a sliding hour, not a clock-hour bucket, so two failures at 10:59 and 11:01 send one mail. (2) A failed SMTP send marks the row 'failed' and the next failure retries (release). A 'pending' claim blocks other workers; a crash between claim and send holds the alert for up to one hour. (3) Alerts live in the failed-run path of record_run (sync/runs.py) through a module-level config set at worker start; nothing is sent when SMTP_HOST, ALERT_EMAIL_TO or ALERT_EMAIL_FROM is empty, and it logs once. (4) Added settings smtp_host, smtp_port, smtp_user, smtp_password, alert_email_to, alert_email_from (names already in compose and .env.example); no new runtime dependency (smtplib). A login always uses STARTTLS; port 465 uses TLS. (5) The worker role gets SELECT, INSERT, UPDATE with RLS policies like app.source_budget; aiad_app has no grant. (6) Cancelled runs (shutdown) send no alert.
- 2026-12-10 (planner): Tech Lead decision 2026-12-10 (in person): the mail setup is on hold ("not important for now"). The code merges with mail off: the worker sends no email while SMTP_HOST, ALERT_EMAIL_TO or ALERT_EMAIL_FROM is empty. The choice of the mail server and the alert addresses is a separate external item without a sprint label (planner round 3 of 2026-12-10).
