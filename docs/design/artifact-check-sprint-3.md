# Design Artifact check of the sprint-3 screens (AIAD-471)

Date: 2026-12-10. Requirement: REQ-076. Base: `development` at 54766afb.

## How the check ran
- Design source: the Artifact at `design.url` (slug `920e08f9-fe34-4451-9daf-0bf1f21bceb7`). Version id from `list_files`: **1796395924-4837**.
- Files read: `project/Admin.dc.html`, `project/Dashboards.dc.html`, `project/AIApp.dc.html`, `project/Components.dc.html`, `project/States.dc.html`, `project/Responsive.dc.html`. The tokens are the code copy in `frontend/src/index.css`, which `frontend/src/design-tokens.test.ts` guards (no raw hex, font or px value in components).
- Method: the merged code of each screen and the existing screenshots in `docs/design/screens/<key>/`. No new screenshot was needed. All data is synthetic.
- Result: the screens use only semantic tokens. The shared components (`Alert`, `Badge`, `Button`, `Dialog`, `EmptyState`, `ErrorState`) match the Artifact: radius, padding, colours and the focus ring.
- Differences found:
  1. Table header cells: the admin and mapping screens used 12 px, weight 500, `text-text-secondary`, 36 px high; the widget and drill-down tables used 44 px (`h-11`) with `text-text-muted`. The Artifact table uses the mono 11 px overline style, muted text, 38 px high. Fixed in this PR (not in `ClientMapping.tsx` and `ReviewClients.tsx`: see AIAD-476).
  2. The text cells of the AI usage table and of the audit log table were 36 px high (`py-2`). The Artifact row is 44 px. Fixed in this PR with `py-3` on the text cells. The action cells keep `py-2`: they hold a small button, and `py-3` would make the row 52 px. The audit log rows with the action cell were already 44 px.
  3. The widget card title used `text-lg` (a raw size). The Artifact card title is the card heading style. Fixed in this PR (`text-heading-3`, as `CardHeader` does).
  4. The Manage panel runs table had no table style. Fixed in this PR.
  5. Error banners on the people and project mapping screens were `rounded-md px-4 py-2`. The Artifact error pattern is `rounded-lg p-4`, icon at the top. Fixed in this PR (`ClientMapping.tsx`: AIAD-476).
- Not fixed, token scale: the Artifact uses 10 px radius, 14 px padding, a 28 px dialog close button and a 40 px field. The token scale has 8, 12 and 16 px. The code uses the nearest token. No action, no raw value is allowed.
- New bug items: AIAD-476, AIAD-477, AIAD-478.

## Rows

### AIAD-203, PR #325: TeamOS excluded-pages screen (Admin, States)
- Artifact: Admin table and States empty, error and loading patterns.
- Screen: table, notice Alert, empty state, error state, skeleton and remove dialog all use the shared components. The row is 44 px. The remove button is the danger variant, as in the Artifact dialog.
- Difference: table header style (point 1). Action: fixed in this PR.

### AIAD-192, PR #326: Table widget: sort, filter, group, page, export (Dashboards, Components)
- Artifact: Components "Table" (sort buttons in the header, `aria-sort`, pagination below), Dashboards cards (title 15 px, 600).
- Screen (`aiad-192/*.png`): sortable header buttons, 44 px rows, pager below, filter field.
- Differences: header style and 44 px header height (point 1), card title raw size (point 3). Action: fixed in this PR. The Artifact filter is a segmented group; the screen uses a text field and a select for row filter and grouping: the Artifact has no pattern for grouping, so no action.

### AIAD-382, PR #331: Manage panel of a data source (Admin, Components)
- Artifact: Admin settings panel and Components table.
- Screen: status badge, last success, last error, runs table, buttons in a dialog.
- Difference: the runs table had no header fill, no mono header and no row border (point 4). Action: fixed in this PR.

### AIAD-387, PR #336: Project mapping screen (Admin, Components)
- Artifact: Admin table, Components dialog.
- Screen (`AIAD-387/*.png`): table with 44 px rows, link dialog, error banner.
- Differences: table header (point 1) and error banner shape (point 5). Action: fixed in this PR for `ProjectMapping.tsx`.

### AIAD-388, PR #343: People mapping screen (Admin, Components)
- Same as AIAD-387, file `PeopleMapping.tsx`. Action: fixed in this PR.

