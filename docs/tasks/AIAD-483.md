# AIAD-483: Show a chat answer with a widget when the API returns columns as objects

**Story:** AIAD-47 · **Requirement IDs:** REQ-035, REQ-042, REQ-076 · **Labels:** frontend · **Estimate:** S · **Sprint:** none (Tech Lead request of 2026-12-15)
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-220
**Branch:** `fix/AIAD-483-chat-widget-columns` off `development`

## Goal
A chat answer or a widget proposal shows its chart or table. Before the fix, the whole app goes blank, because `POST /api/query` returns each column as `{ name, type }` and `ChatWidget` expects a string.

## Context
- Files to change or add:
  - `frontend/src/widgets/query-result.ts` (new): the one conversion from an API result to widget data
  - `frontend/src/features/chat/ChatWidget.tsx`, `frontend/src/features/dashboards/useDashboardQuery.ts`: use it
  - `frontend/src/features/chat/chat.test.tsx`, `ProposalCard.test.tsx`, `frontend/e2e/chat.spec.ts`: mocks with the real API shape
  - `docs/qa/accessibility-check.md`: state of the bug, and the open wording points of the PR #418 review
- Contract: `docs/api/openapi.yaml` (`QueryResult`); backend: `backend/src/aiad/api/query.py`.

## Out of scope
- AIAD-482 and AIAD-484 to AIAD-487.

## Done when
- [ ] Given a chat answer with a widget and the real API shape, when it shows, then the table has its column names and the app does not crash (REQ-035).
- [ ] Given a widget proposal with the real API shape, when it shows, then the preview renders and the approve and reject buttons work (REQ-042).
- [ ] The dashboards behave as before.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/chat && npx playwright test e2e/chat.spec.ts`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE.
