---
key: AIAD-477
type: bug
title: Audit log table is clipped at 1280 px on the admin audit log screen
status: backlog
parent: AIAD-68
labels:
  - frontend
  - risk:low
---
Environment: dev; commit 54766afb (design check AIAD-471, Artifact version 1796395924-4837). Evidence: `docs/design/screens/aiad-206/audit-1280.png`.

## Steps to reproduce
1. Sign in as an Admin with synthetic data and open the audit log at 1280 px width.
2. Look at the first column of the table.

## Expected / Actual
Expected (Artifact, `project/Admin.dc.html`, section C): a table in the 7/12 column shows every column, with its first column visible; extra width scrolls without cutting the first column.
Actual: the Time column is clipped on the left edge in the 1280 px screenshot ("c 2026, 10:15"). The table sits in a `2fr / 1fr` grid next to the entry details and the cell content does not wrap.

Severity: minor

Linked story: AIAD-68, requirements: REQ-056, REQ-076

## Log
- 2026-12-10 (frontend-engineer): created
