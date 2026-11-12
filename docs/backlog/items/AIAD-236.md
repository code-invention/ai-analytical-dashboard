---
key: AIAD-236
type: task
title: "Keep runtime versions under review: Dependabot ignores runtime major and
  minor upgrades"
status: done
parent: AIAD-76
labels:
  - devops
  - risk:high
  - sprint-1
estimate: S
rank: 1451
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/27
---
## Goal
After PR #16, Dependabot opened PRs #19 to #25. Four of them change runtime versions that are stack decisions: Node 22 to 25 (#19), Python 3.12 to 3.15 (#20), nginx 1.28 to 1.31 mainline (#21) and `@types/node` 22 to 26 (#25). Dependabot now ignores major and minor runtime upgrades (patch and digest updates continue); a runtime upgrade is a reviewed task.

Brief: [docs/tasks/AIAD-236.md](../../tasks/AIAD-236.md) · Sprint: 1 · Branch: `chore/AIAD-236-dependabot-major-pins`

## Areas likely touched
- `.github/dependabot.yml`

## Acceptance checks
- `dependabot.yml` ignores semver-major updates of `node` and `@types/node`, and semver-major and semver-minor updates of `python` and `nginxinc/nginx-unprivileged`.
- The Tech Lead closes #19, #20, #21 and #25 after the merge.

## Dependencies
- AIAD-106

## Log
- 2026-11-12 (orchestrator): created
- 2026-11-12 (orchestrator): backlog -> in_progress
- 2026-11-12 (orchestrator): in_progress -> done
