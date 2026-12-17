---
key: AIAD-512
type: bug
title: "Dev deploy stops at the image scan: two CRITICAL CVEs in perl-base of
  the api image"
status: done
labels:
  - devops
  - risk:high
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/438
---
Environment: dev; commit `321d01bd` on `development` (workflow `deploy-dev`, run of 2026-12-17 10:03 UTC)

## Steps to reproduce
1. Merge a pull request into `development`.
2. The workflow `deploy-dev` builds the images and runs the job `scan`.
3. The step "Gate on CRITICAL findings" fails.

## Expected / Actual
Expected: the scan passes and the job `deploy` puts the new images on Dev.

Actual: Grype reports CRITICAL CVE-2026-151128 and CVE-2026-151129 in the package `perl-base` of the image `api`. The allow-list `deploy/image-scan-allowlist.json` is empty, so the gate stops the run and the job `deploy` is skipped. The last good deploy is commit `b069cad2` (2026-12-16). The cause is not a change of the merged pull request (documents only): the findings are new for the pinned base image `python:3.12-slim-trixie` in `backend/Dockerfile`.

Effect: no merge reaches Dev. The migrations 0062 and 0063 and the Asana and sign-in code are not on Dev until this is fixed.

Possible fixes (the Tech Lead decides): a newer digest of the base image or an upgrade of `perl-base` in the runtime stage, when Debian has a fixed package (as in AIAD-292); or a dated entry in the allow-list, which accepts the risk for a limited time.

Severity: major

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (orchestrator): backlog -> in_progress
- 2026-12-17 (orchestrator): Tech Lead decision 2026-12-17: accept CVE-2026-151128 and CVE-2026-151129 for perl-base in the api image until 2026-12-31. AIAD-516 removes the entries.
- 2026-12-17 (orchestrator): in_progress -> in_review
- 2026-12-17 (orchestrator): in_review -> done
