---
key: AIAD-470
type: task
title: Add the three NOTION_OAUTH names to deploy/.env.example
status: backlog
parent: AIAD-361
labels:
  - external
  - risk:low
estimate: S
---
## Goal
People add the three names `NOTION_OAUTH_CLIENT_ID`, `NOTION_OAUTH_CLIENT_SECRET` and `NOTION_OAUTH_REDIRECT_URI` to `deploy/.env.example` with a short comment each, so IT Operations knows what to set (ADR-009 item 1). Agents cannot read `.env` files (deny rule), so a person does this. Follow-up of AIAD-384 (PR 387, finding 12). Requirement: REQ-096.

## Areas likely touched
- `deploy/.env.example` (names and comments only, no value).

## Acceptance checks
- Given `deploy/.env.example`, when a person opens it, then it lists the three names with an empty value and a comment that says: client ID and secret are the same in all environments, the redirect URI is one exact URI per environment, and the secret is a secret (REQ-096).
- Given the three values are empty, when an Admin opens the data sources page, then the dialog offers the API key path only (REQ-096).
- Given the PR of this task, when the secret scan runs, then it finds no value (REQ-070).

## Dependencies
- AIAD-384

## Log
- 2026-12-09 (backend-engineer): created
