# Task #624 — Mutual funds QA audit, part 3 (P3)

Area: the Mutual funds section (/funds, /funds/screener, /fund-score-screener, /funds/:code, /sip-pulse, the side menu). Part 1 (P0 and P1) is
[#1359](https://github.com/Yusra-Khan532/Financial-Portfolio/pull/1359), part 2 (P2) is [#1361](https://github.com/Yusra-Khan532/Financial-Portfolio/pull/1361).
Presentation only: no figure, wording meaning or business rule changed.

## The task, word for word (P3 and the closing lines)

> P3 (Low)
> MF-03 sidebar "Help" clipped; MF-05/MF-32 truncated placeholders; MF-07 uneven 3+2 stat grid; MF-09 native ORDER BY select + duplicate chips; MF-11 empty table group-header band; MF-12 dangling "PPFAS ·"; MF-14 Columns menu needs Reset/Done; MF-18 hero button styles/naming inconsistent; MF-19 chart tooltip covers end label, no period selector; MF-20 stats strip label misalignment; MF-22 <summary> toggles missing chevron; MF-25 screener stat cards gap/duplicate icon; MF-27 duplicate search/filter controls; MF-29 two table-scroll patterns; MF-30 fund name centred vs meta left; MF-31 "Sort :" typo + 3 different sort controls; MF-36 "cr" vs "Cr", "n/a" vs "—".
>
> Standardise: one DataTable, one Popover, one Dropdown/Sort, one secondary link-button, shared formatINR() and empty token "—", shared skeleton/error/retry states.
>
> After fixing: retest every item at 1920, 1440, 1366, 1024, 768, 390, 360px widths (not covered by the original audit), and report back per MF-ID with fixed / not-fixed / needs-discussion.

## Points

| MF-ID | Point | Result | Evidence |
|---|---|---|---|
| MF-03 | Side menu "Help" clipped | Fixed | `styles/nav43.css`: the rail holds 13 items but was sized for 12. New steps at window heights ≤959px (52px items, no gap) and ≤799px (44px items). At 1366 wide the menu's overflow is 0 at every height from 960 down to 740 (was 20px at 900 and 26px at 762). Below 740 it scrolls with its fade, as designed. |
| MF-05 | /funds search placeholder cut ("Search a scheme or fund ho") | Fixed | `mf/Controls.tsx`: "Scheme or fund house" (the hidden label still says "Search schemes by name or fund house"). Its text is 172px in a 228px box at 1920/1440/1366 with filters open, 780px at 1024, 636px at 768. |
| MF-32 | /funds/screener filter search placeholder cut | Fixed | `mf/screen/Panel.tsx`: "Find a filter, e.g. ELSS". Its text is 165px in a 246px box (desktop), 654 (768), 304 (390), 274 (360). |
| MF-32 | Three scrollbars at once | Fixed | `styles/mfaudit624c.css`: the panel stays sticky and no taller than the window (as before); its own scrollbar is now thin, invisible until the pointer or focus is in the panel, with a stable gutter so nothing shifts. Measured `scrollbar-color` transparent at rest, the border colour on hover. On a phone the panel does not scroll by itself (unchanged). |
| MF-07 | Uneven 3 + 2 stat grid | Fixed | `styles/mfaudit624c.css`: in a 520–719px panel the five cells sit on three equal columns (was a six-column grid with the second row's two cells wider). At 768 all five cells are 229px (were 229/229/229/344/344). Wider: five across (169/168/166px). Phones: the count across the top, then two by two (unchanged). |
| MF-09 | Native "order by" select and duplicate chips | Fixed | `mf/Summary.tsx`: the native select and the 3 quick chips are replaced by the shared Sort button and menu (`SortMenu`, the screeners' control): "Sort: Largest fund size ▾", 7 orders. This drops task #341's quick buttons, as this audit asks. The page-size picker is the only native select left on /funds. |
| MF-11 | Empty band over the table's group heading | Fixed | `mf/FundTable.tsx`: the header is two rows when a group exists: Scheme and every column outside the group span both rows; "Returns" heads its own 1 year / 3 yrs / 5 yrs. No empty band. Scheme stays pinned; the table opens at scrollLeft 0 at all 7 widths; the "Returns" label stays visible while the columns scroll. |
| MF-12 | Dangling "PPFAS ·" | Fixed | `mf/Bits.tsx` `MetaLine`: each piece (fund house, plan, option, category) is its own no-wrap item and the stylesheet draws the dot before each, hidden at the start of a line. No line starts or ends with a dot on /funds or /funds/screener at any width. |
| MF-14 | Columns menu: Reset / Done | Fixed | `mf/Controls.tsx` `ColumnPicker`: a header "Choose columns" with "Reset to default" (off while the default set is shown), and a footer "Done" that closes the menu and puts focus back on the Columns button. Esc still closes it. |
| MF-14 | Default OS scrollbar, very tall | Fixed | The list scrolls between the fixed header and footer with a thin scrollbar; the menu is at most 560px (was the whole list with descriptions). |
| MF-14 | Descriptions into an (i) | Fixed | Each column is one line with an (i) button (`aria-expanded`, "What Fund house shows"); pressing it shows the description under the row. |
| MF-18 | Hero button styles | Fixed, with one exception | `styles/page-header.css`: "Learn more" is now the same button as the quick links beside it (12px corners, the card fill, full-strength text, 36px). Measured on /funds at all 7 widths: every button has 12px corners and one height (36px on desktop, 44px from 860px down, the site's tap height; "Learn more" was 38px, then 40px on a phone). The exception: on /funds the first two buttons ("Mutual fund industry trends", "Import my mutual funds") keep their gold tint, which task #345 asked for. Needs discussion: say if they should lose it. |
| MF-18 | Naming | Fixed | `lib/pageHeader.ts`: "/funds/screener" is "Mutual fund screener" everywhere (the header button said "MF screener"), and "/funds/insights" is "Mutual fund industry trends" everywhere (the button said "Mutual fund trends"). "Mutual Fund Score screener" keeps its capitals: "Mutual Fund Score" is the product's name. |
| MF-19 | Tip covers the end label | Fixed | `mf/report/charts.tsx`: past 70% of the width the tip sits to the left of the point, and the end value is hidden while a tip shows. At every width the tip stays inside the chart (e.g. 1440: tip right 1314, chart right 1355). |
| MF-19 | No period selector | Fixed | `mf/report/FundReport.tsx`: 1Y, 3Y, 5Y and All chips on the header chart (only the ranges on file; All is the default and keeps today's look). A shorter range is scaled to its own low and high; the caption reads e.g. "NAV over 1 year +2.37% in total". |
| MF-19 | (found while testing) A tap shows no tip on a phone | Fixed | The tip cleared as the finger lifted (a touch's pointerleave). It now stays until you tap elsewhere; checked at 390 and 360. |
| MF-19 | No y-axis / gridlines | Not changed | The audit's fix list for MF-19 does not include them, and the header chart's clean look is task #546's design. Section 03's chart (same data, with ranges) has the axis and gridlines. |
| MF-20 | Stats strip labels not on one baseline | Fixed | "Expense a year" → "Expense ratio" (one line); every cell starts at the top with a one-line label. Measured: all six labels and values on the same line at every width (e.g. 1440: labels at 524, values at 540; Risk-o-meter was 4px lower). |
| MF-22 | Fold-outs missing a chevron | Fixed | `styles/mfaudit624c.css`: "See the figures" and "How an alert is decided" show a chevron that turns when open, underline on hover, and a focus ring. |
| MF-25 | Stat cards leave ~200px empty | Fixed | `styles/fgx.css`: the cards fill their row whatever their number (gap at the right 0 at every width). On a phone an odd last card takes the whole row. |
| MF-25 | Duplicate icon | Fixed | "Scores worked out" has the calendar icon ("Mutual funds found" keeps the layers icon). |
| MF-25 | Unexplained chevron | Fixed | The "Active filters" card's chevron reads "Show filters" / "Hide filters". |
| MF-27 | Two search boxes | Fixed | `pages/FundScoreScreener.tsx`: the side panel's "Search fund" box is gone; the toolbar's search is the one search. |
| MF-27 | Two Plan / Category controls | Already in place | The toolbar's Category and Plan buttons already open those groups of the side panel (`showPanel`); they are not separate filters. No change. |
| MF-29 | Two table-scroll patterns | Already one pattern | All three tables (/funds, /funds/screener, /fund-score-screener) use the same shared scroller (`components/HScroll.tsx`: pinned first column, edge fade, ◀ ▶ and the First column / Last column slider when the table is wider than its space). The audit saw a native scrollbar on /funds because the table fitted at its width there, so no slider was needed. Checked at 1440, 1024 and 390. |
| MF-30 | Fund name centred, meta left | Fixed | `styles/mfaudit624c.css`: the name is left-aligned; the name's lines and the meta line start at the same x at every width (e.g. 1440: 594 and 594). |
| MF-31 | "Sort :" typo | Fixed | `components/screener/PageParts.tsx`: "Sort" and its colon are one piece, so the button reads "Sort: Fund size, largest first". |
| MF-31 | 3 different sort controls | Fixed | One Sort button and menu (`SortMenu`) on /funds, /funds/screener and /fund-score-screener (the score screener's native select is gone). |
| MF-36 | "cr" vs "Cr" | Fixed | `sippulse/engine.js`: every rupee amount reads "₹… Cr" / "₹… lakh Cr" (47 on the page at 1440, no "cr" left). Folio counts read "… Cr" too. |
| MF-36 | "n/a" vs "—" | Fixed | SIP Pulse's missing-figure mark is "—"; its note reads "A dash (—) means no fund in the group has that figure yet". No "n/a" left on the page. |
| Standardise | One DataTable | Already in place | See MF-29: one scroller component; the three tables' cells stay page-specific. |
| Standardise | One Popover | Not done | The score badge's tip and the other tips still use their own code. Moving every tip to one Popover touches tips across the whole site, outside this section. Needs discussion. |
| Standardise | One Dropdown / Sort | Done | See MF-09 and MF-31. |
| Standardise | One secondary link-button | Done | See MF-18 (the gold tint on /funds' first two buttons is the one exception, for discussion). |
| Standardise | Shared formatINR() and empty token "—" | Partly | SIP Pulse now uses the site's "Cr" and "—" (MF-36). A single formatINR() helper shared by all pages was not written: the pages already format with `toLocaleString("en-IN")`, and merging their helpers would touch number formats outside this section. |
| Standardise | Shared skeleton / error / retry states | Not changed | No P3 item named one. Part 2 added SIP Pulse's loader (MF-35); the list, screeners and fund page already use the shared skeleton and error card. |

## Retest at the seven widths

Local build (`vite preview`), a mocked Gold member, light theme; 1440 and 390 also in dark. "ok" means the measured check above held.

| Item | 1920 | 1440 | 1366 | 1024 | 768 | 390 | 360 |
|---|---|---|---|---|---|---|---|
| MF-03 menu overflow (at 900px tall) | 0 | 0 | 0 | 0 | no rail | no rail | no rail |
| MF-05 placeholder fits | ok | ok | ok | ok | ok | behind Filters | behind Filters |
| MF-07 overview cells | 5 × 169 | 5 × 169 | 5 × 168 | 5 × 166 | 3 + 2, all 229 | 1 + 2 + 2 | 1 + 2 + 2 |
| MF-09 / MF-31 Sort button | ok | ok | ok | ok | ok | ok | ok |
| MF-11 two header rows, opens at left 0 | ok | ok | ok | ok | ok | ok | ok |
| MF-12 no dangling dot | ok | ok | ok | ok | ok | ok | ok |
| MF-14 Reset / (i) / Done / focus | ok | ok | ok | ok | ok | ok | ok |
| MF-18 one button style | ok | ok | ok | ok | ok | ok | ok |
| MF-19 tip inside, end label hidden, chips | ok | ok | ok | ok | ok | ok (tap) | ok (tap) |
| MF-20 one baseline | ok | ok | ok | ok (2 rows of 3) | ok (2 rows of 3) | ok (3 rows of 2) | ok (3 rows of 2) |
| MF-22 chevron, hover, turns | ok | ok | ok | ok | ok | ok | ok |
| MF-25 cards fill the row | ok | ok | ok | ok | ok | ok | ok |
| MF-27 one search | ok | ok | ok | ok | ok | ok | ok |
| MF-30 name and meta aligned | ok | ok | ok | ok | ok | ok | ok |
| MF-32 placeholder fits, quiet scrollbar | ok | ok | ok | ok | ok (no inner scroll) | ok (no inner scroll) | ok (no inner scroll) |
| MF-36 "Cr" and "—" only | ok | ok | ok | ok | ok | ok | ok |
| Page wider than the window | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Needs discussion

- MF-18: the gold tint on /funds' "Mutual fund industry trends" and "Import my mutual funds" buttons (task #345). Kept.
- One shared Popover for every tip, and one formatINR() for every page: both reach beyond the Mutual funds section.
- MF-09: the shared Sort menu replaces task #341's three quick-order chips, as this audit asks.
