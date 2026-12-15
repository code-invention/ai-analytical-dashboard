---
key: AIAD-474
type: task
title: Add the missing upload patterns to the design Artifact
status: backlog
parent: AIAD-59
labels:
  - frontend
  - external
  - risk:low
estimate: S
---
## Goal
The design Artifact (`design.url` in `project/project.yaml`) shows the upload patterns that AIAD-199 needs, so the upload screens have a design source. A person who owns the Artifact adds them; agents do not change the Artifact (`engineering-standards` skill: a design change is made in the Artifact first).

Named by the AIAD-199 engineer in PR #399 ("Gaps in the Artifact"). The engineer compared `project/Admin.dc.html` (upload zone, file list), `project/Components.dc.html`, `project/States.dc.html`, `project/Dashboards.dc.html`, `project/AIApp.dc.html` and `project/ds/code-invention/tokens.json`, and used the existing tokens and components only.

No sprint label: the Tech Lead plans it. Owner: the design owner (external).

The missing patterns:
1. A mapping table with an inline name field and an inline type field per column (REQ-047).
2. A warning on a table row: a never-store column that the user keeps (REQ-077; a warning only, no refusal, Tech Lead decision 2026-12-10).
3. The widget source choice: a metric or an uploaded dataset (REQ-049).
4. A file drop zone with drag-and-drop behaviour and its states (REQ-046). Today the upload zone has the dashed-zone look with a labelled file input and no drop handler.

Requirements: REQ-046, REQ-047, REQ-049, REQ-076, REQ-077 · Risk: risk:low · Estimate: S

## Areas likely touched
- The design Artifact only (`project/Admin.dc.html`, `project/Components.dc.html` or `project/States.dc.html`). No repository change.

## Acceptance checks
- Given the Artifact, when a frontend agent reads it, then it shows the four patterns above with their states (default, focus, error, disabled) in the semantic tokens (REQ-076).
- Given the new patterns, when they differ from the screens of PR #399, then the design owner writes the differences as a comment on this item, and the Orchestrator files a frontend bug per difference.

## Dependencies
- AIAD-199

## Log
- 2026-12-10 (planner): created (named in PR #399)
