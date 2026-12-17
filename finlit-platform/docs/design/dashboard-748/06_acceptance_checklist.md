# 06 · Acceptance checklist (team checks before verifying)

Check at **1440, 1024 and 390 px**, in **light and dark**, in **Detailed and Compact**. Compare each section with `screenshots/` and the running preview `reference/preview/index.html`.

## Layout and look
- [ ] Section order, numbers and titles exactly as 01 §2 (11 sections; no Watchlist or Your funds sections).
- [ ] Top box is two rows (≈117 px desktop); controls one group, all 34 px tall.
- [ ] Section bar is its own card; edge fades + arrows when it overflows; "All sections" opens the sections panel.
- [ ] Nothing runs outside its box at any width (no sideways scroll on phone except the intended swipe rows: tabs, section bar, brief tiles, chart toolbar, heatmap scope).
- [ ] Paired boxes end on the same line (Market chart / index column, Sectors left / right, FII-DII / Global, the three columns in Week ahead and News).
- [ ] Fonts, sizes, radii, paddings as 03; all colours from tokens (no raw hex in components).

## Lists stay short (core rule)
- [ ] Alerts 5 rows (phone 4), industries 4 (phone 3), week/news columns 3, holdings tables 6, Your sectors 6 (phone 5), dividends Coming up 3, heatmap List 12.
- [ ] Every "See all", "Recently passed", "sectors in between" and "Show the six readings" opens the side panel; the page height does not change.
- [ ] Panels with more than 8 items have a search box and grouped rows.
- [ ] With 30 results, 46 market results, 12 IPOs, 40 filings and 18 record dates, the desktop page grows by no more than about 5 %.

## Your money
- [ ] Summary bar: Value, Today (with up/down counts), 1 year (with Nifty), Holdings (held ETFs only).
- [ ] Portfolio picker + Hide amounts sit right above the table; picking a portfolio updates summary, table and movers; Hide amounts stays correct across tabs.
- [ ] All table has no score/trend columns; rows open their tab.
- [ ] Equity: search filters as you type (focus stays in the box), score / trend / sector / up-down filters combine, counter and Clear work, headers sort.
- [ ] Mutual funds: weekly checks strip + aligned table. Watchlist tab complete.
- [ ] "What your stocks say" = two chips; popovers open on hover (desktop) / tap (phone) and close on outside tap.

## Charts and pickers
- [ ] Market chart: Nifty 50 / Sensex, D / W, Candles / Bars / Line, 1M–5Y; Sensex 3Y/5Y disabled with tip; OHLC readout follows the mouse/finger; 50/200-day lines on daily only; price tag at the right axis.
- [ ] Breadth scope has all 114 choices (07) and the sentence and counts change with it.
- [ ] Heatmap scope has all 115 choices, 4 sorts, Grid/List; held stocks ringed; colours match the 9 steps in both themes.

## Text and data
- [ ] Every i text, popover and FAQ answer word-for-word as 02.
- [ ] No BSE codes as names; true minus; Indian grouping; "—" for missing; every non-live figure shows its date.
- [ ] Data fixes D-01…D-12 done or their fallback notes shown.

## Access and behaviour
- [ ] All text passes WCAG AA in both themes (run `reference/tests/contrast.py` against the build).
- [ ] Text links ≥ 28 px tall, buttons ≥ 36 px, FAQ rows ≥ 44 px; focus ring visible; icon-only buttons have names.
- [ ] Theme switch remembered and applied before first paint (no flash); density, layout, folds, alert order remembered.
- [ ] Scrolling never jumps or sticks (no backward jumps; scroll handler < 16 ms).
- [ ] Every clickable element does something (run `reference/tests/crawl.py`).
