# Accessibility check: keyboard only and 200% zoom (AIAD-220)

## Who did this check

An AI agent did this check. The agent drove real browsers with scripted key presses and read screenshots. It was not a person, and no screen reader was used.

The Tech Lead decides before Gate 4 whether a person repeats a part of this check. See "Where a person adds the most value".

## Changed after this check

The Tech Lead page review of 2026-12-15 changed pages after this check. The pages "Capacity and delivery" (`/dashboards/capacity`) and "Upload data" (`/uploads`) do not exist any more. The upload is a card on the Data sources page, and its file control is a new box with a "Browse files" button. The pages Management Overview, Dashboards, Metrics, Chat and Client 360 are rebuilt. The results below describe the pages of commit 8d9749f8. The changed pages need a new check before Gate 4.

The Tech Lead page review of 2026-12-16 changed the Data sources page again. The source cards, the "Manage" panel and the connect dialog have a new design: product logos (decoration, empty `alt`), counts as figures, a progress bar in the connect dialog, and "Remove access" at the bottom of the "Manage" panel. The title of a dialog shows the focus ring only when the last input was a key; after a click the title has the focus without a ring (AIAD-418 stays true for a keyboard user). The automated axe checks and the keyboard tests of these parts pass. A manual keyboard check and a screen reader check of the new design are open before Gate 4.

The Tech Lead page review of 2026-12-16 also merged the pages "Audit log" (`/admin/audit`), "AI usage" (`/admin/ai-usage`) and "AI caps" (`/admin/ai-caps`) into one page "AI usage and audit" (`/admin/ai`). The three old pages do not exist any more. The new page has two cards with a progress bar and a status word, a bar chart with a text summary (`role="img"`) and a table of the same numbers behind "Show the numbers", the caps as a dialog, and the audit log as a table with filter lists and a details dialog. The hover text of a bar has no keyboard path: the numbers table gives the same values. The automated axe checks of the page and of its two dialogs pass. A manual keyboard check and a screen reader check of this page are open before Gate 4.

## Summary

| Item | Value |
|---|---|
| Task | AIAD-220 |
| Date | 2026-12-15 |
| Commit under test | 8d9749f8 (`development`) |
| Build | Local build of commit 8d9749f8, run with `vite preview` on port 4173, mocked API, synthetic data. Not Dev, not Staging. |
| Chrome | 158.0.8127.108 |
| Edge | 159.0.4402.55 |
| Firefox | 159.0 |
| Playwright | 1.65.1 |
| Pages checked | 22 routes and 1 view-only variant (23 page variants) |
| Result at 100% | 19 of 23 page variants pass the keyboard check. 4 fail because of bugs: Chat (AIAD-483), Risk thresholds (AIAD-484), Dashboard detail (AIAD-485) and AI usage (AIAD-486). |
| Result at 200% | 22 of 23 page variants fail, because the sidebar cannot be reached (AIAD-482). Only "No access" passes. Four dashboard pages also show a cut-off chart (AIAD-487). Other content is intact. |
| REQ-076 | Not met while AIAD-482 (major) and AIAD-484 to AIAD-487 (minor) are open. AIAD-483 (critical) is fixed after this check; see "Bugs filed". |
| REQ-083 (supported desktop browsers) | The check ran in Chrome, Edge and Firefox. Versions are above. |
| Bugs filed | 6 (1 critical, 1 major, 4 minor) |
| `e2e/a11y.spec.ts` | 50 passed, 2 skipped (the 2 Firefox axe dialog tests, known as AIAD-295) |

The test used no real data. The test did not run on Dev or Staging, because the instruction for this run says that Dev holds real data. No Docker was used. The suite result below is a local run. CI skipped the frontend jobs for this docs-only PR, so CI does not prove it.

## Method

### Keyboard

- The agent used real key presses (Tab, Shift+Tab, Enter, Space, arrow keys, Escape) through Playwright. It did not click.
- For each page the agent pressed Tab through the full page. For each stop it recorded the element, the visible focus indicator, and whether another element covered it.
- The agent compared a screenshot with focus and a screenshot without focus to confirm a visible focus indicator.
- For each function the agent checked five points: reachable, works, visible focus, logical order, no keyboard trap. After each dialog closed, the agent checked that focus returned to the opener or to a near element.

