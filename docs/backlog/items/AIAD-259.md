---
key: AIAD-259
type: task
title: "External: link Staging login (tenant group map) after the first release
  to main"
status: backlog
parent: AIAD-62
labels:
  - devops
  - risk:high
  - sprint-1
  - external
estimate: S
rank: 1540
---
## Goal
Work for IT Operations; no agent work. Users can sign in on Staging. Staging deploys from `main`, and `main` has only the initial commit, so Staging has no login code yet. Follow-up of AIAD-257 (Dev).

## Steps (IT Operations, after the first release PR development -> main is merged and Staging is deployed)
1. Check that the groups claim of the AIAD (Dev + Staging) app registration also covers the Staging redirect URI.
2. On the Staging stack, run `docker compose run --rm migrate aiad tenant-groups set code-invention <management|admin> <group-object-id>` for each group (backend/README.md, "Entra group map").

Do not record group object IDs or account names in the repository.

## Acceptance checks
- The Tech Lead signs in on Staging and sees the app, not /no-access.

## Dependencies
AIAD-257 (done). The first release to main.

## Log
- 2026-11-24 (orchestrator): created
