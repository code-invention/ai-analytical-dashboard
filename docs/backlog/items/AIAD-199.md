---
key: AIAD-199
type: task
title: Build the upload and mapping confirmation screens and the dataset widget source
status: in_review
parent: AIAD-58
labels:
  - frontend
  - risk:high
  - sprint-3
estimate: M
rank: 3090
pr: "399"
---
## Goal
Management users upload a file, review and edit the proposed column names and types, drop columns, see never-store warnings, confirm, and pick the dataset as a widget source.

Brief: [docs/tasks/AIAD-199.md](../../tasks/AIAD-199.md) · Requirements: REQ-046, REQ-047, REQ-049 · Sprint: 3 · Branch: `feat/AIAD-199-upload-mapping-ui`

## Areas likely touched
- `frontend/src/routes/uploads.tsx`, `frontend/src/features/uploads/*`
- tests next to the components

## Acceptance checks
- Given a too-large file, when chosen, then a clear message shows (REQ-046).
- Given a proposal, when I edit and confirm, then the mapping saves (REQ-047).
- Given a mapped dataset, when adding a widget, then it is selectable (REQ-049).

## Dependencies
- AIAD-197
- AIAD-180
- AIAD-198

## Log
- 2026-11-10 (planner): created
- 2026-12-09 (planner): brief names the design boards and the accessibility rule under Constraints (sprint-3 planning)
- 2026-12-09: backlog -> ready (dependencies done)
- 2026-12-10 (planner): Tech Lead decision 2026-12-10 (in person): REQ-077. When a user keeps an upload column that is flagged as never-store, the screen shows a warning. AIAD does not refuse the mapping and the screen does not block Confirm (backend: PR #380, `warnings` in the confirm response).
- 2026-12-10 (frontend-engineer): ready -> in_progress
- 2026-12-10 (frontend-engineer): Design source (Tech Lead decision 2026-12-10): design Artifact 920e08f9 (Code Invention UI Design System). Compared: project/Admin.dc.html (D, Document management: dashed upload zone, file list, progress bar, status pill), project/Components.dc.html (forms and validation: label, aria-invalid, error text with symbol; table; badge), project/States.dc.html (loading, empty, error, dashed empty zone), project/Dashboards.dc.html (widget editor), project/AIApp.dc.html, project/ds/code-invention/tokens.json. Built with the existing semantic tokens and components. Gaps: the Artifact shows no per-column mapping table with inline name and type fields, no never-store warning on a table row, and no widget source choice; I use the form pattern, the table pattern and the warning badge/alert pattern. The proposal API returns no sample rows, so none are shown.
- 2026-12-10 (frontend-engineer): in_progress -> in_review
- 2026-12-10 (frontend-engineer): Orchestrator decision 2026-12-10: depends on AIAD-198 for GET /api/datasets; merges after PR #398
