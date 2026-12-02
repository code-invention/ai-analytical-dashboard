# AIAD-291: Fix critical CVEs in the web and api images

**Labels:** devops · **Estimate:** S · **Sprint:** 2
**Risk:** risk:high — Changes deploy configuration (Dockerfile, scan allowlist). The Tech Lead merges the PR.
**Branch:** `fix/AIAD-291-image-critical-cves` off `development`
**ADRs:** ADR-016 (apk-upgrade layer), ADR-014
**Workflows (`.github/workflows/`):** no

## Why
The Grype image gate (AIAD-278) blocks every Dev deploy (run 46889814733, job `scan`).
- `web`: curl and libcurl 8.22.0-r0 (CVE-2026-86411, 86413, 86414, 87861, 87866, 92388, 94265), zlib 1.3.2-r0 (CVE-2026-4738). Alpine ships fixes: curl and libcurl 8.23.0-r0, zlib 1.4-r0.
- `api`: libc6 and libc-bin (CVE-2026-5450), libsqlite3-0 (CVE-2025-7458). Debian bookworm marks both "won't fix".

## Goal
The gate passes for both images. No finding is accepted when a fix exists.

## Changes
- `frontend/Dockerfile`: the existing apk-upgrade layer now upgrades `curl`, `libcurl` and `zlib` too. The layer fails the build when a package stays below its fixed version.
- `deploy/image-scan-allowlist.json`: three `api` entries (no upstream fix), expiry 2026-12-16 (14 days). The Tech Lead must decide.

## Acceptance checks
- Grype on the locally built `web` image: no CRITICAL.
- Grype on the locally built `api` image: only the three allowlisted CRITICAL findings.
- `deploy/tests` pass; `nginx -t` passes in the new image.
