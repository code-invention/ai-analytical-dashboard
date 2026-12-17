---
key: AIAD-508
type: task
title: "Jira OAuth in the dialog: site choice and sign-in texts"
status: done
parent: AIAD-362
labels:
  - frontend
  - risk:high
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/436
---
## Goal
An Admin connects Jira with "Connect with Jira": sign in, approve the site, done. When the access covers two or more sites, step 2 asks for the site first. The Admin types no site address, no email and no token.

Brief: [docs/tasks/AIAD-508.md](../../tasks/AIAD-508.md) · Requirements: REQ-097, REQ-089, REQ-076 · Risk: risk:high · Estimate: S · Branch: `feat/AIAD-508-connect-with-jira` · Approx. lines: 150

## Areas likely touched
- `frontend/src/features/data-sources/` (`ConnectDialog.tsx`, `connect.ts`, `connect-strings.ts`, `api.ts`, tests), `frontend/e2e/`.

## Acceptance checks
- Given an environment with the Jira app settings, then step 1 for Jira offers "Connect with Jira" first and "Use an API key instead", and the help text has the two sentences (REQ-097, REQ-089).
- Given a return with one site, then step 2 shows the address of the site and runs the test (REQ-097).
- Given a return with two sites, then step 2 shows the choice, saves the selected site and then runs the test (REQ-097).
- Given the site choice, then a keyboard user reaches each option, and the focus moves to the heading of the step (REQ-076).
- Given the API key path, then the three fields of today show, and their tests pass with no change in their expectations (REQ-089).
- End-to-end check: `cd frontend && npm test -- src/features/data-sources`

## Dependencies
- AIAD-507
- AIAD-494

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (orchestrator): backlog -> in_progress
- 2026-12-17 (orchestrator): in_progress -> in_review
- 2026-12-17 (orchestrator): in_review -> done
