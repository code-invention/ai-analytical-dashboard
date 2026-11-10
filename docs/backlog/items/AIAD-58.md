---
key: AIAD-58
type: story
title: REQ-046 Upload CSV and XLSX files
status: backlog
parent: AIAD-9
labels:
  - backend
  - frontend
  - risk:high
---
As a Management user, I want to upload CSV and XLSX files, so that AIAD can use data from tools that it cannot connect to.

## Acceptance criteria
- Given a CSV or XLSX file of up to 20 MB, when I upload it, then AIAD accepts it and stores it for my tenant only.
- Given a file larger than the limit or of another type, when I upload it, then AIAD rejects it with a clear message.
- Given a user without the Management role, when the user tries to upload, then AIAD refuses the upload.
- Given file content, when AIAD processes it, then AIAD treats it as data and never as instructions (REQ-069).

## Notes
- Requirement: REQ-046 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.9.
- The PRD says "about 20 MB"; the proxy accepts 25 MB (OQ-12). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-046], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
