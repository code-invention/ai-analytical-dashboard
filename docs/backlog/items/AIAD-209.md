---
key: AIAD-209
type: task
title: Email IT Operations on failed sync runs, at most once per connector per hour
status: done
parent: AIAD-75
labels:
  - backend
  - risk:high
  - sprint-3
estimate: S
rank: 3190
pr: "407"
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
- 2026-12-10 (backend-engineer): Decision: the worker tests that build settings with SimpleNamespace (test_worker.py, test_job_request_id.py) now carry the six mail fields (empty). Reason: alert_config reads typed Settings; a strict read fails fast on a missing field, and the stubs should mirror the real Settings. The code was not made lenient with getattr.
- 2026-12-10 (backend-engineer): Decision (Tech Lead 2026-12-10, mail setup on hold): the code merges with mail OFF. While SMTP_HOST, ALERT_EMAIL_TO or ALERT_EMAIL_FROM is empty, alert_config returns None, notify_failed_sync sends nothing, writes no alert_log row, logs alert_email_not_configured once and never raises. Tests: test_req063_without_alert_settings_nothing_is_sent_and_it_logs_once and test_req063_empty_mail_settings_turn_alerts_off (default and blank Settings).
- 2026-12-10 (orchestrator): in_progress -> in_review
- 2026-12-10 (orchestrator): Orchestrator: PR #407 opened by the main session after AIAD-208 (PR #404) merged. The branch merged the final AIAD-208 head (dd2e69a5) before development (squash conflicts in config.py, test_worker.py and architecture.md resolved with this branch's side, a superset of the merged 208 tree). Migration 0055, down_revision 0054. Mail stays off at merge (Tech Lead 2026-12-10).
- 2026-12-10 (backend-engineer): Fix round 1 decision: port 465 uses SMTP_SSL and never calls STARTTLS; the plain path uses STARTTLS whenever offered and fails the send (no clear-text login) when a user is set and STARTTLS is missing.
- 2026-12-10 (backend-engineer): Fix round 1 decision: the whole send is bounded by asyncio.wait_for (SEND_DEADLINE_SECONDS = 30; the 15 s stays per socket operation). A timeout marks the row failed so the next failure retries. A cancel during the send marks the row failed (shielded) and then propagates: cancellation is honoured, the run row is already closed with the job's own error before the alert starts, so no row stays pending for an hour.
- 2026-12-10 (backend-engineer): Fix round 1 decision: AlertConfig.password is field(repr=False) (REQ-070), tested. Mail stays OFF at merge: no deploy file change.
- 2026-12-10 (orchestrator): Bot review APPROVE on e7f255c4 (PR #407, review 2). Orchestrator decisions under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md), not taken by the Tech Lead in person: (1) all findings of review 1 fixed (SMTP 465 without STARTTLS, STARTTLS required with a login, 30 s send deadline, password not in repr, cancel test, runbook entry); (2) merged with the four low findings of review 2 open, because mail ships OFF (Tech Lead 2026-12-10). Follow-ups for the planner, before IT Operations switch the mail on: (a) a database error in the shielded mark during a cancel swallows the CancelledError (alerts.py:136-139); (b) a timed-out send can still deliver after the 30 s deadline (the thread keeps running), so two mails in one hour are possible, and docs/architecture.md:604 'the whole send stops after 30 s' is not true; (c) 0055 comment 'no other role reads it': aiad_curated_owner has SELECT by default privileges (RLS hides the rows); add it to the REVOKE; (d) test that a claim or mark database error still ends the run with its own error. Tech Lead check lines: migration 0055 (app.alert_log, forced RLS, aiad_worker only); about 650 lines accepted; with mail on, STARTTLS uses full certificate checks, so a relay with a self-signed certificate fails every send.
- 2026-12-10 (orchestrator): in_review -> done
