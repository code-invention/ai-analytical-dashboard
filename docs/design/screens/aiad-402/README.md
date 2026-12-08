# AIAD-402 screenshots

Mocked API, synthetic data. Each `*-compare.png` shows the AIAD screen (left) next to a crop of the board (right).
`-1280` is a 1280 px viewport. `-zoom200` is a 640 CSS px viewport, which is 200% browser zoom on a 1280 px window.
The app keeps a minimum layout width of 1280 px (ADR-015), so the zoom images show the same layout, scaled down.

Board crops: board 10 template C (Users table) for `populated` and `toast`; board 06 (Loading, Empty, Error) for `empty`, `loading` and `error`.

Differences from the boards and why:
- No toolbar, search, filters, bulk bar or pagination. The brief needs two plain lists, and the lists are short.
- No checkbox column. No bulk action exists in this task.
- The header cells use the same mono uppercase style as the Link suggestions table of AIAD-191. This keeps one table style on the screen.
- The source shows as a tag badge, not a status badge. A source is a label, not a status.
- The actions cell of the clients table is empty. AIAD-406 adds rename and delete there.
- Empty, loading and error states sit under the section heading, not in a card of their own. The screen has three sections, so one card per state would repeat the frame. They use the shared EmptyState, SkeletonText and ErrorState components (AIAD-369).
- The create toast uses the shared Toast component: black surface, bottom right, closes after 8 s. Board 05 shows the same pattern.
