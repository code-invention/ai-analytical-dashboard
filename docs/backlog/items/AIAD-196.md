---
key: AIAD-196
type: task
title: Accept CSV and XLSX uploads up to 20 MB for Management users
status: done
parent: AIAD-58
labels:
  - backend
  - risk:high
  - sprint-3
estimate: M
rank: 3060
pr: "362"
---
## Goal
`POST /api/uploads` (multipart) accepts CSV or XLSX up to `UPLOAD_MAX_BYTES` (20 MB), checks the type by content (XLSX through `openpyxl` read-only, no macros), stores the file in the tenant folder of the uploads volume and an `app.upload` row; the original is deleted after mapping or after 7 days unconfirmed (OQ-33).

Brief: [docs/tasks/AIAD-196.md](../../tasks/AIAD-196.md) · Requirements: REQ-046, REQ-069 · Sprint: 3 · Branch: `feat/AIAD-196-upload-csv-xlsx`

## Areas likely touched
- `backend/src/aiad/uploads/routes.py`, `uploads/storage.py`, `uploads/sniff.py`
- `backend/migrations/versions/<NNNN>_upload.py` (new; `<NNNN>` is the next free revision; `/sprint` gives the number in the delegation message)
- `backend/tests/uploads/test_upload.py`

## Acceptance checks
- Given a 21 MB file or a `.exe` renamed to `.csv`, when uploaded, then AIAD rejects it with a clear message (REQ-046).
- Given an Admin-only user, when uploading, then 403.
- Given an unconfirmed upload older than 7 days, when the cleanup job runs, then the file is gone.

## Dependencies
- AIAD-125
- AIAD-118

## Log
- 2026-11-10 (planner): created
- 2026-12-09 (planner): fixed migration number replaced with the next free revision; approval wording updated to the code-host merge checklist (ADR-014 as amended) (sprint-3 planning)
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (backend-engineer): in_progress -> in_review
- 2026-12-09: PR #362
- 2026-12-09 (orchestrator): in_review -> done
- 2026-12-09 (orchestrator): One PR of about 1120 lines accepted, because the cleanup job is the retention rule of the same upload; new dependency defusedxml (PSF-2.0), python-multipart floor >=0.0.18, zip caps 50 MB per entry and 100 MB in total. Orchestrator decision under the Tech Lead standing instruction of 2026-12-09 (PR #362); the review leftovers are in AIAD-457.
