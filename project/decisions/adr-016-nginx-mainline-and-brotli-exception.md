---
status: accepted   # proposed | accepted | superseded
date: 2026-11-23
decided_by: Tech Lead (decisions of 2026-11-19 and 2026-11-23); recorded by the Tech Lead's merge of PR #62 (ADR-014)
amends: ADR-001 (frontend runtime: nginx)
---
# ADR-016: nginx mainline 1.31 for the frontend image; time-limited brotli-libs CVE exception

## Context
ADR-001 says that `web` (nginx) serves the static frontend build. The image was `nginxinc/nginx-unprivileged:1.28-alpine` (1.28.2). The 1.28 line gets no more builds, and IT Operations asked for an upgrade for CVE reasons (AIAD-251). On 2026-11-19 the stable line 1.30.6 had 3 critical nginx CVEs. Only 1.30.7 fixes them, and 1.30.7 is not published. The mainline image `1.31-alpine` (1.31.7) has no critical or high nginx CVE. Its Alpine base ships brotli-libs 1.2.0-r1 with the critical CVE-2026-111497 (fixed in 1.2.1-r0). No `1.31-alpine` digest with the fix exists yet. Trivy on the built image: critical 1, high 12 (on 1.28.2: critical 7, high 84).

## Decision
- **Amendment to ADR-001:** the frontend runtime image is `nginxinc/nginx-unprivileged:1.31-alpine`, pinned by digest. AIAD uses the nginx mainline line, not stable. Dependabot keeps ignoring major and minor updates of this image (AIAD-236); patch and digest updates within 1.31 still arrive.
- **Exception:** the Tech Lead accepts brotli-libs CVE-2026-111497 (critical) in the frontend image until **2026-12-18** (UTC). No other critical CVE is accepted.
- **Removal:** AIAD-252 pins a `1.31-alpine` digest with brotli-libs >= 1.2.1-r0 and proves it with a Trivy scan of the built image.
- **How the expiry gets checked:** CI does not scan the runtime image (Grype scans the source SBOM), so no job fails by itself on 2026-12-19. The checks are manual and have owners:
  1. The Orchestrator lists AIAD-252 and the expiry date in the status of every `/sprint` run until AIAD-252 is `done`.
  2. When Dependabot opens a digest PR for the image, the code-reviewer of that PR runs a Trivy check of brotli-libs on the built image; if it is fixed, the Orchestrator starts AIAD-252 at once.
  3. If AIAD-252 is not `done` on 2026-12-11 (one week before expiry), the Orchestrator escalates to the Tech Lead with options: extend the exception with a new date in this ADR, install the fixed package in the Dockerfile (`apk upgrade brotli-libs`), or change the base image.
  4. The Gate 4 pack lists the exception while it is open. A release with the exception open after 2026-12-18 needs a new Tech Lead decision.

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **Mainline 1.31 + time-limited brotli-libs exception (chosen)** | No critical nginx CVE; critical count 7 → 1; official image unchanged | One known critical CVE in a library until a fixed digest ships; mainline changes more often than stable |
| Stay on 1.28 or move to stable 1.30.6 | Stable line, fewer feature changes | 1.28 is unmaintained (7 critical); 1.30.6 has 3 critical nginx CVEs until 1.30.7 ships |
| 1.31 + `apk upgrade brotli-libs` in the Dockerfile now | Removes the CVE at once, if the fixed package is available | Not checked whether the Alpine repository of this base ships brotli-libs 1.2.1-r0 yet; a self-patched base image drifts from the official digest and from Dependabot digest updates |

## Consequences
- The frontend image is on nginx mainline. Future moves between nginx lines need a Tech Lead decision (AIAD-236 keeps them manual).
- One critical CVE is open in the frontend image until AIAD-252 is done, at the latest until 2026-12-18.
- If the image scan moves into CI later, this exception goes into that gate with the same expiry date, like the picomatch exception in `scripts/audit-gate.mjs` (AIAD-249).

## Amendment 2026-12-01: brotli-libs upgrade layer; the exception ends
The Tech Lead chose option (a) on 2026-12-01 and moved its start forward from 2026-12-11 (AIAD-252). Sprint 1 can then close without an open critical CVE.
- **Why the layer exists:** the upstream `1.31-alpine` digest (`sha256:b5047b9b…`, pushed 2026-10-19) still ships brotli-libs 1.2.0-r1. No fixed upstream image and no Dependabot PR exist. Alpine 3.24 `main` has brotli-libs 1.2.1-r0.
- **What changed:** `frontend/Dockerfile` keeps the upstream digest pin. It runs `apk upgrade --no-cache brotli-libs` as root and fails the build if the installed version is lower than 1.2.1-r0. Then it returns to the unprivileged user (uid 101).
- **Removal:** remove the layer as soon as the upstream image ships brotli-libs >= 1.2.1-r0. A Dependabot digest PR is the trigger. The code-reviewer of that PR checks the version on the built image.
- **Exception ends:** the CVE-2026-111497 exception in this ADR ends with this change, before its expiry date of 2026-12-18. The Trivy scan of the built image shows no CVE-2026-111497. No allowlist entry exists in CI or in the scanner configuration, so nothing needs removal there. Any new critical CVE in the image needs a new Tech Lead decision.
- **Trade-off accepted:** the image differs from the official digest by one package layer. This is the drift that the alternatives table lists for option 3.
- Checks 1 to 4 of "How the expiry gets checked" no longer apply.
- **Regression guard:** the Dockerfile version check is the guard against CVE-2026-111497. It runs in every Dev and Staging build.
- **Gap:** CI does not scan the runtime image, so no CI job finds any other new critical CVE in the image. AIAD-278 closes this gap: a `scan` job in `deploy-dev.yml` and `promote-staging.yml` scans both images by digest with Grype and fails on CRITICAL unless `deploy/image-scan-allowlist.json` has a valid entry.

## Amendment 2026-12-02: curl, libcurl and zlib in the upgrade layer (AIAD-292)
The Grype gate (AIAD-278) found 8 critical CVEs in the `web` image. Alpine ships fixes, so the layer upgrades more packages. The image drifts further from the official digest; this is the trade-off accepted in the 2026-12-01 amendment.
- **Packages and minimum versions:** brotli-libs 1.2.1-r0, curl 8.23.0-r0, libcurl 8.23.0-r0, zlib 1.4-r0. The Dockerfile fails the build below these versions.
- **Removal rule:** remove a package from the layer when the upstream digest ships a version at or above its minimum. A Dependabot digest PR is the trigger; its reviewer checks each version on the built image.
- **api image (no accepted CVE):** the `api` CVEs CVE-2026-5450 and CVE-2025-7458 have no Debian bookworm fix. The Tech Lead chose on 2026-12-02 to move the `api` base to `python:3.12-slim-trixie` (digest pinned), so the allowlist stays empty.
