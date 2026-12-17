# 05 · Problems found and the data fixes needed

## A. Problems found → the fix in this pack

From the live page scan (15 Dec) and the review rounds on the preview (persona walk-throughs, senior UI/UX review, click-every-control and contrast checks). Make sure none of them reaches live.

| # | Problem | Fix (see 01) |
|---|---------------|--------------|
| U-01 | AI summary box at the top adds length and repeats other sections | Removed |
| U-02 | Your money has no portfolio choice | "All portfolios ▾" picker next to the tabs, directly above the table; summary, table and movers follow it |
| U-03 | Watchlist box too big and overlapping; separate section | Watchlist is a tab in Your money with search, compact table, 6 rows + See all |
| U-04 | Alerts are large text-heavy tiles; 30 results would mean 30 boxes | Summary bar + ranked list (5 rows) + See all panel with search and grouping |
| U-05 | Market breadth and heatmap do not offer every index, sector and industry | 114 breadth choices, 115 heatmap choices (07) |
| U-06 | Market brief is thin | Timeline, lead sentence, "What it means for you" panel (dragging / lifting / watch / today), 4 tiles |
| U-07 | Page gets stuck while scrolling | Scroll-spy must only scroll the section bar, never call `scrollIntoView` on the page during scroll; no `backdrop-filter` on large sticky areas in light mode; one rAF-throttled scroll handler |
| U-08 | BSE codes shown as company names (526443 etc.) | Always the short company name |
| U-09 | Big empty spaces next to short boxes | Equal-height columns, lists that fill spare height, Dividends full width, controls moved into headers |
| U-10 | Lists grow the page when opened ("show all" in place) | Every "See all" opens the side panel; page height never changes (checked: opening every control left the page at the same height) |
| U-11 | "Your funds this week" repeats the Mutual funds table | Section removed; its weekly checks are the top strip of the Mutual funds tab |
| U-12 | Market chart modes must not be lost in the rework | Keep live's Nifty 50 / Sensex, D / W, Candles / Bars / Line, 1M–5Y and OHLC on hover; add 50/200-day averages, previous-close line, returns row and the stats row |
| U-13 | Explanations written as paragraphs inside cards | (i) dots with popovers, same component as the portfolio pages |
| U-14 | Hard-coded colours break dark mode | Every colour is a token; light and dark values in 03; all text passes WCAG AA |
| U-15 | Small tap targets (20 px text links), no focus ring | 28 px links, 36 px buttons, 44 px FAQ rows, visible focus ring |
| U-16 | "All sections" did nothing when already at the top | Opens the sections panel (jump list with live summaries, Fold all / Open all) |
| U-17 | Holdings count includes a followed ETF (126 instead of 125) | Held ETFs only |
| U-18 | Alerts KPI "7 automatic" while the section shows 5 | Both count alert groups ("5 this month") |
| U-19 | Heatmap List view adds ~1,870 px of rows | 12 rows + See all |
| U-20 | Ticker text slides under the "LIVE" label ("ISTNifty 50") | Label sits above the moving track |

## B. Data fixes for the back end

| # | Problem (seen 15 Dec 2026) | What is needed |
|---|----------------------------|----------------|
| D-01 | `/api/indices` has BSE SENSEX twice | One row per index; the preview hides the duplicate |
| D-02 | Sensex history `/api/indices/SNSXSENSEX/history` starts 26 Dec 2024, has no rows for 8–14 Dec and the last rows are weekly | Daily OHLC back to at least Dec 2021 like Nifty 50 (1,232 rows); until then 3Y/5Y stay disabled for Sensex and the chart shows "History to 7 Dec" |
| D-03 | Brent and WTI last updated 8 Dec | Fix the feed; keep greying any figure older than its normal update time |
| D-04 | US indices show the 14 Dec close at 10:25 IST | Correct, but every row must carry its close date (done in the design) |
| D-05 | Some holdings have only a BSE code (526443, 505890, 544937) | Map to the company master's short name everywhere (tables, movers, alerts, heatmap) |
| D-06 | Followed ETFs come back inside holdings | Flag held vs followed in `/api/me/*` |
| D-07 | Only 33 of 279 indices have member lists in `/api/markets/members` | Member lists for the remaining 246 so they can be offered in breadth and heatmap |
| D-08 | Mutual funds sit in separate fund books, so picking one equity portfolio shows no funds | Link fund books to portfolios, or keep the note "Mutual funds are kept in separate fund books…" |
| D-09 | Sector Pulse is weekly (11 Dec) | Daily update (the header chip shows the date either way) |
| D-10 | Holdings have no buy dates | Buy dates on the Equity portfolio for exact dividends and SIP detection; until then show the notes in the design |
| D-11 | Results / filings / corporate-actions feeds | Need: results board-meeting dates for the coming week, meet schedules, record dates with amount per share, and "Recently passed" (30 days) per company |
| D-12 | Alerts | Need per alert: stock, type, date, figures (profit %, revenue %), note, and a "seen" flag for "n new since your last visit" |
