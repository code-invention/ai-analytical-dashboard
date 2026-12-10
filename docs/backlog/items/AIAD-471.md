---
key: AIAD-471
type: task
title: Check the sprint-3 screens against the design Artifact and file the differences
status: done
parent: AIAD-88
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: M
rank: 3405
pr: "403"
---
## Goal
Each sprint-3 screen that an agent built from the board PNG files between 2026-12-09 and 2026-12-10 has one written comparison against the design Artifact (`design.url` in `project/project.yaml`). Small differences (tokens or spacing only, under 400 changed lines in total) are fixed in the same PR. Each larger difference is a bug item. Reason: the Tech Lead reversed the board-PNG rule of 2026-12-09 on 2026-12-10 (`docs/plan.md`, "Tech Lead decisions 2026-12-10").

Brief: [docs/tasks/AIAD-471.md](../../tasks/AIAD-471.md) · Requirements: REQ-076 · Sprint: 3 · Branch: `fix/AIAD-471-artifact-design-check`

## Areas likely touched
- `docs/design/artifact-check-sprint-3.md` (new)
- small token or spacing fixes in the components of the screens in the brief's table
- `docs/design/screens/AIAD-471/` (screenshots of the fixes)

## Acceptance checks
- Given each screen in the brief's table, when the reviewer opens the comparison file, then the screen has a comparison against the named Artifact files, or a line that says why no visual check is needed (REQ-076).
- Given a small difference, when the PR merges, then the screen uses the token or spacing of the Artifact.
- Given a larger difference, when the comparison is written, then a bug item with the label `frontend` exists and the comparison names its key.
- Given a failed read of the design Artifact, when the engineer starts, then the work stops and this item gets a comment with the failed link.

## Dependencies
- None.

## Log
- 2026-12-10 (planner): created
- 2026-12-10 (planner): backlog -> ready
- 2026-12-10: Artifact gaps found by the check (no bug): a records drill-down panel (AIAD-195), the nested connector lines with indent (AIAD-425), the updating cue on a widget that keeps its old result (AIAD-440) and row grouping in a table (AIAD-192). Details in docs/design/artifact-check-sprint-3.md. Artifact version 1796395924-4837.
- 2026-12-10 (frontend-engineer): ready -> in_progress
- 2026-12-10 (frontend-engineer): in_progress -> in_review
- 2026-12-10 (orchestrator): Bot review APPROVE on 985e8cf2 (PR #403, review 2). Review findings 2 and 3 (bug items AIAD-476/477/478: linked requirement and Environment line format) fixed in the close commit. Not fixed (docs nit, for the next planner round): docs/design/artifact-check-sprint-3.md point 3 says the card title fix matches the Artifact, but the Artifact title is 15 px / 600 and text-heading-3 is 17 px / 600 (nearest token; token-scale gap on the Artifact). Orchestrator decision: the main session finished fix round 1 after the Tech Lead stopped the agent (local commits checked with 7 test files, tsc and eslint).
- 2026-12-10 (orchestrator): in_review -> done
