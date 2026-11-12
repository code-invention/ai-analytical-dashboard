---
status: accepted   # proposed | accepted | superseded
date: 2026-11-12
decided_by: orchestrator (choice delegated by the Tech Lead, 2026-11-12); accepted by the Tech Lead's merge of PR #18
---
# ADR-015: Minimum width 1280 px; WCAG 1.4.10 Reflow is out of scope

## Context
REQ-076 asks for WCAG 2.1 AA. OQ-24 sets a minimum supported width of 1280 px for desktop browsers (architecture, REQ-083 row). WCAG 2.1 success criterion 1.4.10 Reflow (level AA) asks that content fits a 320 CSS px wide viewport without horizontal scrolling, which is a 1280 px window at 400% zoom. The two requirements conflict for the dashboard grid, wide tables and charts. The PR #14 review (AIAD-105) raised the conflict. The Tech Lead delegated the choice on 2026-11-12, so this ADR is accepted; the Tech Lead's merge of the AIAD-234 PR records it (ADR-014).

## Decision
- AIAD supports a minimum width of 1280 px. WCAG 1.4.10 Reflow is a known, documented exception.
- All other WCAG 2.1 AA criteria stay in force, including 1.4.4 Resize text: the layout stays usable at 200% text size (REQ-076), with horizontal scrolling allowed.
- The Gate 4 pack lists this exception; AIAD-220 records it with its manual accessibility check.

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **1280 px minimum, Reflow as an exception (chosen)** | Matches REQ-083 and the internal desktop users; no second layout for every page | A documented deviation from AA |
| Reflow for everything except two-dimensional content (WCAG already exempts the grid, tables and charts) | Smaller deviation: only the shell, filters, chat panel and admin forms must reflow | Still a second, single-column layout for every non-chart screen; dashboards place filters and chat beside the grid, so a 320 px layout means a different page structure; little value for an internal desktop tool with no current user who needs it |
| Full Reflow support | Full WCAG 2.1 AA | A mobile-style layout for every dashboard, table and chart; more frontend work in every sprint; dense dashboards lose most of their value at 320 px |

## Consequences
- Frontend tasks build desktop layouts only. E2E tests check 1280 px, not 320 px. The 200% text-size check is manual, before Gate 4 (AIAD-220).
- WCAG exempts two-dimensional content from 1.4.10 anyway, so the exception affects only the non-chart parts of the UI. If a user needs Reflow, the next step is the middle option above, not a full redesign.
- If an external client requires full AA conformance, a change request adds Reflow support and supersedes this ADR.
