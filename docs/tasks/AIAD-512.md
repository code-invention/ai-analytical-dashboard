# AIAD-512: Accept the two perl-base findings in the api image until 2026-12-31

**Labels:** devops · **Estimate:** S · **Sprint:** none (bug)
**Risk:** risk:high — Changes deploy configuration (image scan allow-list).
**Branch:** `fix/AIAD-512-accept-perl-base-findings` off `development`
**ADRs:** ADR-017 (this decision), ADR-014
**Workflows (`.github/workflows/`):** no

## Why
The image scan stops every Dev deploy since 2026-12-17. Grype reports CRITICAL CVE-2026-151128 and CVE-2026-151129 in `perl-base` of the `api` image. Debian has no fixed package (Debian bug 1157740). The pinned digest of `python:3.12-slim-trixie` is the newest one, so a new digest does not help.

## Decision
The Tech Lead decided on 2026-12-17: accept the two findings until 2026-12-31. Reasons: the `api`, `worker` and `migrate` containers (one image) run Python only, no code starts a process, and the containers run as a user without root rights.

## Changes
- `deploy/image-scan-allowlist.json`: one entry for each finding, for the package `perl-base` and the image `api` only.
- `project/decisions/adr-017-perl-base-cve-exception.md`: the decision. The Tech Lead merges the PR.
- `docs/runbook.md`, "Image scan": the accepted findings, the reason and the end date.

## Acceptance checks
- `deploy/tests/test_image_scan_gate.py` passes.
- The gate step passes with the two findings and the new file on 2026-12-17 and on 2026-12-31. It fails on 2027-01-01.
- After the merge, the `scan` and `deploy` jobs of `deploy-dev` pass.

## Out of scope
- Removal of the entries (AIAD-516).
