---
key: AIAD-445
type: task
title: "Project mapping: give the system column of the unlinked table its own
  header (Source, not Source project)"
status: backlog
parent: AIAD-29
labels:
  - frontend
  - risk:low
estimate: S
---
## Goal
The first column of the unlinked table on the project mapping screen shows only the source system badge (MOCO, Jira), but its header is "Source project". A screen reader announces "Source project: MOCO". The column gets its own header, for example `columnSystem: 'Source'`, or the badge and the project name merge into one column, as in the suggestions table.

Source: PR #336 review (APPROVE on eaf04c2d), finding 2 (nit). Requirements: REQ-017, REQ-076 · Not planned in a sprint (nit; no brief).

## Areas likely touched
- `frontend/src/features/mapping/ProjectMapping.tsx` (line 262), `frontend/src/features/mapping/strings.ts` (line 90)
- `frontend/src/features/mapping/mapping.test.tsx` or the project mapping test file

## Acceptance checks
- Given the unlinked table, then the header of the system column names the system, and the project name column keeps its header (REQ-017, REQ-076).

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created from the PR #336 review
