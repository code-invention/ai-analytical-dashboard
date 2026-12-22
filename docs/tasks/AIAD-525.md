# AIAD-525: Move the end date of the perl-base and orjson scan exceptions to 2027-01-29

**Labels:** devops · **Estimate:** S · **Sprint:** none
**Risk:** risk:high — Changes CI security checks and deploy configuration (image scan allow-list).
**Branch:** `fix/AIAD-525-extend-scan-exceptions` off `development`
**ADRs:** ADR-017, ADR-018 (amendments in this PR), ADR-014
**Workflows (`.github/workflows/`):** yes (`ci.yml`, jobs `audit` and `sbom`). The PR merges as a batch of one. `project/decisions/` is a Tech Lead merge path: the Tech Lead merges the PR in person.

## Why
Two scan exceptions end soon, and neither package has a fix on 2026-12-22:
- `perl-base` (CVE-2026-151128, CVE-2026-151129) in the `api` image, until 2026-12-31 (ADR-017). The Debian security tracker lists both as not fixed in every Debian release (Debian bug 1157740).
- `orjson 3.13.0` (CVE-2026-120506 in the `sbom` job and the image scan, ADR-018; four advisories in the pip-audit step, AIAD-480), until 2027-01-15. 3.13.0 is still the newest release.

Nobody works on the project from 2026-12-25 to 2027-01-10. Without a new date, the first merge after the break stops at the image scan, and from 2027-01-16 every pull request fails CI.

## Decision
The Tech Lead decided on 2026-12-22: move both end dates to 2027-01-29 ("yes go ahead, prepare the PR"). The amendments of ADR-017 and ADR-018 record it.

## Changes
- `deploy/image-scan-allowlist.json`: the three entries end on 2027-01-29.
- `.github/workflows/ci.yml`: `ORJSON_EXCEPTION_EXPIRES` is 2027-01-29 in the `audit` job and in the `sbom` job.
- `deploy/tests/test_sbom_exception.py`: the new date, and one test for the two `perl-base` entries.
- ADR-017 and ADR-018: Amendment 2026-12-22. `docs/runbook.md` and `docs/security/review-pack.md` (row A06): the new dates.
- AIAD-516 and AIAD-523: the new deadline.

## Acceptance checks
- Given 2027-01-29, when the exception step runs, then it passes. Given 2027-01-30, then it fails with a message that names ADR-018.
- The allow-list holds the same three findings with the new date and no other change.
- `deploy/tests/` passes; the `audit` and `sbom` jobs pass on the PR.
- After the merge, the `ci` run on `development` and the `scan` and `deploy` jobs of `deploy-dev` pass.

## Out of scope
- Removal of the exceptions (AIAD-516, AIAD-523).
- A new base image without Perl.
