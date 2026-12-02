---
key: AIAD-292
type: task
title: Fix critical CVEs in the web and api images (curl, zlib, libc6, sqlite)
status: done
parent: AIAD-76
labels:
  - devops
  - risk:high
  - sprint-2
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/174
---
## Goal
The Grype image gate passes for the `web` and `api` images. No finding is accepted when a fix exists. Brief: `docs/tasks/AIAD-292.md`.

## Areas likely touched
`frontend/Dockerfile`, `backend/Dockerfile`, `docs/runbook.md`, `project/decisions/adr-016-nginx-mainline-and-brotli-exception.md`.

## Acceptance checks
- Grype on the built `web` image: no CRITICAL.
- Grype on the built `api` image: no CRITICAL; the allowlist stays empty.
- `deploy/tests` pass; `nginx -t` passes in the new image.

## Dependencies
AIAD-278 (image scan gate), AIAD-252 (apk-upgrade layer).

## Log
- 2026-12-02 (devops-engineer): created
- 2026-12-02 (devops-engineer): backlog -> in_review
- 2026-12-02: re-keyed from AIAD-291
- 2026-12-02 (devops-engineer): Local Grype (anchore/grype:latest, 2026-12-02) on the built images: web image 11baea01f0cc 0 CRITICAL; api image f4db9e49812a 0 CRITICAL (python:3.12-slim-trixie). deploy/tests: 37 passed, 27 skipped.
- 2026-12-02 (devops-engineer): nginx -t on the built web image with frontend/nginx.conf: syntax ok, test successful.
- 2026-12-02 (devops-engineer): in_review -> done
