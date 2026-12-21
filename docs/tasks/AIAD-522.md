# AIAD-522: Accept the orjson finding in the SBOM scan and the image scan until 2027-01-15

**Labels:** devops · **Estimate:** S · **Sprint:** none (bug)
**Risk:** risk:high — Changes a CI security check and deploy configuration (image scan allow-list).
**Branch:** `fix/AIAD-522-accept-orjson-critical-finding` off `development`
**ADRs:** ADR-018 (this decision), ADR-014
**Workflows (`.github/workflows/`):** yes (`ci.yml`, job `sbom`). The PR merges as a batch of one.

## Why
The `sbom` job fails on each pull request and on `development` since 2026-12-18. Grype reports CRITICAL CVE-2026-120506 in `orjson 3.13.0`. No fixed version exists: 3.13.0 is the newest release, and the versions 3.10.6 to 3.13.0 are affected. `langgraph-checkpoint-postgres`, `langgraph-sdk` and `langsmith` bring orjson in, so AIAD cannot remove it. No pull request merges, and no merge reaches Dev, because `deploy-dev` starts only after a green `ci` run.

## Decision
The Tech Lead decided on 2026-12-21: accept the finding until 2027-01-15, the end date of the pip-audit exception for the same advisory (AIAD-480). ADR-018 holds the reasons and the exposure.

## Changes
- `.github/workflows/ci.yml`, job `sbom`: one step before the scan. It fails after 2027-01-15. Before that day it writes a Grype ignore rule for CVE-2026-120506 in `orjson 3.13.0` only.
- `deploy/image-scan-allowlist.json`: one entry for the package `orjson` and the image `api`.
- `deploy/tests/test_sbom_exception.py`: tests for the step and for the three end dates.
- `project/decisions/adr-018-orjson-cve-exception.md`: the decision. The Tech Lead merges the PR.
- `docs/runbook.md` ("Image scan" and "SBOM scan") and `docs/security/review-pack.md` (row A06): the accepted finding, the reason and the end date.

## Acceptance checks
- Given the finding, when CI runs, then the `sbom` job passes and shows the accepted finding as a warning. Each other critical finding still fails the job.
- Given a date after 2027-01-15, when the step runs, then it fails with a message that names ADR-018.
- Given a `.grype.yaml` in the tree, when the step runs, then the step replaces it.
- `deploy/tests/test_sbom_exception.py` and `deploy/tests/test_image_scan_gate.py` pass.
- After the merge, the `ci` run on `development` is green, and the `scan` and `deploy` jobs of `deploy-dev` pass.

## Out of scope
- Removal of the exception (AIAD-523).
- The two `perl-base` entries, which end on 2026-12-31 (AIAD-516).
