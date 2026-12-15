---
key: AIAD-476
type: bug
title: Table header style and banner differ from the Artifact on the client
  mapping and review screens
status: backlog
parent: AIAD-29
labels:
  - frontend
  - risk:low
---
Environment: dev; commit 54766afb (design check AIAD-471, Artifact version 1796395924-4837).

## Steps to reproduce
1. Open the client mapping screen and the review clients step of the connect flow.
2. Compare the table header and the error banner with `project/Admin.dc.html` and `project/States.dc.html`.

## Expected / Actual
Expected (Artifact): table header cells are 38 px high, mono, 11 px overline token, muted text (`h-9.5 font-mono text-overline uppercase text-text-muted`). An error banner is the Alert pattern: `rounded-lg`, `p-4`, icon at the top (`items-start gap-3`).
Actual: `TH` in `frontend/src/features/mapping/ClientMapping.tsx` and the header in `frontend/src/features/data-sources/ReviewClients.tsx` use `py-2 font-mono text-caption font-medium text-text-secondary`. The `LIVE` banner in `ClientMapping.tsx` uses `rounded-md px-4 py-2 items-center gap-2`.
The same two differences are fixed in the other sprint-3 screens in the AIAD-471 PR. These two files are not changed there, because AIAD-419 changes them at the same time.

Severity: minor

Linked story: AIAD-29, requirements: REQ-017, REQ-076

## Log
- 2026-12-10 (frontend-engineer): created
