---
key: AIAD-502
type: task
title: "External: register the Asana app and set its app secrets in each
  environment (Tech Lead and IT Operations)"
status: done
parent: AIAD-489
labels:
  - devops
  - external
  - risk:high
estimate: S
---
## Goal
One Asana app of Code Invention exists with the redirect URL of each environment, and its client ID and client secret are in the environment file of each environment.

Brief: [docs/tasks/AIAD-502.md](../../tasks/AIAD-502.md) · Requirements: REQ-099 · Risk: risk:high · Estimate: S

## Areas likely touched
- None (action of the Tech Lead and IT Operations).

## Acceptance checks
- The Tech Lead comments on this item: "registered; secrets set on Dev" (names only). Then the item moves to `done`.

## Dependencies
- AIAD-511

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (orchestrator): 2026-12-17: IT Operations added the ASANA_OAUTH lines to .env on Dev. The compose.yaml on the VM does not name them yet, so the containers do not get them until IT Operations copies the new file.
- 2026-12-17 (orchestrator): The settings are on Dev and the Tech Lead signed in with the registered app.
- 2026-12-17 (orchestrator): backlog -> done
