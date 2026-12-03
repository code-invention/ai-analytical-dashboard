---
description: Write the sprint review for the Tech Lead - what changed and why, architecture diagram, ADRs, requirement coverage, PRs to read
argument-hint: "<sprint number>"
---
Write `docs/sprint-reviews/sprint-$ARGUMENTS.md` from `templates/sprint-review.md`, so the Tech Lead keeps understanding the code without reading every PR.

1. Period: from the previous sprint review's end date (or the Gate 3 approval date for sprint 1) to today.
2. Merged PRs in the period with the `code-host` skill (GitHub: `gh pr list --state merged --base development --search "merged:>=<start>" --json number,title,mergedAt,labels,additions,deletions`). For each: item key, requirement IDs from its task brief, what changed, why, risk label.
3. Architecture: update the Mermaid diagram from `docs/architecture.md` and the merged changes; list what changed since the last review. If the code no longer matches `docs/architecture.md`, say so and ask the solution-architect to update it.
4. New ADRs: files in `project/decisions/adr-*.md` added in the period.
5. Requirement coverage: run `node scripts/trace.mjs --phase 4` and summarise (gaps are expected while the build is in progress).
6. PRs to read: every `risk:high` PR (agents merged it after the merge checklist, ADR-014), every PR whose review has a `Tech Lead check:` line or that changes an always-check path (quote the lines and name the paths; AIAD-306), plus every 5th of the remaining merged PRs in merge order (at least one). For each, one line on why and what to look at.
7. Notes: rework (reopened PRs, follow-up fixes) and interventions from `docs/metrics.md`; add this sprint's numbers to the metrics file.
8. Commit on a `docs/sprint-<n>-review` branch with a PR into `development`, and give the Tech Lead the link and the list of PRs to read.
