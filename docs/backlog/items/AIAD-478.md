---
key: AIAD-478
type: bug
title: Destructive confirm steps use the primary button, not the danger button,
  on the data source screens
status: backlog
parent: AIAD-360
labels:
  - frontend
  - risk:low
---
Environment: dev; commit 54766afb (design check AIAD-471, Artifact version 1796395924-4837).

## Steps to reproduce
1. Open a connected data source, choose Manage, then start "Remove the data" (and the Jira deselect removal confirm in the connect flow).
2. Compare the confirm button with the dialog in `project/Components.dc.html` ("Delete this workspace?").

## Expected / Actual
Expected (Artifact): a confirm step that deletes data uses the danger button (`#DC2626`, label names the action) next to a secondary Cancel; the warning icon tile is red.
Actual: `ConfirmPanel` in `frontend/src/features/data-sources/StepParts.tsx` always renders the primary (blue) button, also for `m.removeConfirm`, `m.cleanupRemove` and `t.removalConfirm`. The excluded-pages remove dialog (AIAD-203) already uses the danger variant. Needs a `destructive` prop and the choice per step: a behaviour change, so not fixed in AIAD-471.

Severity: minor

Linked story: AIAD-360, requirements: REQ-095, REQ-076

## Log
- 2026-12-10 (frontend-engineer): created
