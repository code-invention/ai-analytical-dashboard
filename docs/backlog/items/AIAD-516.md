---
key: AIAD-516
type: task
title: Remove the perl-base entries from the image scan allow-list before 2027-01-30
status: backlog
labels:
  - devops
  - risk:high
estimate: S
---
## Goal
The allow-list accepts no finding that has a fix, and no expired entry stops a deploy. The two entries for `perl-base` (CVE-2026-151128, CVE-2026-151129) are valid up to and including 2027-01-29 (ADR-017, Amendment 2026-12-22; first 2026-12-31). From 2027-01-30 they fail each deploy, also when no image has the finding.

## Areas likely touched
- `deploy/image-scan-allowlist.json`, `backend/Dockerfile` (new digest or an upgrade of `perl-base`), `docs/runbook.md` ("Image scan").

## Acceptance checks
- Debian has a fixed `perl-base` for trixie: the `api` image has no CRITICAL finding, and the two entries are gone.
- Debian has no fix by 2027-01-27: the Tech Lead decides on a new date, and the entries have it.
- The `scan` and `deploy` jobs of `deploy-dev` pass after the merge.
- If the entries are on `main`, the removal or the new date reaches `main` with a release PR before 2027-01-30, and the `scan` job of `promote-staging` passes.

## Dependencies
- AIAD-512

## Log
- 2026-12-17 (orchestrator): created
- 2026-12-22 (main-session): Tech Lead decision 2026-12-22: no Debian fix yet; the entries end on 2027-01-29 (AIAD-525).
