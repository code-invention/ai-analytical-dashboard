---
key: AIAD-251
type: task
title: Upgrade the frontend runtime image from nginx 1.28 to nginx mainline 1.31
status: done
parent: AIAD-76
labels:
  - devops
  - risk:high
  - sprint-1
estimate: S
rank: 1490
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/62
---
## Goal
IT Operations asked for a newer nginx for CVE reasons. The pinned `nginx-unprivileged:1.28-alpine` is 1.28.2, the last build of the 1.28 line; that line gets no more updates, so a digest bump does not fix CVEs. Move the frontend runtime image to nginx mainline 1.31 (`1.31-alpine`, 1.31.7). The Tech Lead chose mainline over stable 1.30 because 1.30.6 has critical nginx CVEs fixed only in the unpublished 1.30.7. Tech Lead approval: 2026-11-19, "just update to the latest version, continue with everything".

Brief: [docs/tasks/AIAD-251.md](../../tasks/AIAD-251.md) · Sprint: 1 · Branch: `chore/AIAD-251-nginx-1-30`

## Areas likely touched
- `frontend/Dockerfile`
- `.github/dependabot.yml` (comment only)

## Acceptance checks
- The runtime image is `nginxinc/nginx-unprivileged:1.31-alpine` pinned by digest.
- The image serves `index.html` on 8080, `nginx -t` passes for `frontend/nginx.conf`, and the security headers are present.
- The Dependabot ignore rule for major and minor updates of `nginxinc/nginx-unprivileged` stays; patch and digest updates within 1.31 still arrive.
- brotli-libs CVE-2026-111497 is an accepted exception until 2026-12-18 (AIAD-252).

## Dependencies
- AIAD-236

## Log
- 2026-11-19 (orchestrator): created (Tech Lead approval 2026-11-19; key AIAD-250 is taken on PR #60)
- 2026-11-19 (devops-engineer): backlog -> in_progress
- 2026-11-19 (tech-lead): use nginx 1.31 mainline instead of 1.30 stable; 1.30.6 has 3 critical nginx CVEs that are fixed only in the unpublished 1.30.7.
- 2026-11-19 (tech-lead): accept brotli-libs CVE-2026-111497 (critical, no fixed base image yet) until 2026-12-18; follow-up AIAD-252.
- 2026-11-19 (devops-engineer): switched to `1.31-alpine` (1.31.7). Verified locally: image builds, nginx 1.31.7, `nginx -t` ok, `GET /` 200 with `index.html` on 8080, CSP/HSTS/nosniff/Referrer-Policy present. Trivy on the built image: critical 1, high 12, medium 14, low 44 (was 7/84/112/97 on 1.28.2). No nginx critical or high CVE; the one critical is brotli-libs CVE-2026-111497.
- 2026-11-19 (devops-engineer): in_progress -> in_review
- 2026-11-23 (orchestrator): in_review -> done
