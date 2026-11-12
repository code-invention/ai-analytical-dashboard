---
status: accepted   # proposed | accepted | superseded
date: 2026-11-12
---
# ADR-015: Minimum width 1280 px; WCAG 1.4.10 Reflow is out of scope

## Context
REQ-076 asks for WCAG 2.1 AA. OQ-24 sets a minimum supported width of 1280 px for desktop browsers (architecture, REQ-083 row). WCAG 2.1 success criterion 1.4.10 Reflow (level AA) asks that content fits a 320 CSS px wide viewport without horizontal scrolling, which is a 1280 px window at 400% zoom. The two requirements conflict for the dashboard grid, wide tables and charts. The PR #14 review (AIAD-105) raised the conflict. The Tech Lead delegated the choice on 2026-11-12, so this ADR is accepted; the Tech Lead's merge of the AIAD-234 PR records it (ADR-014).

## Decision
- AIAD supports a minimum width of 1280 px. WCAG 1.4.10 Reflow is a known, documented exception.
- All other WCAG 2.1 AA criteria stay in force, including 1.4.4 Resize text: the layout stays usable at 200% text size (REQ-076), with horizontal scrolling allowed.
- The Gate 4 accessibility report lists this exception.

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **1280 px minimum, Reflow as an exception (chosen)** | Matches REQ-083 and the internal desktop users; no second layout for every page | A documented deviation from AA |
| Full Reflow support | Full WCAG 2.1 AA | A mobile-style layout for every dashboard, table and chart; more frontend work in every sprint; dense dashboards lose most of their value at 320 px |

## Consequences
- Frontend tasks build desktop layouts only. E2E tests check 1280 px, not 320 px. The 200% text-size check is manual, before Gate 4 (AIAD-220).
- If an external client requires full AA conformance, a change request adds Reflow support and supersedes this ADR.
