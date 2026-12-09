---
key: AIAD-373
type: task
title: "Build the connect dialog: access and test steps for the API key path"
status: done
parent: AIAD-366
labels:
  - frontend
  - risk:high
  - sprint-2
estimate: M
rank: 322
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/308
---
## Goal
"Connect" on a "Not connected" card opens a four-step dialog. Steps 1 (Access) and 2 (Test) work for MOCO, TeamOS, Jira and HubSpot with an API key, and the Admin needs no console and no IT Operations.

Brief: [docs/tasks/AIAD-373.md](../../tasks/AIAD-373.md) · Requirements: REQ-089, REQ-090, REQ-076, REQ-002 · Risk: risk:high · Estimate: M · Sprint: 2 (rank 322) · Branch: `feat/AIAD-373-connect-dialog` · Approx. lines: 390 · Tokens: ≈1.3M

## Areas likely touched
- `frontend/src/routes/admin/data-sources.tsx`
- `frontend/src/features/data-sources/`
- `frontend/src/components/ui/dialog.tsx`
- `docs/api/openapi.yaml`

## Acceptance checks
- Given each source, when step 1 shows, then only the fields of that source with help text and example show (REQ-089).
- Given a pasted secret, then the field accepts and masks it; "Show" shows it (REQ-089, WCAG 3.3.8).
- Given `example.com` as MOCO address, when the Admin selects "Next", then a plain message shows next to the field and the dialog stays on step 1 (REQ-089).
- End-to-end check: `cd frontend && npm test -- src/features/data-sources`

## Dependencies
- AIAD-369
- AIAD-370
- AIAD-202

## Log
- 2026-12-07 (planner): created
- 2026-12-08 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-08 (frontend-engineer): ready -> in_progress
- 2026-12-08 (frontend-engineer): in_progress -> in_review
- 2026-12-08 (frontend-engineer): PR size over 400 lines accepted as one PR by the Orchestrator on 2026-12-08. Source: the Tech Lead's standing instruction of 2026-12-08 to the Orchestrator session (finish sprint 2 today, decide without waiting for approval). This is not a Tech Lead approval of this PR. The Orchestrator reports it in the sprint status.
- 2026-12-09: in_review -> done