### AIAD-383, PR #348: Jira deselect confirmation (Admin, States)
- Artifact: States warning colours, Components confirm dialog.
- Screen: a warning Alert inside the connect dialog, Cancel and a primary confirm button.
- Difference: the confirm button is primary. The Artifact confirm of a delete uses the danger button. Action: AIAD-478.

### AIAD-436, PR #361: Export CSV on table widgets (Dashboards)
- Artifact: Dashboards and Admin show "Export" and "Export CSV" as a secondary 34 to 36 px button in the header actions.
- Screen: `Button` secondary, size md, loading state with a spinner.
- Difference: none. Action: none.

### AIAD-418, PR #368: Dialog heading focus ring, 200% zoom footer (Components, States, Responsive)
- Artifact: States "focus is always the 2px blue ring", offset 2 px. Responsive: dialogs keep the action visible.
- Screen (`aiad-418/*.png`): the heading shows the 2 px ring from `:focus-visible`; the footer stays in view at 200%.
- Difference: none. The Artifact has no mobile bottom sheet in scope (desktop only, ADR-015). Action: none.

### AIAD-433, PR #371: Standard dashboards notice and Create now (Admin, Dashboards)
- Artifact: States error and info banners.
- Screen (`aiad-433/*.png`): `Alert` info, success and error with one small secondary action.
- Difference: none. Action: none.

### AIAD-206, PR #372: Admin audit log, AI usage, AI caps (Admin, AIApp)
- Artifact: Admin users table with filters and an inspector panel; AIApp pages show AI output labels.
- Screen (`aiad-206/*.png`): filter form, table, entry details panel, usage table, caps form.
- Differences: table header (point 1), 36 px rows (point 2). Action: fixed in this PR.
- Difference: the audit table is clipped on its left edge at 1280 px in `audit-1280.png`. Action: AIAD-477.

### AIAD-425, PR #373: TeamOS nested lines with indent
- No file of the Artifact shows nested connector lines. The screen uses `Alert`, `Badge` and `Button` only (`aiad-373/*.png`). No visual check against a design is possible. Action: none. Nested-line indent is a pattern the Artifact lacks (comment on this item).

### AIAD-440, PR #375: Updating cue on widgets (Dashboards, States)
- Artifact: States Loading (spinner in buttons, 4 px indeterminate bar, `aria-busy`).
- Screen: a small spinner with the text "Updating", `role="status"`, `aria-busy` on the widget, no animation with reduced motion.
- Difference: the Artifact has no "refresh of old content" pattern. The cue follows the States spinner. Action: none (comment on this item).

### AIAD-195, PR #378: Drill-down panel and client links (Dashboards, Components)
- Artifact: Admin "Document details" inspector (380 px, `aside`, header 14/18 px).
- Screen: a 640 px wide fixed panel with a records table, close button, empty, error and loading states.
- Differences: the table header (point 1, fixed in this PR). The width and the white background differ from the inspector, but the inspector shows document details, not a records table. The Artifact lacks a drill-down pattern. Action: none (comment on this item).

### AIAD-442, PR #381: Manage panel confirm steps (Admin, States)
- Same pattern as AIAD-383. Difference: primary confirm button on "Remove the data". Action: AIAD-478.

### AIAD-420, PR #384: Failed Create client next to the table (States)
- Artifact: States Error (`role="alert"`, border `error-border`, fill `error-bg`, icon, one action).
- Screen (`aiad-420/*.png`): the `Alert` error with the inline field error.
- Difference: none for the dialog. The page banner in `ClientMapping.tsx` is `rounded-md px-4 py-2`. Action: AIAD-476.

### AIAD-423, PR #393: Connect dialog: TeamOS preselection, Finish (Admin, Components)
- Artifact: Components dialog (title 16 px, close button, footer with Cancel and primary).
- Screen: the shared `Dialog` and `StepParts` (read as code, no new screenshot).
- Difference: none beyond AIAD-478 for confirm steps. `ReviewClients.tsx` table header: AIAD-476.

### AIAD-342, PR #356: Test code and one search timer
- No visual change expected. No visual check needed.

### AIAD-389 (QA)
- E2E spec only. No screen. No visual check needed.
