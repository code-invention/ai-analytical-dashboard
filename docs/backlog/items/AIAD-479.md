---
key: AIAD-479
type: task
title: "External: confirm the EU region of every hosting, backup and AI endpoint
  and decide on GitHub, ghcr.io and Entra ID (REQ-079)"
status: backlog
parent: AIAD-91
labels:
  - devops
  - risk:high
  - sprint-3
  - external
estimate: S
---
## Goal
Requirements: REQ-079 · Owner: IT Operations and the Tech Lead (external) · No brief: the Orchestrator moves this item by hand.

Work for people (IT Operations and the Tech Lead), not for agents. AIAD-221 documented every hosting, backup and AI endpoint with its region in `docs/architecture.md` section 17. REQ-079 requires each hosting and backup endpoint to be in the EU. The list shows gaps:
- Not EU: GitHub (repository, Actions) and ghcr.io (images) are global services; Microsoft Entra ID is not documented as EU.
- Unknown: Docker Hub, Let's Encrypt.
- EU stated, endpoint not named: backup storage, alert mail host.
- Not set on any environment: the Azure OpenAI fallback region.

Source: Tech Lead decision 2026-12-10 on PR #409 review finding 7: merge the AIAD-221 docs and close AIAD-221; track the REQ-079 confirmation here, before Gate 4.

## Areas likely touched
- `docs/architecture.md` section 17 (update the regions when confirmed)

## Acceptance checks
- Given the backup storage and the alert mail host, when IT Operations names the endpoint and its region, then section 17 lists them and each is in the EU.
- Given GitHub, ghcr.io and Entra ID, when the Tech Lead decides, then each is either recorded as an accepted exception (change request or ADR) or replaced.
- Given Docker Hub and Let's Encrypt, when the region is checked, then section 17 shows it.

## Dependencies
- AIAD-221

## Log
- 2026-12-10 (orchestrator): created
