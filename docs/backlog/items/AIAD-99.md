---
key: AIAD-99
type: task
title: "External: create the restricted agent token (OQ-31, ADR-014)"
status: backlog
parent: AIAD-76
labels:
  - devops
  - risk:high
  - sprint-0
  - external
estimate: S
rank: 10
---
## Goal
Agents use a restricted fine-grained token of `orges-ci` instead of the full login, so that they cannot start or change workflows and the `deploy-prod.yml` actor guard has effect (ADR-014, ADR-010). There is no bot account. Due before Sprint 1.

Brief: [docs/tasks/AIAD-99.md](../../tasks/AIAD-99.md) · Requirements: REQ-064 · Sprint: 0 (before Sprint 1) · Owner: Tech Lead (external)

## Areas likely touched
- GitHub settings of `orges-ci` (fine-grained token) and the agent environment (no repository file)

## Acceptance checks
- A fine-grained token of `orges-ci` exists for the repository `code-invention/ai-analytical-dashboard` only: Contents, Pull requests and Issues read and write; Actions, Checks, Commit statuses and Metadata read; Workflows no access; expiry 90 days or less (ADR-014).
- The agent environment uses this token for `gh` and `git push` (for example `GH_TOKEN`), not the full `orges-ci` login. The token is not in the repository.
- Repository write access is limited to the Tech Lead (Gate 2 decision 1, ADR-010).

## Dependencies
- None.

## Log
- 2026-11-10 (planner): created
