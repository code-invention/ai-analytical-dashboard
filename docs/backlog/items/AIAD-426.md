---
key: AIAD-426
type: task
title: "External: Tech Lead decides the link target of the Admin empty state on
  the Clients page (REQ-030)"
status: done
parent: AIAD-42
labels:
  - frontend
  - risk:low
  - sprint-3
  - external
estimate: S
rank: 2923
---
## Goal
The Tech Lead decides if the Admin empty state of the Clients page meets REQ-030 with its link to the Data sources page, or if the link must open the "Review clients" step itself. This is a question, not a bug: the build follows the brief.

Facts:
- REQ-030 (`docs/requirements.md`, about line 556): for a tenant without AIAD clients, the Admin empty state links "to the 'Review clients' step on the Data sources page (REQ-093)".
- The brief `docs/tasks/AIAD-376.md` (line 18) says "add the link to the Data sources page". PR #304 follows the brief: `frontend/src/routes/clients/index.tsx` (about line 78) links to `/admin/data-sources` with the text "Open Data sources".
- The "Review clients" step is one link per source card ("Review clients (n)", TeamOS and HubSpot), to `/admin/data-sources/<source>/review-clients`. A tenant can have zero, one or two such sources.

Options:
- (a) Accept the current link. The Data sources page shows the step on each card. Recommended: no change, and no doubt when two sources can be reviewed.
- (b) Link to the review page when exactly one source can be reviewed; else link to the Data sources page. About 40 changed lines with tests.
- (c) Change the REQ-030 criterion to "a link to the Data sources page".

Requirements: REQ-030, REQ-093 · Risk: risk:low · Estimate: S · Sprint: 3 (main session 2026-12-09, under the Tech Lead's standing authority; the Tech Lead can move it) · Owner: Tech Lead (external)

Source: PR #304 review, round 2 finding 1 and its `Tech Lead check:` line.

## Areas likely touched
- The decision is a comment on this item. For (b), the Orchestrator files a frontend task. For (c), a change request updates `docs/requirements.md`.

## Acceptance checks
- The Tech Lead's choice is recorded on this item.

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (orchestrator): Decision 2026-12-09: option (a), accept the current link to the Data sources page; no code change. Taken by the Orchestrator with its recommendation, under the Tech Lead's standing instruction of 2026-12-09 (decide without waiting). The Tech Lead can reopen this item.
- 2026-12-09 (orchestrator): backlog -> done
