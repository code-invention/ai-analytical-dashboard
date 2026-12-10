---
key: AIAD-209
type: task
title: Email IT Operations on failed sync runs, at most once per connector per hour
status: ready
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
- 2026-12-10 (planner): Tech Lead decision 2026-12-10 (in person): the mail setup is on hold ("not important for now"). The code merges with mail off: the worker sends no email while SMTP_HOST, ALERT_EMAIL_TO or ALERT_EMAIL_FROM is empty. The choice of the mail server and the alert addresses is a separate external item without a sprint label (planner round 3 of 2026-12-10).