### 200% zoom (one method for all browsers, ADR-015)

- The agent set the viewport to 640 x 400 CSS px with a device scale factor of 2.
- This equals a 1280 x 800 window at 200% browser zoom. The `aiad-202` and `aiad-206` specs use the same method.
- The app sets `min-width: 1280px`. At a 640 px viewport the page is 1280 CSS px wide and scrolls sideways. ADR-015 allows this.
- The agent read the full-page screenshot of each page. It looked for cut-off text, overlap, unreachable controls and lost content.
- The agent did not use the browser zoom menu. It used emulation. See "Limits".

### WCAG 2.2 on the Data sources page (REQ-076)

- 2.4.11 Focus not obscured: `elementFromPoint` at the centre and four corners of each focused element, and an in-viewport check.
- 2.5.8 Target size: a script applies the 24 px rule, the spacing exception and the inline-link exception.
- 3.3.8 Accessible authentication: a synthetic paste event on the token field.

## WCAG 1.4.10 Reflow exception (ADR-015)

ADR-015 sets a minimum width of 1280 px. WCAG 1.4.10 Reflow (no sideways scroll at 320 CSS px) is a documented exception, not a pass. At 200% zoom the page scrolls sideways. This is by design.

WCAG 1.4.4 Resize text still applies. The 200% results below judge 1.4.4, not 1.4.10. The Tech Lead records the exception in the Gate 4 pack.

## Results per page

Key: P = pass, F = fail. Order in each cell: Chrome / Edge / Firefox. A page or function with a filed bug is F, not P. "Keyboard" is the Tab walk plus the function checks at 100% zoom. "200%" is the screenshot review plus the walk at 640 x 400. A page fails at 200% because of AIAD-482 when its sidebar has more links than fit at 400 px, which is true for every signed-in role. "No access" has only six links, and they fit. Apart from the chart clip (AIAD-487), the page content is intact. Where a bug applies, it applies in all three browsers (AIAD-483 was reproduced in each; AIAD-487 in Chrome and Firefox, and visible in the Edge screenshots).

| Page | Route | Keyboard | 200% | Bugs |
|---|---|---|---|---|
| Home | `/` | P / P / P | F / F / F (sidebar) | AIAD-482 |
| Management overview | `/dashboards/overview` | P / P / P | F / F / F (sidebar, chart clip) | AIAD-482, AIAD-487 |
| Capacity and delivery | `/dashboards/capacity` | P / P / P | F / F / F (sidebar, chart clip) | AIAD-482, AIAD-487 |
| Dashboards list | `/dashboards` | P / P / P | F / F / F (sidebar) | AIAD-482 |
| Dashboard detail | `/dashboards/$id` | F / F / F (AIAD-485: focus lost after chip removal) | F / F / F (sidebar, chart clip) | AIAD-482, AIAD-485, AIAD-487 |
| Dashboard, view-only user | `/dashboards/$id` | P / P / P | F / F / F (sidebar, chart clip) | AIAD-482, AIAD-487 |
| Chat | `/chat` | F / F / F (AIAD-483: an answer with a widget or proposal blanks the app) | F / F / F (sidebar) | AIAD-482, AIAD-483 |
| Metrics | `/metrics` | P / P / P | F / F / F (sidebar) | AIAD-482 |
| Clients | `/clients` | P / P / P | F / F / F (sidebar) | AIAD-482 |
| Client 360 | `/clients/$id` | P / P / P | F / F / F (sidebar) | AIAD-482 |
| Upload data | `/uploads` | P / P / P | F / F / F (sidebar) | AIAD-482 |
| Risk thresholds | `/settings/risk` | F / F / F (AIAD-484: focus lost after Save) | F / F / F (sidebar) | AIAD-482, AIAD-484 |
| Data sources | `/admin/data-sources` | P / P / P | F / F / F (sidebar) | AIAD-482 |
| Map clients | `/admin/mapping/clients` | P / P / P | F / F / F (sidebar) | AIAD-482 |
| Map projects | `/admin/mapping/projects` | P / P / P | F / F / F (sidebar) | AIAD-482 |
| Map people | `/admin/mapping/people` | P / P / P | F / F / F (sidebar) | AIAD-482 |
| Review clients | `/admin/data-sources/$source/review-clients` | P / P / P | F / F / F (sidebar) | AIAD-482 |
| Audit log | `/admin/audit` | P / P / P | F / F / F (sidebar) | AIAD-482 (see also AIAD-477) |
| AI usage | `/admin/ai-usage` | F / F / F (AIAD-486: focus lost after Day or Month) | F / F / F (sidebar) | AIAD-482, AIAD-486 |
| AI caps | `/admin/ai-caps` | P / P / P | F / F / F (sidebar) | AIAD-482 |
| No access | `/no-access` | P / P / P | P / P / P | none |

