---
key: AIAD-504
type: task
title: "External: register the HubSpot app and set its app secrets in each
  environment (Tech Lead and IT Operations)"
status: in_progress
parent: AIAD-362
labels:
  - devops
  - external
  - risk:high
estimate: S
---
## Goal
One HubSpot app of Code Invention exists with the redirect URL of each environment, and its client ID and client secret are in the environment file of each environment.

Brief: [docs/tasks/AIAD-504.md](../../tasks/AIAD-504.md) · Requirements: REQ-097 · Risk: risk:high · Estimate: S

## Areas likely touched
- None (action of the Tech Lead and IT Operations).

## Acceptance checks
- The Tech Lead comments on this item: "registered; secrets set on Dev" (names only). Then the item moves to `done`.

## Dependencies
- AIAD-511

## Log
- 2026-12-17 (main-session): created
- 2026-12-22 (main-session): backlog -> in_progress
- 2026-12-22 (main-session): 2026-12-22: the Tech Lead registered the HubSpot app with the HubSpot command-line tool (project with private distribution and OAuth, the four scopes, the Dev redirect URL); the main session ran the upload after the Tech Lead's sign-in. Open: the three HUBSPOT_OAUTH settings on Dev, and the three names in deploy/.env.example (person only).
