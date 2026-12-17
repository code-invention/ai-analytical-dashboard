---
key: AIAD-500
type: task
title: Asana card, connect with an access token, Manage and the Asana name on
  the mapping screens
status: done
parent: AIAD-488
labels:
  - frontend
  - risk:medium
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/434
---
## Goal
The Data sources page shows the Asana card. An Admin connects Asana with a personal access token, selects the projects, starts the first import and manages the source. The mapping screens show the name "Asana".

Brief: [docs/tasks/AIAD-500.md](../../tasks/AIAD-500.md) · Requirements: REQ-098, REQ-088, REQ-089, REQ-095, REQ-017, REQ-076 · Risk: risk:medium · Estimate: M · Branch: `feat/AIAD-500-asana-card-and-connect` · Approx. lines: 350

## Areas likely touched
- `frontend/src/features/data-sources/` (`api.ts`, `DataSources.tsx`, `strings.ts`, `SourceLogo.tsx`, `connect.ts`, `connect-strings.ts`, `sync-strings.ts`, `manage.ts`, `ManagePanel.tsx`, tests), `frontend/src/assets/sources/` (`asana.svg`, `README.md`), `frontend/src/features/mapping/` (`strings.ts`, `SourceTag.tsx`), `frontend/e2e/`.

## Acceptance checks
- Given the Data sources page, then the Asana card shows between Jira and HubSpot with the logo, the kind "Work management" and, without access, the line "Imports projects and tasks." (REQ-098, REQ-088).
- Given step 1 for Asana, then it shows one token field with its help text, paste works, and "Show" shows the value (REQ-089, REQ-076).
- Given a passed test, then steps 3 and 4 work as for Jira: the project choice of AIAD-499, then the first import (REQ-098).
- Given a connected Asana source, then the card shows the counts for projects and tasks, and "Manage" offers "Change what to sync" (REQ-088, REQ-095).
- Given an Asana project on the project mapping screen, then its source tag says "Asana" with the Asana logo (REQ-017).
- Given the end-to-end test with a mocked API, then an Admin goes from "Connect" to "First import running" for Asana in Chromium and Firefox.
- End-to-end check: `cd frontend && npm test -- src/features/data-sources src/features/mapping`

## Dependencies
- AIAD-497
- AIAD-499

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (orchestrator): backlog -> in_progress
- 2026-12-17 (orchestrator): in_progress -> in_review
- 2026-12-17 (orchestrator): in_review -> done
