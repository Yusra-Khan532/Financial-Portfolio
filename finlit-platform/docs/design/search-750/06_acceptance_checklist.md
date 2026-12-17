# 06 · Acceptance checklist

Compare side by side with `reference/preview/index.html` (same width and theme). Tick each line on desktop (1440 × 900 and 1366 × 768), the live box size, and phone (390 × 844), in light and dark.

## Panel
- [ ] Opens from the header bar, the phone icon, Ctrl/⌘ K and "/"; focus in the box; Esc clears then closes; focus returns to the trigger
- [ ] Panel opaque in light and dark; nothing of the page shows through; on phone the site header / bottom bar / floating button are hidden
- [ ] Box up to 1240 × 780; on 820 px tall screens it uses the compact top (search 44 px, tabs 38 px)
- [ ] Footer: key hints · status · "Information only, not advice."

## Search
- [ ] "hdfc" → HDFC Bank first · "sbi" / "nse" / "lic" → the right company · "m&m" → Mahindra & Mahindra · "544937" → National Stock Exchange of India
- [ ] "gold etf" → Gold ETFs first + intent line · "flexi cap fund" / "sip" → funds first
- [ ] "nifty 50" → Nifty 50 index + its ETFs · "bank" → Browse Banks chip and largest banks first
- [ ] "relaince" → No results + "Did you mean Reliance Industries"
- [ ] Matched text highlighted; tab counts correct; "See all N →" opens the tab

## Table rows
- [ ] Header row with (i) tips; header stays visible while scrolling
- [ ] Company row: name + "industry · TICKER" (BSE-only: "BSE"), price over change centred, Prism Fundamental ring + word, short- and long-term trend rings with signed score inside + icon + word under; divider between fundamental and technical columns
- [ ] Trend ring arc clockwise for up, anticlockwise for down; colours green / gold / red; deeper fill for Strong
- [ ] Narrower panel: two trend rings in one column labelled Short / Long; nothing cut; names visible
- [ ] Star appears on hover / selection, toggles without opening the row, message shown, stays gold when starred
- [ ] Funds: one row per scheme, "(regular also)"; ETFs never in the Mutual funds tab
- [ ] Every row shows its name at every width (phone included)

## Empty state
- [ ] Recent searches + Try on one line (scrolls sideways when needed)
- [ ] Recently viewed: up to 10 cards; > 4 → half card at the edge, ‹ › buttons enable/disable correctly, fades on the side with more; arrow keys scroll the strip; Clear works
- [ ] Holdings moving most + large companies moving most + jump to a page

## Preview card
- [ ] Stock card: name, price + time, 1-year chart + returns, 52-week bar, PRISM FUNDAMENTAL card with parts, TECHNICAL TREND with alignment pill and both trends with periods (5–20 sessions, 6–18 months), key numbers, strengths / watch-outs, three buttons
- [ ] Fits without scrolling at 1366 × 768 and 1024 × 768; nothing pokes outside any card (alignment pill wraps to its own line if needed)
- [ ] Fund, ETF, index, news, page / guide cards as in 01 §7, each with its related list; no big empty areas
- [ ] Phone: details sheet with the same content and buttons

## Filters and sorts
- [ ] Filters only on their own tab; active filters gold; Clear resets
- [ ] Trend alignment filter lists the 9 labels; results match the bands (±20)
- [ ] Sorts Size / Fundamental / Today / A–Z; "Show 40 more" and load near the bottom

## Wording and data
- [ ] All texts as in 02 (tips, headings, trend words, alignment labels); true minus; Indian grouping
- [ ] One price per row, same in the card; trend words = API words
- [ ] Clean sector list; no raw sentiment numbers; no "would open" toasts (real navigation)

## Quality
- [ ] All text passes WCAG AA in light and dark (run `reference/tests/qa.py` idea on the live page)
- [ ] Every control responds; no console errors
- [ ] Only the selected / hovered row loads `/api/stocks/<SYM>`
