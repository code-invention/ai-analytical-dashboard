---
key: AIAD-472
type: task
title: Choose the mail server and the alert addresses for the failed-sync email
  (parked by the Tech Lead 2026-12-10)
status: backlog
parent: AIAD-75
labels:
  - devops
  - external
  - risk:low
estimate: S
---
## Goal
The Tech Lead and IT Operations choose an EU mail service and the alert addresses, so the failed-sync email of AIAD-209 can go on. Until then the email is off: the worker sends no email while `SMTP_HOST`, `ALERT_EMAIL_TO` or `ALERT_EMAIL_FROM` is empty (AIAD-209 code).

Parked by the Tech Lead on 2026-12-10 ("not important for now"). No sprint label. The Tech Lead plans it.

Requirements: REQ-063 · Risk: risk:low (settings only; no code change) · Estimate: S · Owner: Tech Lead and IT Operations (external)

The six settings (values only in the `.env` file of each stack on the VM, never in the repository, a prompt or a log):
- `SMTP_HOST`: the host of the EU mail service.
- `SMTP_PORT`: the port; empty means the default port of the mode.
- `SMTP_USER` and `SMTP_PASSWORD`: the account of the service. `SMTP_PASSWORD` is a secret.
- `ALERT_EMAIL_FROM`: the sender address.
- `ALERT_EMAIL_TO`: the address of IT Operations that gets the alerts.

## Areas likely touched
- No repository change. If the names are missing in `deploy/.env.example`, a person adds them with an empty value (agents cannot read `.env` files).

## Acceptance checks
- Given the choice, when it is recorded on this item, then it names the mail service, its EU data location and the two addresses (no password) (REQ-063).
- Given the six values in the `.env` file of the Dev stack, when one connector fails three times within an hour, then IT Operations gets one email with tenant, source and error class only (REQ-063, AIAD-209).

## Dependencies
- AIAD-209

## Log
- 2026-12-10 (planner): created
