# AIAD-293: Merge PR batches through a merge train

Risk: high (the text relaxes the AIAD-285 rule, the only control against untested merges on GitHub Free; only the Tech Lead merges it). Sprint 2. Parent AIAD-96.

## Goal
Replace the one-PR-at-a-time merge rule (AIAD-285) for batches with a merge train. Keep the protection: no code reaches `development` without CI on the exact combined result.

## Scope
- `.claude/commands/sprint.md`: step 2 (pick a batch that can merge together) and step 4 (close and merge through a train).
- `.claude/skills/code-host/SKILL.md`: the exception to the AIAD-285 rule for PRs of a green train.

## Trade-off
CI runs only on the train head. The `development` states between the merges of a train are train commits without their own CI run, and each of them deploys to Dev. If a train stops early, the orchestrator waits for green push CI on `development` before the next merge, and tells the Tech Lead if it is red.

## Out of scope
- Scripts or CI jobs that build the train automatically. Do this by hand first. Automate later if the process holds.

## Done when
- The acceptance checks in `docs/backlog/items/AIAD-293.md` hold.
- The Tech Lead approves the text.
