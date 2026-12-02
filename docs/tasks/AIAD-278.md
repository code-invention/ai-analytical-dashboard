# AIAD-278: CI: scan the web and api runtime images, fail on CRITICAL, allowlist with expiry dates

**Story:** AIAD-76 · **Requirement IDs:** none (engineering standard "no critical CVEs", `CLAUDE.md`; ADR-016 amendment 2026-12-01, "Gap") · **Labels:** devops · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Changes CI and deploy configuration (`.github/workflows/`). Per ADR-014 the engineer ends with a local commit; the branch is pushed with the Tech Lead's credential and the Tech Lead merges the PR.
**Depends on:** AIAD-252 (brotli-libs layer, ADR-016 amendment; done), AIAD-284 (current `deploy-dev.yml` job layout `gate` → `build` → `deploy`, PR #150; done)
**Branch:** `ci/AIAD-278-image-scan` off `development`
**ADRs:** ADR-016 (`project/decisions/adr-016-nginx-mainline-and-brotli-exception.md`), ADR-014 (`project/decisions/adr-014-tech-lead-approval-on-github-free.md`), ADR-011 (environments and deploy flow)
**Migration:** no · **Workflows (`.github/workflows/`):** yes (`deploy-dev.yml`, `promote-staging.yml`)

## Why
CI does not scan the runtime images. The `sbom` job in `ci.yml` runs Grype on the source SBOM (lockfiles), not on the built images, so OS packages in the base images are never checked. After AIAD-252 the Dockerfile version check guards only CVE-2026-111497. No job finds any other new critical CVE in the `web` or `api` image (ADR-016 amendment, "Gap"; AIAD-252 review, finding 3).

## Goal
Before Dev or Staging deploys, CI scans the `web` and `api` images that the run built. The run fails before the `deploy` job when an image has a CRITICAL finding that no valid allowlist entry covers, or when an allowlist entry is past its expiry date.

## Context
- Files to change or add:
  - `.github/workflows/deploy-dev.yml` and `.github/workflows/promote-staging.yml`: a new `scan` job between `build` and `deploy`.
  - `deploy/image-scan-allowlist.json` (new): the allowlist, a data file. It starts as `[]` (ADR-016 amendment: no entry exists).
  - `deploy/tests/test_image_scan_gate.py` (new) and synthetic Grype JSON fixtures under `deploy/tests/fixtures/` (new).
  - `docs/runbook.md`: a short section "Image scan" (what fails, how an entry is added, that each entry needs a Tech Lead decision).
  - `project/decisions/adr-016-nginx-mainline-and-brotli-exception.md`: one amendment line that closes the "Gap" and names this gate.
- Today's layout:
  - `deploy-dev.yml`: `gate` (decides the SHA) → `build` (`packages: write`, pushes `web:<sha>`, `web:dev`, `api:<sha>`, `api:dev`; the build steps have no `id`) → `deploy` (`permissions: {}`, `needs: [gate, build]`, SSH forced command `deploy <sha>`). `build` and `deploy` carry the concurrency groups `deploy-dev-build` and `deploy-dev`; keep them unchanged.
  - `promote-staging.yml`: `plan` → `build` (steps `web` and `api` expose `outputs.digest`; it uploads `digests-<sha>` before the deploy) → `deploy` (`needs: [plan, build]`).
  - The VM pulls by SHA tag (`deploy/compose.yaml`: `image: ...:${IMAGE_TAG}`), not by `:dev` / `:staging`.
- Scanner: use Grype through the action that `ci.yml` already pins: `anchore/scan-action@27805bf3b4e84b4a5c980df22ed233c00390a439 # v7.4.2`. No new third-party action. Inputs: `image: <ref>`, `fail-build: false`, `output-format: json`; read the report path from the step output `json`. The images are private in ghcr: log in with `docker/login-action` (same pin as in `build`) using `GITHUB_TOKEN` with `packages: read`, so Grype can pull.
- Scan by digest, not by tag: a tag can be overwritten between build and scan (ADR-014, "Registry overwrite"). In `deploy-dev.yml`, give the two build steps an `id` and expose their `digest` outputs as job outputs, as `promote-staging.yml` does. Scan `ghcr.io/<owner>/<repo>/web@<digest>` and `.../api@<digest>`.
- Allowlist format (`deploy/image-scan-allowlist.json`), one object per accepted finding:
  `{"id": "CVE-2026-0000", "package": "brotli-libs", "image": "web", "expires": "2026-12-18", "decision": "ADR-016"}`.
  An entry covers a CRITICAL match only when `id`, `package` and `image` all match. `expires` is a UTC date; the entry is valid up to and including that day.
- Pattern for the expiry rule: the earlier `scripts/audit-gate.mjs` (AIAD-248, removed by AIAD-249). Read it with `git show d77bcf4:scripts/audit-gate.mjs`. Do not restore that file.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill; `docs/runbook.md` section "Dev deploy order (AIAD-284)".

## Constraints
- The Dev and Staging workflows run no code from `scripts/` (ADR-014 amendment, AIAD-111 and AIAD-238). Write the gate as an inline `run:` step (bash and `jq`) in the workflow. The allowlist is data that `jq` reads, never code. Put the same gate block in both workflows between the marker comments `# image-scan-gate:begin` and `# image-scan-gate:end`, so the test can extract it.
- Fail closed. The gate fails when: a CRITICAL match is not covered by a valid entry; any entry has `expires` before today (UTC), even when no match uses it; the allowlist is missing, is not a JSON array, or has an entry without all five fields or with a malformed date; the Grype report is missing or not valid JSON. Print each failing ID, package and image as `::error::`; print each match that a valid entry covers as `::warning::` with its expiry date.
- Severity: CRITICAL only (the standard: "no critical CVEs"). Do not fail on HIGH.
- Job permissions: `scan` gets only `contents: read` and `packages: read`, no secrets and no `environment`. Do not widen `build` or `deploy`. Keep top-level `permissions: {}`.
- `deploy` must need `scan` (`needs: [gate, build, scan]` in Dev, `needs: [plan, build, scan]` in Staging), so a failed scan stops the deploy. In Staging, the `digests-<sha>` artifact upload stays where it is (a failed run is still a deploy record, so the next run deploys again).
- Pin every new `uses:` by full commit SHA with the version comment. Set `timeout-minutes` on `scan` (for example 15).
- `actionlint` stays clean on both workflows (it runs in the `validate-project` job of `ci.yml`).
- No secret, token or real host name in logs or in the PR.
- ADR-014 handoff: the agent token has no Workflows permission. Commit on the branch, do not push, and tell the Orchestrator. The main session pushes the branch with the Tech Lead's credential, then opens the PR. Under 400 changed lines, Conventional Commits (type `ci`).

## Out of scope
- Moving the floating `:dev` / `:staging` tags after the scan (the VM pulls by SHA tag).
- Scanning in `ci.yml` on pull requests, HIGH findings, SARIF upload, an image scan in `deploy-prod.yml`.
- Fixing a CVE that the new scan finds. If the first real run fails, stop and tell the Orchestrator with the list of IDs; the Tech Lead decides on an entry.

## Done when
- [ ] Given a Grype report with a CRITICAL match that no entry covers, when the gate runs, then it exits non-zero and names the ID, package and image.
- [ ] Given an allowlist entry past its expiry date, when the gate runs, then it exits non-zero, also when the report has no match for it.
- [ ] Given a CRITICAL match covered by a valid entry, or a report with only HIGH matches, when the gate runs, then it exits 0 (the covered match shows as a warning).
- [ ] Given a malformed allowlist or a missing report, when the gate runs, then it exits non-zero.
- [ ] `deploy/tests/test_image_scan_gate.py` extracts the block between the markers from both workflows, asserts that the two blocks are identical, and runs it with bash against the fixtures for the cases above (the "today" date is an input, so tests do not depend on the clock). It skips when `bash` or `jq` is missing, like `test_deploy.py`.
- [ ] In both workflows `deploy` needs `scan`, and `scan` scans both images by digest.
- [ ] End-to-end check: `cd deploy && uvx --from pytest==8.4.2 pytest -q tests/test_image_scan_gate.py`
- [ ] `actionlint` clean; CI green; reviewer APPROVE; Tech Lead merge (risk:high).
- [ ] After the merge: the next `deploy-dev` run shows a green `scan` job before `deploy` (link the run on the item).
- [ ] Item AIAD-278 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
