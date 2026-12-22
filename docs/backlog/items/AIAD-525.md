---
key: AIAD-525
type: task
title: Move the end date of the perl-base and orjson scan exceptions to 2027-01-29
status: done
labels:
  - devops
  - risk:high
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/448
---
## Goal
No scan exception expires during the holiday break or in the first days after it. Nobody works on the project from 2026-12-25 to 2027-01-10. The `perl-base` entries end on 2026-12-31 (ADR-017) and the orjson exception ends on 2027-01-15 (ADR-018, AIAD-480). Neither package has a fix on 2026-12-22. The Tech Lead decided on 2026-12-22 to move both end dates to 2027-01-29.

## Areas likely touched
- `deploy/image-scan-allowlist.json`, `.github/workflows/ci.yml` (jobs `audit` and `sbom`), `deploy/tests/test_sbom_exception.py`
- `project/decisions/adr-017-perl-base-cve-exception.md`, `project/decisions/adr-018-orjson-cve-exception.md` (Tech Lead merge path)
- `docs/runbook.md`, `docs/security/review-pack.md`, AIAD-516, AIAD-523

## Acceptance checks
- The three allow-list entries, the pip-audit expiry check and the `sbom` exception step all end on 2027-01-29. The CVEs, packages, versions and images do not change.
- ADR-017 and ADR-018 each have an amendment with the new date and the Tech Lead decision.
- The tests in `deploy/tests/` pass, and the `audit` and `sbom` jobs pass on the PR.
- After the merge, the `ci` run on `development` and the `scan` and `deploy` jobs of `deploy-dev` pass.

## Dependencies
- AIAD-512, AIAD-522

## Log
- 2026-12-22 (main-session): created
- 2026-12-22 (main-session): backlog -> in_progress
- 2026-12-22 (main-session): in_progress -> in_review
- 2026-12-22 (main-session): Close (#448): Bot APPROVE on 383aa57f, all CI green. The Tech Lead merges in person (ADR-017 and ADR-018 amendments). After the merge: confirm the ci run on development and the scan and deploy jobs of deploy-dev.
- 2026-12-22 (main-session): in_review -> done
