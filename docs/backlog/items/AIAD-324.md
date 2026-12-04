---
key: AIAD-324
type: task
title: Render chat answers as safe Markdown and show sources as numbered chips
status: done
parent: AIAD-48
labels:
  - frontend
  - risk:medium
  - sprint-2
estimate: M
rank: 2124
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/230
---
## Goal
Assistant answers render Markdown: headings, bold, lists, tables (DS table style), inline code and code blocks (mono), and links that open safely. The Sources section shows numbered source chips and a collapsible details part with metrics, freshness, queries and tool calls. Today answers show Markdown syntax as plain text (for example "- item"), and the sources are a plain list.

Brief: [docs/tasks/AIAD-324.md](../../tasks/AIAD-324.md) · Requirements: REQ-035, REQ-036, REQ-069, REQ-076 · Sprint: 2 · Branch: `feat/AIAD-324-chat-markdown`

## Areas likely touched
- new `frontend/src/features/chat/Markdown.tsx` + `Markdown.test.tsx`, `frontend/src/features/chat/MessageItem.tsx` (use `Markdown` for assistant text only; user text stays plain), `frontend/src/features/chat/AnswerSources.tsx` + `AnswerSources.test.tsx`, `frontend/src/features/chat/strings.ts`, `frontend/package.json` (+ lock), new `frontend/e2e/screens/aiad-324.spec.ts`.

## Acceptance checks
- Given an answer with a list, a table, bold text and a code block, when it renders, then the list is a `ul`, the table is a DS-styled `table` with headers, and the code is a mono block (REQ-035).
- Given an answer that contains `<img src=x onerror=alert(1)>`, `<script>` or a `javascript:` link, when it renders, then no element with an event handler, no script and no `javascript:` href exists in the DOM (REQ-069; Vitest).
- Given an answer with sources (2 metrics, one draft, 2 freshness entries, 1 query), when it renders, then it shows 4 numbered chips with versions and the draft tag, and "Show queries and tool calls" expands to the SQL by keyboard (REQ-036, REQ-076).
- Given a finished answer, when the user activates "Copy answer", then the raw text is in the clipboard (mocked).

## Dependencies
- AIAD-320

## Log
- 2026-12-04 (planner): created (Tech Lead request 2026-12-04: UI from the design boards and real data on Dev, docs/plan.md §13)
- 2026-12-04 (planner): brief updated: board screenshot files in docs/design/boards/ for the screenshot check (Tech Lead, docs/plan.md §13)
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (frontend-engineer): ready -> in_progress
- 2026-12-04 (frontend-engineer): in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