Notes on the table:

- 100% zoom: on every page, every stop in the Tab walk has a visible focus indicator, no stop is covered, the order is logical, and no keyboard trap was found. The four F cells come from function checks (focus lost, or the app crashed), not from the Tab walk. The end of each walk wraps to the first element in headless mode. This is the browser wrap, not a trap.
- 200% zoom screenshot coverage: the agent read the full-page screenshot of all 23 page variants in Chrome (23 of 23), Edge (23 of 23) and Firefox (23 of 23). For Edge and Firefox the agent read them as contact sheets at about one quarter scale. Layout, overlap, cut-off and lost content are visible at that scale. Small text details are not. The agent found no new defect in Edge or Firefox. The chart clip (AIAD-487) shows in both. The sidebar is cut off in both (AIAD-482).
- The Tab walk showed "centre covered" for table row buttons on the Recent bookings table. The cause is an empty toast strip at the bottom right (about 8 px high, fixed). It takes pointer hits only. This is an observation, not a bug.

## Functions checked

Result in all three browsers at 100%, and in Chrome and Edge at 200%, unless a note says otherwise. A function with a filed bug is marked Fail, not Pass.

| Area | Functions checked by keyboard | Result |
|---|---|---|
| Shell | Skip link and its target. Sidebar links by Enter. Tenant select by arrow keys. Account menu: open, arrows, Escape returns focus. | Pass at 100%. Fail at 200% (AIAD-482): the sidebar links below the fold. |
| Dashboards list | Tabs with arrow keys. New dashboard dialog: open by Enter, Escape returns focus, focus stays inside, empty submit shows an error, create navigates. | Pass |
| Chat | Pick a session. Suggestion chip. Shift+Enter makes a new line. Enter sends. Answer streams and focus stays on the composer. Sources open with Enter and close with Space. Approve by Enter moves focus to the result. Reject by Space. Copy button reachable. | Fail (AIAD-483). Plain answers pass. An answer with a widget or proposal blanks the app. |
| Dashboard filters | 30 days by Enter. Custom range by Space. Invalid range shows an error. Client combobox picks a client. Remove a client chip. | Fail (AIAD-485): focus is lost after chip removal. The other functions pass. |
| Widgets and drill panel | Open by Enter or Space (value and KPI). Heading gets focus. Tab stays inside. Escape and Close return focus to the opener. | Pass |
| Table widget | Show as table. Filter rows. Group by (disabled by design on a paged server table). Export CSV by Enter downloads. Sort by Enter and Space sets `aria-sort`. Next page keeps focus. | Pass |
| Arrange grid | Arrange. Move right by Enter. Make taller by Space. "Layout saved" status. Shift+Tab back. | Pass |
| Add widget and Share dialogs | Enter opens. Tab stays inside. Escape returns focus. "Dashboard shared." appears. | Pass |
| Uploads | File input reachable. Upload by Enter. Mapping heading gets focus. Edit a name. Change a type. Drop a column by checkbox. Confirm by Enter. | Pass. The native file picker is not checked. |
| Metrics | Filter. Open a metric detail. | Pass |
| Client 360 | Open from the clients list. At-risk badge visible with rule text. | Pass |
| Risk thresholds | Validation error shown. Save by Space shows a toast. | Fail (AIAD-484): focus is lost after Save. Validation and the toast pass. |
| Mapping | Rename and link dialogs. Escape returns focus. | Pass |
| Pages to leave out of TeamOS | Since 2026-12-16 the list is a dialog on the TeamOS card of the Data sources page, not a page. Add. Remove with a confirmation in the dialog. Escape returns to the list. A confirmed removal moves the focus to the field. | Not checked by hand after the move. The automated checks in `frontend/e2e/screens/aiad-203.spec.ts` pass in Chromium and Firefox (keyboard, axe in Chromium, 200% zoom). |
| Audit log | Filter submit. Open an entry. | Pass |
| AI usage | Day and Month buttons. | Fail (AIAD-486): the buttons work, but focus is lost after the press. |
| AI caps | Invalid value shows an error. | Pass |
| Data sources | Connect HubSpot dialog, steps 1 to 4. Wrong token then right token. Back. Start-now confirmation. Escape. Focus returns near the opener. TeamOS list. Manage Jira panel. | Pass. Chrome and Edge at 100% and 200%. Firefox at 100%, and the HubSpot dialog at 200%. |

