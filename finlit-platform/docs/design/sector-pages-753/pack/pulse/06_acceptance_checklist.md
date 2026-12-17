# 06 · Acceptance checklist: the live page must look the same as the preview

"Done" means the live page and `reference/preview/index.html` look the same, section by section, at every width below, in light and dark. Only the data date may differ: numbers and names can change, but sizes, spacing, wording, order and behaviour may not.

## A. Same-to-same check (do this first, for both pages)
1. Open the preview and the live page side by side in Chrome at the same window width.
2. Go through every section, every tab and every switch in both, in this order: Sectors · Simple → Sectors · Full table → Industries · Simple → Industries · Full table.
3. Compare with `screenshots/`. Every screenshot has the same state on the live page.
4. Run `reference/tests/compare_live.py` (setup in `reference/tests/README.md`). It measures font sizes, weights, line heights, paddings, radii, colours and sizes of the key parts on both and writes `compare_out/report.md` plus side-by-side screenshots of every section.
   - [ ] report.md shows **0 differences** at 1440, 1280, 1024 and 390 px, light and dark (sizes within 2 px and widths within 6 px count as equal).
   - [ ] Every side-by-side screenshot matches by eye (layout, line breaks, alignment, colours, icons).
5. Run `reference/tests/sweep.py` and `reference/tests/layout.py` against the live build (change the URL at the top). Both must report no new items beyond the known ones in `reference/tests/README.md`.

## B. Widths and themes
Check at **1440, 1366, 1280, 1024, 768 and 390 px**, **light and dark**.
- [ ] No sideways scroll on the page itself at any width.
- [ ] At 1440 px nothing inside a card scrolls sideways, except Full table → All columns (with the hint).
- [ ] At 641–1000 px, wide tables scroll sideways inside their card with "Scroll sideways for more columns →" and a right-edge fade; nothing overlaps.
- [ ] At 390 px tables are cards with labels; Results are cards; maps are readable; view tabs fit.
- [ ] Every colour from tokens; dark pills, cells, chart fills and rings as in `desktop_dark` / `phone_dark`.
- [ ] All text passes WCAG AA in both themes. Nothing under 10.5 px.

## C. Line breaks (the faults found in review)
- [ ] No label is split from its control: Sub-industry, Sector, Size, Both pages, Read together, Show, Count by.
- [ ] No (i) sits alone on a line; no orphan item alone on the last line of a key, chip row or button row at 1280 px and wider.
- [ ] Pills never wrap at 1346 px and wider. Page header meta on one line from 1280 px.
- [ ] Squares key and the Rotation market key as specified (one line; 2 + 2).
- [ ] No text is cut off: company names (Your stocks), the last date header, Find placeholder, map labels and axis labels.

## D. Alignment and spacing
- [ ] Numbers, pills and rings centred in their columns; rings line up row to row; bars line up row to row; the current-week square lines up row to row.
- [ ] Section bar sticks directly under the site header (no gap); the floating table header lines up with the columns to the pixel and syncs with sideways scroll.
- [ ] Matrix: axis on top; even cell heights in rows with names; names clear of the count.
- [ ] Empty groups are one slim line, never an empty box. No "+1 more".

## E. Behaviour
- [ ] Every button, chip, tab, switch, sort, expander, "Show all", drawer, popover, modal and menu works (run `reference/tests/crawl.py` and `sweep.py deep`).
- [ ] Sorting: ⇅ on every sortable header; each sort changes the order; sorting the State column groups by state.
- [ ] "3 things to know" opens on hover (desktop) / tap (phone), one per opened row.
- [ ] The URL holds page, show, view, section and tab; reload and a shared link restore the view. "Copy a link to this view" copies it.
- [ ] Esc and an outside click close drawers, the guide, alerts, the ⋯ menu and popovers. Focus ring visible; icon-only buttons have names.
- [ ] Rotation: "See them →" in Next week opens section 4 with "May change next week" on.

## F. Data and wording
- [ ] Every text word for word as `02_info_texts_and_labels.md` (headings, subtitles, (i), column names, chips, keys, notes, guide).
- [ ] Data fixes D-01 … D-16 done (05); one box rule everywhere (04 §3): the box label, weeks in box, last week's box, "changed this week" and Box history agree for every sector.
- [ ] One count everywhere: 1,208 counted, 19 with a reading + 3 too small = 22; ranks 1–19; "111 of your 114 shares".
- [ ] True minus; Indian grouping; "a sector / an industry"; list commas and semicolons as 04 §9; company names, not tickers (tickers only in the Sub-industries tab's Best / Weakest, with the name on hover).

## G. Preview only (do not build)
- The 15 Dec 2026 snapshot numbers, sample portfolio and watchlist.
- Toasts that say an action "would" happen (open the real page or company report instead).
- The page behind the preview: site header, side rail, ticker tape and footer are copies of the live site for context only.
