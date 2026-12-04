---
key: AIAD-320
type: task
title: "Restyle the Chat page: conversation sidebar, message bubbles, progress
  steps and composer"
status: done
parent: AIAD-47
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 2114
---
## Goal
The Chat page looks like the AI application template: a conversation sidebar with "New conversation" and conversations grouped by Today, Last 7 days and Older; a conversation header; user messages as right-aligned bubbles and assistant answers as labelled AI output; the status steps as a progress list; and a composer card with suggestions, a character count, a send icon button and the AI disclaimer. Today the page has a plain session list and flat grey and white boxes.

Brief: [docs/tasks/AIAD-320.md](../../tasks/AIAD-320.md) · Requirements: REQ-035, REQ-076 · Sprint: 2 · Branch: `feat/AIAD-320-chat-ui`

## Areas likely touched
- `frontend/src/features/chat/ChatPanel.tsx`, `SessionList.tsx`, `strings.ts`, new `frontend/src/features/chat/Composer.tsx` and `MessageItem.tsx` (move `Message` there), `frontend/src/routes/chat.tsx` (page layout), `frontend/src/features/chat/chat.test.tsx`, `frontend/e2e/chat.spec.ts` (only selectors that change), new `frontend/e2e/screens/aiad-320.spec.ts`.

## Acceptance checks
- Given sessions from today, from 3 days ago and from last month, when the Chat page opens, then the sidebar groups them under "Today", "Last 7 days" and "Older", and the current one has `aria-current` (REQ-035).
- Given a sent question, when the answer streams, then the user bubble is right-aligned, the status steps show as a live list with the current step, and the answer shows the "AI-generated" label (REQ-035).
- Given an empty conversation, when the user picks a suggestion chip, then the composer contains its text and focus moves to the textarea.
- Given the Chat page opened with `?dashboardId=<id>`, when it renders, then the header shows the dashboard context line and messages still send the dashboard ID (existing AIAD-302 test green).

## Dependencies
- AIAD-313
- AIAD-314

## Log
- 2026-12-04 (planner): created (Tech Lead request 2026-12-04: UI from the design boards and real data on Dev, docs/plan.md §13)
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (planner): brief updated: board screenshot files in docs/design/boards/ for the screenshot check (Tech Lead, docs/plan.md §13)
- 2026-12-04: ready -> in_progress
- 2026-12-04: in_progress -> in_review
- 2026-12-04: Out of scope noted: no Stop generating button (useChatStream has no abort). Sessions group by createdAt because the API returns no updatedAt.
- 2026-12-04 (orchestrator): in_review -> done
