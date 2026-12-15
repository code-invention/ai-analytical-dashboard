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

- Given the VM of each environment, when IT Operations sets `NOTION_OAUTH_CLIENT_ID`, `NOTION_OAUTH_CLIENT_SECRET` and `NOTION_OAUTH_REDIRECT_URI` in `/opt/stacks/aiad-<env>/.env` and runs the deploy, then `api` and `worker` read them (`deploy/compose.yaml` passes them since AIAD-384; an unset value gives an empty value and the stack still starts) and `oauthAvailable` is true for TeamOS (REQ-096).

## Every step for the person (the values reach the VM only through the `.env` file of each stack)
1. In the Notion integration settings, register one public integration with the redirect URI `https://<environment host>/api/admin/connectors/teamos/oauth/callback` per environment (ADR-009 item 1; AIAD-380). Capabilities: read content only.
2. Add the three names to `deploy/.env.example` (this item).
3. IT Operations writes the three values into `/opt/stacks/aiad-<env>/.env` (client ID and secret: the same in all environments; redirect URI: one per environment). No GitHub secret and no workflow carries them; `.github/workflows/` and `deploy/deploy.sh` need no change.
4. Deploy, then check that the data sources page offers the Notion sign-in.
5. Ask IT Operations to confirm that the ingress (nginx-proxy) access log does not hold the query string of the callback path (review of PR 387: the web and api logs are covered in the repository; the ingress is outside it).

## Dependencies
- AIAD-384

## Log
- 2026-12-09 (backend-engineer): created
- 2026-12-10 (planner): Planner round 3 (2026-12-10): the check that the ingress proxy does not log the query string of the OAuth callback path stays on this item (step 5 of "Every step for the person"); no separate item. Add it as an acceptance check: given the VM of each environment, when IT Operations reads the ingress access log after a Notion sign-in, then the log line of `/api/admin/connectors/teamos/oauth/callback` holds no `code` and no `state` value (REQ-096, review of PR 387).
