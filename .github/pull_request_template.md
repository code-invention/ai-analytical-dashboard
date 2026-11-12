## What

## Why (work item, requirement IDs)

## Evidence (commands run and results)

## Risk
risk:low | risk:medium | risk:high

For `risk:high`, add a short threat note: what can go wrong, who is affected, how to roll back.

## Checklist
- [ ] Requirement IDs (`REQ-...`) are in the PR and in the test names
- [ ] Tests added or updated; lint and tests pass; coverage >= 80% on changed lines
- [ ] No real data in the repo, tests, fixtures or prompts (REQ-078)
- [ ] No secrets in code, config, logs or this PR (REQ-070)
- [ ] Risk label set; threat note added for `risk:high`
- [ ] Docs updated (README, runbook, ADR) where behaviour changed
- [ ] SBOM, licence and audit checks green in CI
