---
key: AIAD-336
type: task
title: Block Markdown images in chat answers and restore the REQ-049 test tag
status: done
parent: AIAD-48
labels:
  - frontend
  - risk:medium
  - sprint-2
estimate: S
rank: 2126
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/236
---
## Goal
A chat answer never renders an `<img>`: a Markdown image shows as its alt text, so the browser never loads a URL that the model wrote (REQ-069, defence in depth behind the CSP). The answer-sources freshness test carries the `[REQ-049]` tag again. From review findings 1 and 2 of PR #230. Risk: risk:medium. Estimate: S.

Brief: [docs/tasks/AIAD-336.md](../../tasks/AIAD-336.md) · Requirements: REQ-069, REQ-049 · Sprint: 2

## Areas likely touched
- `frontend/src/features/chat/Markdown.tsx`, `frontend/src/features/chat/Markdown.test.tsx`, `frontend/src/features/chat/AnswerSources.test.tsx`

## Acceptance checks
- Given an answer with a Markdown image (remote or data URL), then the DOM has no `img` element and the alt text shows (REQ-069).
- Given an image inside a link, then the link stays with the alt text as its label, and no `img` exists (REQ-069).
- `grep -rn "REQ-049" frontend/src` finds the freshness test (REQ-049).
- End-to-end check: `cd frontend && npx vitest run src/features/chat && npx playwright test e2e/chat.spec.ts --project=chromium`

## Dependencies
- None.

## Log
- 2026-12-04 (planner): created
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (frontend-engineer): ready -> in_progress
- 2026-12-04 (frontend-engineer): in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