Count: 19 function areas, with about 75 single functions.

### Not checked

| Item | Reason |
|---|---|
| Firefox function checks at 200% (all except the Tab walk, screenshots and the HubSpot dialog) | The runs timed out under load. The agent did not count them as passed. |
| Chat stop control | No stop control exists. The composer shows only Send, disabled while the answer streams. This is not an accessibility defect unless a requirement asks for a stop control. |
| Native file picker (OS dialog) | Playwright cannot drive it. The agent set the file in the input by script. |
| Screen reader output | No screen reader was used. |
| Real browser zoom (menu or Ctrl and plus) | The agent used emulation. |
| Touch and mobile target use | Not in scope of a keyboard check. |
| Real data, Dev, Staging | The instruction for this run says that Dev holds real data. The mock uses synthetic data. |
| Other forms for the focus loss in AIAD-484 | The agent checked `/settings/risk` only. The bug text says so. |
| Fine text detail in the Edge and Firefox 200% screenshots | The agent read all 23 pages in each browser, but as contact sheets at about one quarter scale. Layout is checked. Small-text rendering is not checked there. Chrome was read at larger scale. |

## WCAG 2.2 on the Data sources page (REQ-076)

Browsers: Chrome, Edge, Firefox. Zoom: 100% and 200%.

| Criterion | Result | Evidence |
|---|---|---|
| 2.4.7 Focus visible | Pass | Visible indicator on every stop, by screenshot compare. |
| 2.4.11 Focus not obscured (minimum) | Pass at 100%. At 200% only the sidebar links are outside the viewport (AIAD-482). | No sticky header or toast hides a focused element on this page. |
| 2.5.8 Target size (minimum) | Pass | All targets are 24 px or more, or use the spacing exception or the inline-link exception. The Home breadcrumb is 37 x 18 px and passes by the spacing exception. The TeamOS radio shows 13 x 13 px, but its label is 470 x 24 px and is the target, so it passes. |
| 3.3.8 Accessible authentication (minimum) | Pass | The token field (`type=password`, `autocomplete=new-password`, `maxlength 4096`) accepts paste, has a Show and Hide toggle, and has no cognitive test. |

## Bugs filed

AIAD-483 has parent AIAD-47 (chat, REQ-035); the other bugs have parent AIAD-88. All bugs have the labels `frontend` and `risk:low`, and no sprint label. Each was reproduced at least twice in at least one browser. AIAD-483 was reproduced twice in Chrome and once per answer type (widget, proposal) in Edge and Firefox. AIAD-487 was reproduced twice in Chrome and once in Firefox, and is visible in the Edge screenshots.

| Key | Severity | Page | Summary | Browsers | WCAG / REQ |
|---|---|---|---|---|---|
| AIAD-482 | major | All pages with the sidebar | Sidebar links below the fold cannot be seen or reached at 200% zoom. The sidebar is `sticky h-screen` with no scroll. A Management-only user loses "Upload data" and "Risk thresholds". | Chrome, Edge, Firefox | 1.4.4, 2.4.7 (2.4.11 on Data sources) |
| AIAD-483 | critical | Chat | A chat answer with a widget or proposal blanks the app (React error 31) when `/api/query` returns columns as `{name,type}`. The existing `chat.spec.ts` mocks plain strings, so no test sees it. | Chrome, Edge, Firefox | REQ-035, REQ-042, REQ-076 |
| AIAD-484 | minor | Risk thresholds (and likely other forms) | Focus falls to `body` after a keyboard Save because the loading button becomes `disabled`. | Chrome, Edge, Firefox | 2.4.3 |
| AIAD-485 | minor | Dashboard detail | Focus falls to `body` after a client chip is removed by keyboard. | Chrome, Edge, Firefox | 2.4.3 |
| AIAD-486 | minor | AI usage | Focus falls to `body` after Day or Month is pressed. | Chrome, Edge, Firefox | 2.4.3 |
| AIAD-487 | minor | Dashboard detail, Management overview, Capacity and delivery | Bar and line charts have a fixed 560 px width. In a 468 px card they are cut off (third bar and the label "Gamma"). | Chrome, Firefox (visible in Edge) | 1.4.4, REQ-024 |

