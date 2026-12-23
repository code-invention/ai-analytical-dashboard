---
key: AIAD-506
type: task
title: "External: register the Atlassian OAuth 2.0 app and set its app secrets
  in each environment (Tech Lead and IT Operations)"
status: ready
parent: AIAD-362
labels:
  - devops
  - external
  - risk:high
estimate: S
---
## Goal
One Atlassian OAuth 2.0 (3LO) app of Code Invention exists with the callback URL of each environment, and its client ID and client secret are in the environment file of each environment.

Brief: [docs/tasks/AIAD-506.md](../../tasks/AIAD-506.md) · Requirements: REQ-097 · Risk: risk:high · Estimate: S

## Areas likely touched
- None (action of the Tech Lead and IT Operations).

## Acceptance checks
- The Tech Lead comments on this item: "registered; secrets set on Dev" (names only). Then the item moves to `done`.

## Dependencies
- AIAD-511

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (orchestrator): 2026-12-17: the Tech Lead registered the Atlassian app. IT Operations reported to the Tech Lead that the three JIRA_OAUTH lines are in .env on Dev (names only). The compose.yaml on the VM does not name them yet. The app is not shared.
- 2026-12-23 (main-session): backlog -> ready (dependencies done)
