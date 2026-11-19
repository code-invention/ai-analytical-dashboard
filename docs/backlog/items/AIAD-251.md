---
key: AIAD-251
type: task
title: "Upgrade the frontend runtime image from nginx 1.28 to nginx stable 1.30"
status: in_review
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
IT Operations asked for a newer nginx for CVE reasons. The pinned `nginx-unprivileged:1.28-alpine` is 1.28.2, the last build of the 1.28 line; that line gets no more updates, so a digest bump does not fix CVEs. Move the frontend runtime image to the stable line 1.30 (`1.30-alpine`, 1.30.6). Tech Lead approval: 2026-11-19, "just update to the latest version, continue with everything".

Brief: [docs/tasks/AIAD-251.md](../../tasks/AIAD-251.md) · Sprint: 1 · Branch: `chore/AIAD-251-nginx-1-30`

## Areas likely touched
- `frontend/Dockerfile`
- `.github/dependabot.yml` (comment only)

## Acceptance checks
- The runtime image is `nginxinc/nginx-unprivileged:1.30-alpine` pinned by digest.
- The image serves `index.html` on 8080, `nginx -t` passes for `frontend/nginx.conf`, and the security headers are present.
- The Dependabot ignore rule for major and minor updates of `nginxinc/nginx-unprivileged` stays.

## Dependencies
- AIAD-236

## Log
- 2026-11-19 (orchestrator): created (Tech Lead approval 2026-11-19; key AIAD-250 is taken on PR #60)
- 2026-11-19 (devops-engineer): backlog -> in_progress
- 2026-11-19 (devops-engineer): verified locally: image builds, nginx 1.30.6, `nginx -t` ok, `index.html` 200 on 8080, CSP/HSTS/nosniff/Referrer-Policy present, `/healthz` 200. Trivy (vuln, base image 1.28.2 vs built image 1.30.6): critical 7 -> 4, high 84 -> 15, medium 112 -> 17, low 97 -> 44. nginx 1.30.6 still has 3 critical and 6 high CVEs fixed in 1.30.7; no 1.30.7 image is on Docker Hub yet (checked 2026-11-19). Dependabot digest updates will pick it up.
- 2026-11-19 (devops-engineer): in_progress -> in_review