AIAD-483 is fixed in its own PR (branch `fix/AIAD-483-chat-widget-columns`). `chat.spec.ts` now uses the real column shape in Chromium and Firefox. This document describes commit 8d9749f8, so the result of the Chat row stays. The keyboard check of the fixed chat was not repeated.

Known items that the agent did not file again: AIAD-477 (audit log table clipped at 1280 px), AIAD-418 (dialog footer at 200% height, done), AIAD-295 (Firefox axe crash).

## Automated suite

Command: `cd frontend && npx playwright test e2e/a11y.spec.ts`, Chromium and Firefox, against the same preview server.

Result: 50 passed, 2 skipped, 1.7 minutes. The 2 skipped tests are the Firefox axe dialog tests (AIAD-295).

The suite does not find AIAD-482 to AIAD-487. It does not test 200% zoom with a short viewport. It does not test the real chat column shape. It does not test focus after save.

## Observations (not filed as bugs)

- Two "Dashboards" breadcrumb stops exist: one in the top bar and one in the page header.
- The drill panel links "Open Client 360 for <id>" use a raw UUID in the name. 12 links have the same name pattern.
- After a route change by link, focus is on `body` or on the clicked link, depending on the page.
- The empty toast strip at the bottom right takes pointer hits.
- The focus ring is clipped at the right and bottom edge on "Person 17 Example".
- The `a11y.spec.ts` route guard (regex `^\s*path: '`) misses the three inline routes `/admin/audit`, `/admin/ai-usage` and `/admin/ai-caps`. The `aiad-206` spec covers axe for these three.
- Firefox headless has focus quirks (a Tab from a script-focused textarea). The agent saw them only in the harness, and does not count them as defects.

## Limits

- An AI agent did the check. Its judgement of "logical order" and "looks cut off" comes from scripted metrics and screenshots, not from a person using the app.
- No screen reader was used. Names, roles and live regions are checked by axe in `a11y.spec.ts` only, not by listening.
- The 200% zoom is emulation (640 x 400 CSS px at scale 2). Real browser zoom can differ in text size rules and in dialog layout.
- Browsers ran headless. Focus rules can differ in a window with a real user profile.
- The API was mocked with synthetic data. Real data can make longer text, more rows or other shapes.
- Firefox function checks at 200% are incomplete (see "Not checked").
- The axe suite ran in Chromium and Firefox only, as in CI. It did not run in Edge.
- A problem outside the listed pages and states is not covered.

## Where a person adds the most value

The Tech Lead decides before Gate 4 whether a person repeats a part. The parts with the most value:

1. Screen reader use on Chat (streaming answers, approve and reject), the drill panel, dialogs, and the Data sources connect dialog. No screen reader was used here.
2. The native file picker on Upload data. The agent could not drive it.
3. Real browser zoom at 200% in each target browser, on the dashboard detail page and the dialogs.
4. The sidebar at 200% after the fix for AIAD-482. A person confirms that every link is reachable.
5. The tab order and focus return on pages where the agent saw different focus after a route change.

## Follow-ups (proposed, not done)

1. Add a Playwright test at 640 x 400 that checks every sidebar link is reachable (AIAD-482).
2. Done with the fix of AIAD-483: a chat widget test with the real `{name,type}` column shape.
3. Add a focus-return test after Save, chip removal and Day and Month (AIAD-484, 485, 486).
4. Fix the route-guard regex in `a11y.spec.ts` so it sees inline routes.
5. Add a chart test in a narrow card (AIAD-487).
