# AIAD-293: Merge PR batches through a merge train

Risk: medium (process text in `.claude/`; the Tech Lead reviews `.claude/` changes). Sprint 2. Parent AIAD-96.

## Goal
Replace the one-PR-at-a-time merge rule (AIAD-285) for batches with a merge train. Keep the protection: no code reaches `development` without CI on the exact combined result.

## Scope
- `.claude/commands/sprint.md`: step 2 (pick a batch that can merge together) and step 4 (close and merge through a train).
- `.claude/skills/code-host/SKILL.md`: the exception to the AIAD-285 rule for PRs of a green train.

## Out of scope
- Scripts or CI jobs that build the train automatically. Do this by hand first. Automate later if the process holds.

## Done when
- The acceptance checks in `docs/backlog/items/AIAD-293.md` hold.
- The Tech Lead approves the text.
