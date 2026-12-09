# AIAD-382 screenshots and board crops

Taken with `frontend/e2e/screens/aiad-382.spec.ts` (mocked API, synthetic data) at 1280 px and at 200% zoom (a 640 x 400 CSS px window, ADR-015). Each row shows a screenshot next to the crop of the board that is its reference. The crops are in `crops/`. The boards are in `../../boards/`.

AIAD-442 did not change the look of any state. It changed the behaviour only (Escape, Close, the cleared error, the run list refresh, the testing status). The screenshots of the Manage panel are therefore the same as before. The pages behind the dialog changed in other tasks and are not part of the check.

| Screenshot | Board crop | Differences and reason |
| --- | --- | --- |
| `aiad-382-runs-1280.png`, `aiad-382-runs-200pct.png` (run list) | `crops/board-10-users-table.png` (board 10, C, compact table) | The runs table has four columns (Type, Result, Started, Records saved), no row selection and no paging. It is a read-only list in a dialog, and it scrolls inside the dialog (max 12 rem) so the footer stays in view. The status uses the text of the run, not a colour pill. |
| `aiad-382-cleanup-1280.png`, `aiad-382-cleanup-200pct.png` (stopped cleanup) | `crops/board-06-warning-banner.png` (board 06, warning banner) | The warning has a title, a body, a list of counts per type and a button. The board banner has one line only. The colours are the same warning tokens. |
| `aiad-382-remove-1280.png`, `aiad-382-remove-200pct.png` ("Remove access" step) | `crops/board-10-delete-zone.png` (board 10, C, delete zone) and `crops/board-06-danger-row.png` (board 06, danger button) | The board puts a danger zone inside the settings page. Here the step replaces the dialog body and uses the warning tokens, because the step asks for a confirmation and is not a destructive page section. The confirm button is the primary button, not the red danger button. The focus starts on "Keep access" (the safe choice). |
| `aiad-382-cleanup-confirm-1280.png`, `aiad-382-cleanup-confirm-200pct.png` ("Confirm the cleanup" step) | `crops/board-06-warning-banner.png` and `crops/board-06-error-panel.png` (board 06, warning banner and error panel) | Same step layout as "Remove access". The list of records to remove shows below the text. The step shows no error line. After a failed call the step closes and the main view shows the message (the board error panel has the message inside the panel). |
| `aiad-382-jira-unlisted-1280.png`, `aiad-382-jira-unlisted-200pct.png` (Jira project step) | `crops/board-06-danger-row.png` (board 06, secondary and danger buttons) | The saved project that AIAD cannot list shows with a "Remove" button. This state has no own board. The row and the button use the secondary button style. |

Other states without a board crop:
- "Test again" running: the status line "Testing the access…" uses the loading text style of board 06 (`crops/board-06-loading-column.png`, "Saving…"). It is text only, without a spinner. No screenshot, because the state lasts for the time of one call.
