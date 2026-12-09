# AIAD-378 screenshots

Taken with `frontend/e2e/screens/aiad-378.spec.ts` (mocked API, synthetic data).

Files: `none-1280.png`, `created-1280.png`, `failed-1280.png` and the same three with `-200pct` (640 x 400 CSS px at device scale 2, which is a 1280 px window at 200% zoom). The state `pending` shows the same text as `none`.

Board crops: `board-info-banner.png` (board 05, info banner, for `none`, `pending`) and `board-error-alert.png` (board 06, Error panel with an action, for `failed`). Board 10 (template C) has no notice. It gives the page frame only. The success state has no board crop: the design system Alert README lists the `success` status tokens, and no board shows a success banner.

Differences from the boards, with the reason:
- The notice uses the design-system Alert (`radius-lg`, status tokens), not the exact board mock-up, because the Alert component is the shared source of the board banner. The board draws a smaller radius and a bold lead word; the page has one plain sentence, because the brief fixes the text.
- Failed state: the board error panel has a title and a body line. The page has one title and no body, because the brief gives one sentence. A second line shows only when a retry call fails.
- "Try again" is a secondary button on the right, not under the text, because the Alert component allows one action at the end of the row.
- The created state shows no link, because an Admin without the Management role cannot open the dashboards.
- Status shows as text and an icon, not by colour only (REQ-076).
