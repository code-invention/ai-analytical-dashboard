# Client 360: Projects section (design spec, 2026-12-08)

**Origin:** Tech Lead decision, 2026-12-08 (main session): Client 360 shows the full TeamOS project details in sprint 2. The project details go into a full-width "Projects" section below the hours chart. This reverses the earlier layout "projects only on the TeamOS card".
**Author:** planner. **Plan:** `docs/plan.md`, section "Client 360 TeamOS projects". **Tasks:** AIAD-408 (layout), AIAD-397 (start date and links), AIAD-398 (text sections), AIAD-399 (team table).
**Layout decision:** Tech Lead 2026-12-08 (main session), including the summary TeamOS card. **Board:** 08 A · SaaS dashboard (`docs/design/boards/08-dashboard-templates-a-e.png`; source: `design.url` in `project/project.yaml`). The boards are company templates. They have no frame for a project card with text sections. This spec puts the section together from 08 A parts and design-system components. A reviewer compares the screenshots against this spec and board 08 A.

## Page order at 1280 px and 1536 px

1. Page header with the client name and the source badges (AIAD-318, no change).
2. Stat row (AIAD-318, no change).
3. A 2/3 + 1/3 row: the hours per person chart (2/3) and the **TeamOS summary card** (1/3). This keeps the 08 A row "Revenue" chart + "Top plans".
4. The **Projects section**, full width (new). It matches the place of the 08 A full-width "Recent transactions" card.
5. Deals table card, delivery health card, source records (no change).

## TeamOS summary card (1/3 column)

**Decision (Tech Lead 2026-12-08, main session):** the card stays, as a summary. It does not list the projects. Reason: the 2/3 + 1/3 row of board 08 A stays complete, and the empty and unlinked states keep their place.

| Element | Spec | 08 A reference |
| --- | --- | --- |
| Header | Title "TeamOS projects", TeamOS source tag (as today) | "Top plans" card header |
| Count | "<n> projects" (`text-body`, strong) | — |
| Status rows | One row per project status: the status as text on the left, the count on the right (mono, right-aligned). Sorted by count, then by name. A project without status counts as "No status". No bars: the count is text, not colour. | "Top plans" rows (label left, value right) |
| Link | "See all projects" as an in-page link to the Projects section (`href="#client-projects"`) | "View all" link |
| Empty and unlinked | Unchanged texts of AIAD-396 ("No TeamOS project names this client yet…", "No linked record"). The Projects section is then not on the page. | 06 "Empty" (compact) |

## Projects section (full width)

- A `<section aria-labelledby="client-projects-title">` with `id="client-projects"`. Heading `h2` "Projects", with the meta "<n> from TeamOS" in `text-text-muted`. Same header style as the 08 A "Recent transactions" card.
- One card per project (design-system Card, entity card), stacked in one column, `gap-6` (24 px) between cards. Order: the order of `teamos.projects[]` from the API.
- Semantic tokens only. Status as text in a Badge (never colour only). WCAG 2.1 AA (REQ-076).

### Project card

| Part | Content | Task | Reference |
| --- | --- | --- | --- |
| Header | Project name as `h3`; status Badge with text; the project name links to the project page as in AIAD-396 (`safeHref`, accessible name "Open <project> in TeamOS"; plain text when `safeHref` returns null) | AIAD-408 | 08 E project header ("[Project name]", due line); 08 A status pill |
| Meta line | "Started <date>" (AIAD-397) · "Edited <date>" (AIAD-408), `text-caption text-text-muted` | AIAD-408, AIAD-397 | 08 A "updated just now" meta |
| Links row | One link per stored URL, in this order: PRD, Figma, GitHub backend, GitHub frontend, Board, Shared folder, Teams channel. Inline list, ghost link style, accessible name "Open <label> of <project> (new tab)". No link for a null value. | AIAD-397 | 08 A "Export" secondary button style |
| Text sections | Three columns at 1280 px and wider: "Overview", "Success criteria", "Business value". Heading `h4` in the label style. Plain text, line breaks kept, list lines start with "- "; a nested line keeps its two-space indent (`whitespace-pre-wrap`, AIAD-425), and long lines wrap. Each text shows at most 4 lines; when the text does not fit in 4 lines, a "Show more" button follows it (see below). A missing section is not shown; when all three are missing, the row is not shown. | AIAD-398 | No frame: typography tokens (`text-label`, `text-body`) |
| Team table | DS table: caption "Team of <project>", headers Role, Name, Responsibilities (`<th scope="col">`, mono uppercase on `bg-subtle`), plain text. No email column. Not shown when `team` is null. | AIAD-399 | 08 A "Recent transactions" table |

### "Show more" control (AIAD-398)

- A `<button type="button">` right below the text, ghost style. Text "Show more" when shortened, "Show less" when open.
- `aria-expanded="false|true"` and `aria-controls` = the id of the text block. Accessible name "Show more of <section> of <project>" (and "Show less of …").
- Keyboard: reachable with Tab; Enter and Space toggle it; the focus stays on the button. Visible focus ring from the design system.
- Shortened state: CSS line clamp at 4 lines (`line-clamp-4`). The full text stays in the DOM, so a screen reader reads all of it.
- The button shows exactly when the clamped block overflows: `scrollHeight > clientHeight` on the `line-clamp-4` block, measured in the browser after render and again on every resize (a `ResizeObserver` on the block). So no text is ever hidden without a button, and a text that fits in 4 lines has no button. While the text is open, the button stays, so the user can close it.
- Tests: unit tests set `scrollHeight` and `clientHeight` of the block (jsdom has no layout) for the overflow and the no-overflow case. A Playwright test at 1280×800 and 1536×900 checks the real layout: every clamped block whose `scrollHeight` is greater than its `clientHeight` has a "Show more" button, and a short text that fits has none.

## Screenshots (every task above)

Each task saves full-page PNGs of Client 360 at 1280×800 and 1536×900 (Chromium) with synthetic data: one client with two projects (one with every part, one with only name and status) and a client with no project. The PR body shows each PNG next to board 08 A and this spec, with a table of the elements above: "matches" or "differs: <reason>". No waiver. A part that a later task builds is "not yet: AIAD-<key>".
