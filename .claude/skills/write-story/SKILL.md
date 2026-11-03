---
name: write-story
description: Format for epics, user stories, acceptance criteria and bug reports. Use when writing requirements or creating work items.
---
**Story** (in `docs/requirements.md` each story is a `### REQ-xxx: <title>` heading; the ID never changes)
```
Title: REQ-xxx <verb> <object> (max 10 words)
As a <persona>, I want <goal>, so that <benefit>.
Acceptance criteria:
- Given <context>, when <action>, then <result>.
Notes: links, designs, constraints
Definition of done: tests tagged [REQ-xxx], docs, reviewed, deployed to Dev
```
**Bug**
```
Title: <what is broken> on <where>
Environment: dev | staging; version/commit
Steps to reproduce: 1. 2. 3.
Expected / Actual
Severity: critical | major | minor
Linked story: <key>, requirement: REQ-xxx
```
Stories must be independent, negotiable, valuable, estimable, small and testable (INVEST).
