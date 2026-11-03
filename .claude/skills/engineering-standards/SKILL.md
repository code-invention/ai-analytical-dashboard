---
name: engineering-standards
description: Code-invention coding standards - style and comments, design principles, test levels, accessibility and required docs. Use when writing, testing or reviewing code.
---
# Engineering standards

## Style and comments
- Standard tool defaults, enforced in CI: ESLint + Prettier, `dotnet format`, Ruff. No style debates in PRs.
- Comments are sparse: single-line, short, and only where they explain what the code can't say (a constraint, a why). Never comment what the next line does.

## Design principles
- KISS and YAGNI: the simplest design that meets the acceptance criteria; nothing for hypothetical future needs.
- DRY with the Rule of Three: extract shared code on the third repetition, not before.
- Single responsibility and separation of concerns: thin handlers, logic in services/domain, data access behind repositories.
- Follow existing patterns in the codebase; a new pattern or architecture style needs an ADR.
- Fail fast: validate at boundaries, never swallow exceptions, return clear errors.
- 12-Factor: config from environment, stateless services, logs to stdout (structured, correlation ID, no PII).
- Composition over inheritance; inject external dependencies (DB, HTTP, clock) so they can be mocked.
- Idempotent migrations, deploy scripts and retried operations.

## Tests
- Full mode needs every level: unit, integration/API, E2E (Playwright) on critical paths, OpenAPI contract tests. PoC mode: smoke tests only.
- Testing pyramid; Arrange–Act–Assert; test behaviour, not implementation.
- Put the requirement ID in each test name, e.g. `[REQ-004]`, so `/analyze` can trace it.
- Coverage ≥ 80% on new/changed lines; no retroactive target for existing code.

## Accessibility
- Frontends meet WCAG 2.1 AA: semantic HTML, keyboard navigation, contrast. Checked in review and by automated axe/Playwright checks.

## Required docs
- README and `docs/runbook.md`; ADRs for key choices; API docs from the OpenAPI spec; at release `docs/user-guide.md` and `docs/handover.md`.
- Update docs in the same PR when behaviour changes.
