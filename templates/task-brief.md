# <KEY>: <task title>
<!-- Written by the planner to docs/tasks/<KEY>.md. The engineer starts from this file alone, in a fresh context:
     everything needed to do the task is here or linked from here. -->

**Story:** <story key> · **Requirement IDs:** REQ-xxx, REQ-yyy · **Labels:** backend|frontend|devops|qa|docs · **Estimate:** S|M
**Risk:** risk:low|medium|high — <why; high = auth, payments, personal data, data migrations, infrastructure or production config>
**Depends on:** <keys, or "none">

## Goal
<One or two sentences: the behaviour that exists when this task is done.>

## Context
- Files to change or add: `path/to/file`, …
- Interfaces to use or respect: <API endpoints from docs/api/openapi.yaml, functions, schemas, events>
- Read only if needed: <specific sections of docs/architecture.md or ADRs>

## Constraints
- <e.g. no new dependencies; must use the existing repository pattern; response < 300 ms>

## Out of scope
- <what not to do here, even if it looks related; it becomes a comment on the item instead>

## Done when
- [ ] Acceptance checks: <Given/When/Then from the story that this task covers>
- [ ] End-to-end check: `<one command that proves it, e.g. npm test -- leave-request && curl -fsS localhost:3000/api/leave-requests>`
- [ ] Tests named with the requirement IDs, lint and tests green (verification hook)
