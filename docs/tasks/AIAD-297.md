# AIAD-297: Close the @claude mention-run gap in the merge checklist and fix the AIAD-294 low findings

Risk: high (the text changes the merge checklist of ADR-014; it changes Tech Lead merge paths, so the Tech Lead merges it in person). Sprint 2. Parent AIAD-96. Depends on AIAD-294.
Must be done before the next agent merge of a `risk:high` PR.

## Goal
Fix the open findings of the PR #181 review of 2026-12-03 09:09 UTC. The Tech Lead merged #181 as it is and tracks them here.

## Scope
- `.claude/skills/code-host/SKILL.md` condition 1 and ADR-014 amendment item 1: the mention-run test. Count only `@claude` comments whose author is not a Bot, from the previous `## Code review` (or PR creation) up to the latest one. Or require that no `claude.yml` `issue_comment` or `pull_request_review_comment` run overlapped the time from the last label event to the review.
- `.claude/commands/fix-review.md` step 6: tell the Tech Lead about a `Tech Lead check:` line after every review, at every risk level.
- `.claude/commands/sprint.md` step 4: "APPROVE on the reviewed SHA (merge checklist conditions 1 and 2) and green CI".
- ADR-014 frontmatter and amendment heading, `.claude/agents/orchestrator.md`: "amended 2026-12-02 and 2026-12-03".
- `docs/backlog/items/AIAD-296.md`: add the `docs` label.

## Out of scope
- `docs/prd.md` (owned by the Tech Lead, AIAD-296).
- `.github/workflows/`.

## Done when
- The acceptance checks in `docs/backlog/items/AIAD-297.md` hold.
- `node scripts/backlog.mjs check` and `npm test --prefix scripts` pass.
- The Tech Lead merges the PR in person (Tech Lead merge paths).
