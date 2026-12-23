---
key: AIAD-526
type: task
title: Accept the GHSA alias of the orjson finding in the sbom and image scans
status: done
labels:
  - devops
  - risk:high
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/450
---
## Goal
The `ci` run on `development` passes again, so the Dev deploy runs. Since 2026-12-23 the Grype database reports the accepted orjson finding under its GitHub advisory ID `GHSA-x24x-6cph-g679`. The GitHub advisory names `CVE-2026-120506` as its CVE, with the same package (orjson 3.13.0) and no fixed version. The `sbom` rule and the image scan allow-list name only the CVE ID, so the `sbom` job of `c334f823` (PR 449) failed and `deploy-dev` did not deploy. The Tech Lead approved the fix on 2026-12-23. The decision of ADR-018 does not change: the same finding, the same package, version, image and end date.

## Areas likely touched
- `.github/workflows/ci.yml` (job `sbom`), `deploy/image-scan-allowlist.json`, `deploy/tests/test_sbom_exception.py`

## Acceptance checks
- The `sbom` rule ignores `CVE-2026-120506` and `GHSA-x24x-6cph-g679` for orjson 3.13.0 only, until 2027-01-29.
- The allow-list has one entry for each ID, image `api`, end date 2027-01-29, decision ADR-018.
- The tests in `deploy/tests/` pass, and the `sbom` job passes on the PR.
- After the merge, the `ci` run on `development` and the `scan` and `deploy` jobs of `deploy-dev` pass.

## Dependencies
- AIAD-522, AIAD-525

## Log
- 2026-12-23 (main-session): created
- 2026-12-23 (main-session): backlog -> in_progress
- 2026-12-23 (main-session): Tech Lead approved the fix on 2026-12-23. deploy/tests pass locally (97 passed, 27 skipped).
- 2026-12-23 (main-session): in_progress -> in_review
- 2026-12-23 (main-session): Close (#450): Bot APPROVE on 3d46ed2d, all CI green. Low findings 1 and 2 (docs/runbook.md: the ADR-018 SBOM section and the 'Accepted finding' paragraph still name only the CVE ID and say to change the id instead of adding an entry) go to a follow-up docs change. After the merge: confirm ci on development and the scan and deploy jobs of deploy-dev.
- 2026-12-23 (main-session): in_review -> done
