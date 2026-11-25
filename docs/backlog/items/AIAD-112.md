---
key: AIAD-112
type: task
title: "External: fill Dev and Staging .env from deploy/.env.example and install
  deploy.sh"
status: in_progress
parent: AIAD-82
labels:
  - devops
  - risk:high
  - sprint-1
  - external
estimate: S
rank: 1090
---
## Goal
IT Operations copies `deploy/compose.yaml` and `deploy/deploy.sh` to `/opt/stacks/aiad-dev` and `/opt/stacks/aiad-staging`, fills `.env` (mode 600), sets the forced commands and runs the Dev `api` → Staging `db` connection test.

Brief: [docs/tasks/AIAD-112.md](../../tasks/AIAD-112.md) · Requirements: REQ-070, REQ-084 · Sprint: 1 · Owner: IT Operations (external)

## Areas likely touched
- VM `/opt/stacks/aiad-<env>/`

## Acceptance checks
- `.env` mode 600, owner the deploy user (REQ-070).
- The Dev `api` container cannot connect to the Staging `db` (REQ-084).
- The forced command runs `deploy.sh` only.
- The installed `compose.yaml` and `deploy.sh` (root-owned in `/usr/local/bin`) are the repository versions, reviewed by IT Operations (AIAD-110, IT Operations contract of 2026-11-11 (AIAD-100)).

## Dependencies
- AIAD-108
- AIAD-110
- AIAD-100

## Log
- 2026-11-10 (planner): created
- 2026-11-11: installed compose.yaml and deploy.sh pull by digest (ADR-014, PR #8 review round 3)
- 2026-11-11: Tech Lead 2026-11-11: keep the IT Ops contract (AIAD-100) for Dev and Staging: deploy <sha>, IMAGE_TAG; only Production by digest (AIAD-231)
- 2026-11-16: IT Operations reported Dev and Staging ready (stack folders, .env mode 600, aiad-deploy forced command, ghcr login, edge network); open: OpenAI values from the Tech Lead, the Dev api to Staging db check and the confirmation PR. Key format given to IT Operations: CREDENTIALS_ENCRYPTION_KEY is 32 random bytes, base64 with padding (ADR-009 amendment).
- 2026-11-16: IT Operations (2026-11-16): OpenAI EU projects 'AIAD Dev' and 'AIAD Staging' (data and inference residency Europe), own service-account key and monthly budget each; OPENAI_PROJECT_ID set; OPENAI_BASE_URL is the EU endpoint. Model rows stay empty until AIAD-144. Tech Lead keeps EU (ADR-005 amendment).
- 2026-11-17 (claude-code): backlog -> ready (dependencies done)
- 2026-11-17 (claude-code): ready -> in_progress
- 2026-11-17 (claude-code): IT Operations (2026-11-17): AI_PROVIDER=openai, the three model values and AI_PRICE_TABLE are in the Dev and Staging .env; docker compose config shows valid JSON; store=false embeddings test on Dev returned 200. Open: Dev api to Staging db check and the confirmation PR.
- 2026-11-23 (tech-lead): IT Operations confirmed the Entra and session values in the Dev and Staging .env files: ENTRA_TENANT_ID, ENTRA_CLIENT_ID, ENTRA_CLIENT_SECRET, ENTRA_REDIRECT_URI, SESSION_SECRET (separate per environment), SESSION_ABSOLUTE_HOURS=8 and SESSION_IDLE_MINUTES=60. Both redirect URIs are registered in Entra (Web platform). The client secret expires on 2027-11-16; IT Operations must rotate it before that date.
- 2026-11-25 (planner): Tech Lead request 2026-11-25 (AIAD-261, Step 5): check the Dev and Staging .env for secret lines of the form KEY=<spaces># ... (Compose reads the value as '# ...'). Command, counts only: grep -cE '^[A-Z0-9_]+=[[:space:]]*#' /opt/stacks/aiad-dev/.env /opt/stacks/aiad-staging/.env. Expected 0 each; fix before AIAD-261 merges, because the app then refuses such values.
- 2026-11-25: AIAD-261 step 5 (2026-11-25): IT Ops found 2 '#'-placeholder lines per VM .env (AZURE_OPENAI_API_KEY, SMTP_PASSWORD) and set both to empty with the comment on its own line; recheck: aiad-dev 0, aiad-staging 0. SMTP_PASSWORD gets a real value when OQ-27 picks the mail service.
