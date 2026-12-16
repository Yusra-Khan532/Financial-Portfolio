# Task #748 checklist (Step 0, word for word)

Status key: [ ] open, [x] done and proven (evidence and PR named on the line). Phases ship as separate pull requests; this file is updated in each.

`[x]` done and proven; `[~]` partly done (the note says which part and which phase does the rest); `[ ]` not yet.

## A. The task checklist on the workspace (Pranjal Jain, 16 Dec 2026)

A1. [x] Tokens + dark/light switch: every colour on tokens, html[data-theme], sun/moon button, no flash (03)  _(P1)_
A2. [x] Data/API fixes D-01 to D-12: Sensex history, duplicate Sensex, member lists, BSE-code names, held vs followed ETFs, feeds (05-B)  _(P6: each D item below fixed, or covered by its fallback, with the evidence)_
A3. [x] Page frame: two-row top box, five figures, section bar card + All sections panel (01 §1)  _(P1)_
A4. [x] Side panel with search + groups, (i) popover, See-all button components (01 §0)  _(P1)_
A5. [x] 01 Your money: summary bar, portfolio picker above table, All table (no score/trend columns) (01 §2)  _(P2: SumBar, PfPicker in the tab row, AllTab (money748 'section rendering'))_
A6. [x] 01 Your money tabs: Equity search + filters, Mutual funds weekly checks, ETFs, Watchlist, signal chips, movers  _(P2: EqTab, MfTab + FundsWeekStrip, EtfTab, WatchTab, SigChip, Movers (money748))_
A7. [x] 02 Alerts: summary bar, ranked list 5 rows + panel, order Biggest holding / Newest, industries table  _(P3: the summary bar, the ranked list of 5 rows (4 on phone), the panel, the order setting and the industries table; alerts616 '02 Alerts' tests plus a drive in 4 views)_
A8. [x] 03 Week ahead + 04 News: equal-height columns, 3 rows each + See all, phone tabs  _(P3: Week columns are the same height (352 px at 1440 wide) and News columns too (408 px); 3 rows each plus See all; on phone the tabs show one column at a time; week616 and news616 tests plus contrast660j #748)_
A9. [x] 05 Market brief: timeline, What it means for you panel, tiles  _(P4: timeline, What it means for you, tiles and the full brief in the side panel; brief748 tests (10) plus a drive in 4 views)_
A10. [x] 06 The market: chart modes (Nifty/Sensex, D/W, Candles/Bars/Line, 1M–5Y, OHLC hover), breadth with all 114 scopes, readings panel, verdict bar (07)  _(P4: Nifty / Sensex, D / W, Candles / Bars / Line, 1M 3M 6M 1Y 3Y 5Y, the readout on hover, breadth with all 114 groups, the readings panel and the verdict bar; market616 P4 tests (7) plus a drive in 4 views)_
A11. [x] 07 Sectors (fill-height list, Your sectors table) + 08 Dividends full width  _(P5: 07 top 6 / bottom 6 with the gap row, adding rows until both cards end on one line (523 / 523 px at 1440), the Your sectors table; 08 full width 38 / 62; sectors616 and income616 tests plus a drive in 4 views)_
A12. [x] 09 FII/DII + 10 Global (equal height, stale feeds greyed)  _(P5: 09 and 10 end on one line (both bottoms at the same y at 1440, light and dark); 10 greys a feed more than 4 days old with a dash for its day move; global616 tests)_
A13. [x] 11 Heatmap: all 115 scopes, 4 sorts, Grid/List (12 rows + See all), held ring, 9 colour steps (07)  _(P5: 115 scopes (2 Yours + 113 groups), 4 sorts, Grid / List (12 + See all), the held ring and dot, steps 1–9 all seen live (Nifty 50, 16 Dec); heat616 tests (15) plus a drive in 4 views)_
A14. [ ] All i texts and FAQ word for word (02)
A15. [ ] Phone rules, Compact density, dark-mode pass, FAQ + footer
A16. [ ] Acceptance checklist passed at 1440 / 1024 / 390, light + dark, Detailed + Compact (06)

## B. Task description key points

B1. [ ] Lists never make the page longer: top few + 'See all N →' in the side panel (limits in 01 §0); nothing expands in place.
B2. [x] Watchlist and 'Your funds this week' are no longer sections (now tabs in Your money).  _(P2: Watchlist is the 5th tab; fund checks are the Mutual funds strip (funds616, money748))_
B3. [ ] Company names, never BSE codes; true minus; Indian grouping; a date on every non-live figure.
B4. [ ] Every colour from tokens; all text passes WCAG AA in light and dark.
B5. [ ] Plain words, no buy/sell wording.
B6. [ ] Preview only (do not build): 'Preview a busy results week' switch and striped bar, 'would open…' toasts, sample portfolio names and the 15 Dec snapshot numbers.

## C. Spec 01, every numbered rule and section (copied)


**01 · Dashboard page spec (desktop + phone)**

**0. Page rules that apply everywhere**
C1. [ ] 1. **One rule for every list: summary → top few ranked → "See all N →" in the side panel.** The page never gets longer when data grows. Limits: alerts 5 (phone 4), industry changes 4 (phone 3), each column list in Week ahead / News 3, holdings tables 6, Your sectors 6 (phone 5), dividends Coming up 3, heatmap List view 12. The side panel has a search box when it holds more than 8 items and groups rows (by day, by holding size, Rising/Falling…).
C2. [ ] 2. **No section expands in place.** Every "See all", "Show the six readings", "Recently passed", "sectors in between" opens the side panel (`#drawer`, right side, 430 px desktop / full width phone). Tabs and filters may change a section's height; nothing else may.
C3. [ ] 3. **Company names, never BSE codes.** When a holding only has a BSE code (e.g. 526443, 505890, 544937), show the short company name (see `reference/source/app1.js → CODE_NAMES` for the map used in the preview; the live site must use the company master).
C4. [ ] 4. **Numbers:** Indian grouping (₹2,03,16,326), true minus sign "−" (U+2212), "+" on gains, % to 2 dp in tables (1 dp for 1-year returns), "—" for missing. Positive = green token, negative = red token, |x| < 0.005 = neutral.
C5. [ ] 5. **Every figure carries its time** where it is not live: "NAV 14 Dec", "Close of 14 Dec", "NSE provisional · 14 Dec", "Sector Pulse · 11 Dec".
C6. [x] 6. **Info dots (i):** 17 px circle, surface background, 1 px gold border, italic serif "i". Hover (desktop) or tap (phone) opens a light popover (title in small gold caps + text). Same component as the portfolio pages. All texts: `02_i_button_texts.md`.  _(P1)_
C7. [ ] 7. **No buy/sell wording anywhere.** Footer and FAQ say: information only, not investment advice; FinLit is not a SEBI-registered research analyst.
C8. [~] 8. **Tap targets** at least 28 px tall for text links, 36 px for buttons, 44 px for FAQ rows. Keyboard focus shows a 2 px gold ring (light) / purple (dark).  _(P1: 28 px links, 36 px buttons and See all, gold/purple focus ring; the 44 px FAQ rows come in P7)_
C9. [x] 9. **Sticky:** site header (58 px) and the section bar under it. Scroll-spy highlights the current section and scrolls only the bar, never the page.  _(P1)_

**1. Above the sections**

**1.1 Ticker (dark tape, 30 px)**
C10. [x] "● LIVE · 10:25 IST" label on the left sits above the moving track (the track must never show under the label). Items: index name, level, ▲/▼ and %. Colour of the tape stays dark in both themes.  _(P1)_

**1.2 Banner (dismissable)**
C11. [ ] Extension promo with "Add to Chrome" and ×. Dismiss is remembered.

**1.3 Top box (two rows, 117 px desktop, 107 px compact)**
C12. [x] - Row 1 left: **Good morning** (serif 30 px, semibold) + "● Market open" pill (green dot with soft pulse; no pulse when the user prefers reduced motion).  _(P1)_
C13. [x] - Row 1 right (one group, all 34 px tall): **Layout · My own layout ▾** (presets: My own layout, Long-term investor, Mutual fund investor, Active trader), **Compact | Detailed**, **Customise**.  _(P1)_
C14. [x] - Row 2 (fine divider above): `Tue, 15 Dec · Live 10:25 IST · 114 shares · 7 funds · 4 ETFs · 2 followed` (numbers bold, dot separators). Right side: "▶ 30-second tour" text button and the setup chip "Setup 2/5 ▬ Continue ×".  _(P1)_
C15. [x] - Phone: title + pill; then Layout picker (full width) + Customise icon; then Compact | Detailed full width; then the counts line (date dropped, "followed" dropped) with tour and setup side by side.  _(P1)_

**1.4 Today in five figures (KPI cards)**
C16. [x] Your money today (with i) · Nifty 50 live (sparkline) · Alerts ("0 new" / "5 this month · 0 set by you") · Results and IPOs · FII · DII (mini bars). Each card jumps to its section. Phone: first card full width, others 2 per row.  _(P1; written "Results and IPO": the site writes IPO, never IPOs, task #544)_

**1.5 Section bar (sticky, inside its own card)**
C17. [x] White card, 1 px border, 16 px radius, 5 px padding. First item **All sections** opens the panel listing every section with its current one-line summary, plus Fold all / Open all / Customise. Then numbered pills `1 Your money … 11 Heatmap`. When the bar overflows: edge fades + round ‹ › arrows (desktop only). Active pill: dark fill (light theme) / cream fill (dark theme).  _(P1)_

**2. Sections (order, number, title)**
C18. [x] | 01 | money | Your money | expand (desktop) |  _(P1: order, number and title; P2: the expand button on desktop opens the full Equity table, hidden on phone)_
C19. [x] | 02 | alerts | Alerts | Create an alert · All alerts → |  _(P3: Create an alert · All alerts → · ⋯ (AlertsTools))_
C20. [x] | 03 | week | Your week ahead | date chip 15 to 21 Dec |  _(P3: the date chip '14 Dec to 20 Dec', from the week answer; its title reads 'Exchange filings read up to X')_
C21. [x] | 04 | news | News, results and IPOs | Your stocks / Whole market |  _(P1/P2: the Your stocks / Whole market toggle sits in the header; P3 lays out the columns)_
C22. [x] | 05 | brief | Market brief | Updated 10:25 IST · expand |  _(P4: 'Updated HH:MM IST' (the time of the latest index level), expand on desktop (opens the full brief) and ⋯ (Markets today; the India pre-open brief while the Global Desk is open))_
C23. [x] | 06 | market | The market | All 279 indices → · expand |  _(P4: 'All 279 indices →', the Close / Live chip, expand on desktop (opens What the market adds up to) and ⋯)_
C24. [x] | 07 | sectors | Sectors and industries | Sector Pulse · 11 Dec |  _(P5: chip 'Sector Pulse · <week date>' links to Sector Pulse; its hover says it is the weekly reading (D-09: daily is not live yet))_
C25. [x] | 08 | divs | Dividends | To 15 Dec |  _(P5: chip 'FY27 · to <day>'. Decision: the financial year stays in the chip so 'to 16 Dec' never reads as a single day)_
C26. [x] | 09 | flows | FII / DII flows | NSE provisional · 14 Dec |  _(P5: chip 'NSE provisional · <day>' (the source and day of the latest session))_
C27. [x] | 10 | global | Global markets | 10:25 IST |  _(P5: chip '<HH:MM> IST', the time the world figures were read; each row carries its own date)_
C28. [x] | 11 | heat | Heatmap | scope ▾ · sort ▾ · Grid/List · expand |  _(P5: scope ▾ (115) · sort ▾ (4) · Grid | List · expand (the side panel, 860 px, its own pickers, every member) · ⋯)_
C29. [x] Removed from the old page: AI summary, separate Watchlist section (now a tab in 01), separate "Your funds this week" section (now the top strip of the Mutual funds tab in 01).  _(P1 removed the AI summary and both sections; P2 removed the old 'What your stocks say' and 'Watchlist today' cards from 01 (FD_OWN))_
C30. [ ] Every section header: number in gold serif, title serif, one-line subtitle (hidden in Compact), fold chevron. Folding is remembered (key `collapsed2`). Phone hides the expand buttons.

**01 Your money**
C31. [x] 1. **Summary bar** (4 cells, bordered, first cell cream): VALUE ₹2,03,16,326 + portfolio name · TODAY −₹1,25,382 + "−0.61% · 49 up · 76 down" · 1 YEAR +18.3% + "Nifty 50 −0.7%" · HOLDINGS 125 + "114 shares · 7 funds · 4 ETFs". Followed (not held) ETFs are **not** counted as holdings. Phone: 2 × 2.  _(P2: 4 cells; 4 views, figures from the member's own data)_
C32. [x] 2. **Tab row:** tabs `All 125 | Equity 114 | Mutual funds 7 | ETFs 5 | Watchlist 4` on the left; **All portfolios ▾** and **Hide amounts** on the right, directly above the table (phone: picker full width above the tabs, Hide amounts becomes an eye icon). Tabs scroll sideways on phone; "Mutual funds" shortens to "Funds".  _(P2: TabRow, tabs disabled when empty, picker + Hide amounts on the right)_
C33. [x] 3. **All tab table:** Investments | Value | Today (₹ and %) | Up or down today (green/red split bar + "43 up · 71 down") | Biggest move today (name + ₹) | 1 year | Share of total (bar in the row colour) | ›. Rows Equity, Mutual funds, ETFs, Total. A row click opens that tab. No score or trend columns here.  _(P2: AllTab, no score or trend columns, rows open their tab)_
C34. [x] 4. **Equity tab:** toolbar = search (name, symbol or industry, live filter) · All scores ▾ · Any trend ▾ (short-term rising / sideways / falling) · All sectors ▾ (sectors present in holdings) · All / Up today / Down today · counter "7 of 114 · Clear" when any filter is on. Table: Stock (name + company · industry) | Qty | Value | Today (% and ₹) | Fundamental score pill | Short-term | Long-term; sortable headers. 6 rows, then "See all 114 shares →" (opens the expanded table) and "Open Equity portfolio →".  _(P2: EqTab; search keeps focus, '7 of 114 · Clear', Down today 80 of 114, Today sort)_
C35. [x] 5. **Mutual funds tab:** strip "THIS WEEK · 15 TO 21 DEC" with SIP debits / Manager changes / Slipped in category (icons, i on two). Table: Fund (category under; "2nd folio" in the category line) | Value | Today | 1 year | Share | Mutual Fund Score. Note: NAVs of 14 Dec. Phone: score pill under the name.  _(P2: FundsWeekStrip + aligned fund table, 2nd folio tag)_
C36. [x] 6. **ETFs tab:** ETF | Tracks | Value (or "Followed") | Today | 1 year | Share.  _(P2: EtfTab, 'Followed' for not-held)_
C37. [x] 7. **Watchlist tab:** search · My watchlist 4 / With holdings 116 · + Add a stock; score distribution bar; table (Stock, Held tag, Price, Today, Fundamental score, Short-term, Long-term, Peer label with i), 6 rows + See all; strip "Strong on fundamentals and value" + Open in screener.  _(P2: WatchTab; spread bar, Held tag, 6 rows + See all, strip + Open in screener)_
C38. [x] 8. **What your stocks say** (All/Equity/MF/ETF tabs only): one line with two signal chips — "● Profit grew at 90 of 112 ⓘ" and "● 47 lead their peers, 19 lag ⓘ". Hover/tap opens the popover with tag, explanation, split bar, legend and the button (See the 22 that fell → / See the names →).  _(P2: two SigChips; popover inside the screen (phone 29–359 of 390), closes on outside tap / Escape)_
C39. [x] 9. **Moved most today:** 4 cards (2 biggest gains, 2 biggest falls): name, %, company · industry, S/L trend.  _(P2: Movers, 2 gains + 2 falls)_
C40. [x] 10. Links: All my investments · Equity portfolio · MF portfolio · ETF portfolio.  _(P2: four links)_

**02 Alerts**
C41. [x] 1. **Summary bar** (4 cells): RESULTS n + green/red bar "x profit up · y down" · INDUSTRY MOVES n · SET BY YOU n (or "Create one") · NEWEST date + "n today" / "nothing new since your last visit".  _(P3: Results n with a bar and 'x profit up · y down', Industry moves, Set by you (or 'Create one'), and Newest with 'n today' / 'n new since your last visit' / 'nothing new since your last visit'. Before loading, a cell shows − with Loading… or 'Could not be loaded', never 0. Set by you = the larger of alerts set and triggered. Profit and revenue are read from the alert text until D-12)_
C42. [x] 2. Filter `All · 5 | Results · 4 | Industry moves · 1 | Set by you · 0` and **Order: Biggest holding | Newest** (remembered).  _(P3: All · n | Results · n | Industry moves · n | Set by you · n (counts only once loaded); Order Biggest holding / Newest, kept in this browser (fd748-alert-order))_
C43. [x] 3. **Ranked list** (no tiles): Type tag | Stock (name + company) | What happened ("Profit +94% · revenue +35%" — profit coloured by sign — and the note "Sep quarter, year on year · 2 alerts") | What you hold (₹ + "you hold", or "Following") | Date | ›. Biggest holding order = held value desc, then newest. 5 rows (phone 4), then "See all N alerts →" + "n more · search and filter in the panel". Panel: search, groups "Holdings over ₹3 lakh / ₹1–3 lakh / under ₹1 lakh / Stocks you follow" (or by date when ordered by Newest). Clicking an alert opens its detail in the panel with "← All alerts".  _(P3: Type | Stock | What happened (profit coloured by sign · revenue; note 'Latest quarter, year on year · n alerts'. The quarter's name comes with D-12, because the alert text does not give it) | What you hold (₹ you hold / Following) | Date | ›. 5 rows (4 on phone, stacked), 'See all N alerts →' and 'n more · search and filter in the panel'. The panel searches, groups by holding size (or by day when ordered by Newest), and opens the detail with '← All alerts' and 'Company report →')_
C44. [x] 4. **Your industries that changed state · week to 11 Dec:** table Industry | Your share | Last week tag → This week tag | Read (▲ Improved / ▼ Weakened / ● Mixed). Sorted by your share. 4 rows + See all. Phone: tags under the name.  _(P3: 'Your industries that changed state · week to X', 'n of your N · % = share of your shares'; Industry | Your share | last → this week tag | Read (▲ Improved when the state moves into crash, bouncing or rising; ▼ Weakened into losing or sold off; otherwise ● Mixed); sorted by share; 4 rows plus See all (panel) and a Sector Pulse link; on phone the tags sit under the name)_
C45. [x] 5. Footnote: information, not advice.  _(P3: 'Alerts describe reported numbers and past price moves. They are information, not investment advice.')_

**03 Your week ahead**
C46. [x] Optional one-line summary when results are due: "30 of your companies report results this week · busiest day Mon 15 Dec with 9 · 18 record dates · 22 meets".  _(P3: weekSummary, shown only when results are due: 'N of your companies report results this week · busiest day … with n · n record dates · n meets')_
C47. [x] Three equal-height columns (cards): **Results due** (sorted soonest first, then biggest holding) · **Analyst and investor meets** · **Record dates, AGMs, bonus and splits** (+ footer "Recently passed · 4 →"). Each: icon, title, count badge, subtitle, link (Results → / Filings → / Corporate actions →), 3 rows (symbol, what, date box, "filed"), "See all N →". Empty column: centred icon + title + one line. Phone: tabs `Results · n | Meets · n | Record dates · n`, one column at a time.  _(P3: three cards of the same height. Results due: your companies only (the whole market is in 04), soonest first, then biggest holding. Meets → Filings (/news). Records → 'Corporate actions' (/news, because there is no corporate-actions page) with 'Recently passed · n'. Each card has an icon, title, count, subtitle, link, 3 rows with a date box and 'filed', and 'See all N' (the panel grouped by day). An empty card shows a centred icon, a title and one line. On phone: tabs 'Results · n | Meets · n | Record dates · n')_

**04 News, results and IPOs**
C48. [x] Header toggle Your stocks / Whole market. Columns: **Results this week** (3 rows; when only one, a quiet note fills the space) · **IPO open now** (closing today first, then by subscription; pill "Closes today" / "Closes 17 Dec", "11.19× subscribed"; note "The offer document is the final word on every issue.") · **Latest filings** (Yours tag, 2-line clamp, Today/Yesterday). 3 rows each + See all (panel groups by day / Closes today–later). Phone: tabs.  _(P3: Results this week (due first, then filed; a quiet note fills the space when there is one item) · IPO open now (ipoLists: closing today first, then by subscription; pills and note kept) · Latest filings (Yours tag, 2-line clamp, Today/Yesterday). 3 rows each plus See all (the panel groups by day, or Closes today / Closes later / Opening next); phone tabs)_

**05 Market brief**
C49. [x] Timeline `Before open 07:43 | At the open 09:15 | Now 10:25 | After close from 15:30` (height kept steady when switching on desktop). Lead sentence (serif), one plain line. **What it means for you** panel: left block "Your money today −0.61% / −₹1,25,382 / Nifty 50 −0.28% · slightly weaker" (click → Your money); right rows DRAGGING (chips SILVERBEES −₹59,081 …), LIFTING, WATCH (INFY −1.64% + note), TODAY (3 IPOs close · no results this week). Chips open the company. Four tiles: Nifty 50 now · Asia now · US last night · FII · DII on Monday (each with i). Phone: tiles become a swipe row. Read the full brief →.  _(P4: the timeline Before open (until 09:15) · At the open (09:15) · Now (HH:MM, or 'closed') · After close (from 15:30). It opens on the moment of the day; a day with no session opens on the last close. On a desktop the body keeps the height of the tallest moment seen (414 px in all four at 1440). Serif lead sentence and one plain line for each moment. What it means for you: Your money today (% and ₹) with 'Nifty 50 x% · in line / slightly weaker / weaker…'; clicking it goes to Your money. DRAGGING = the 3 biggest ₹ falls, LIFTING = the 2 biggest ₹ gains (shares and held ETFs), WATCH = the biggest % move among your shares, TODAY = IPO closing today (top subscription) · your results this week. Chips open the company; a BSE code reads as the company's name. Tiles: Nifty 50 now / at the close · Asia (its close date) · US last night · FII · DII on <day>, each with (i). On phone the tiles are a swipe row. 'Read the full brief →' opens every moment with Rupee, Gold, Brent (greyed when stale, D-03) and India VIX. Decision: GIFT Nifty is not on FinLit (no feed), so Before open starts from the overseas closes and says so, with a greyed GIFT Nifty tile. FinLit stores Asia's closes once a day, so the tile reads 'Asia · close of <date>', not 'Asia now')_

**06 The market**
_P4 finding for P6 (D-01): the live feed's BSE SENSEX row (SNSXSENSEX, dhan) said −0.81 points (0.00%) on 16 Dec, though the stored close of 15 Dec (84,459.91) against 83,536.51 is −1.09%; SENSEX 50 is the same. The feed's previous close for these two looks wrong, so the day change must come from the stored previous close._
C50. [x] - Toolbar: **Nifty 50 | Sensex** · **D | W** · **Candles | Bars | Line** · **1M 3M 6M 1Y 3Y 5Y** (Sensex: 3Y/5Y disabled with tip "FinLit's stored Sensex history starts on 26 Dec 2024"; switching to Sensex on 3Y/5Y falls back to 1Y). Phone: toolbar is one sideways-scrolling row.  _(P4: the toolbar Nifty 50 | Sensex · D | W · Candles | Bars | Line · 1M 3M 6M 1Y 3Y 5Y. Sensex 3Y/5Y are off with the tip 'FinLit's stored Sensex history starts on 26 Dec 2024'; switching to Sensex on 3Y/5Y falls back to 1Y. On phone the toolbar is one row that scrolls sideways (658 px of buttons in a 348 px row))_
C51. [x] - Head: "Nifty 50 · live 10:25 IST", level, change % and points; returns 1M / 6M / 1Y and P/E.  _(P4: head 'Nifty 50 · live HH:MM IST' (or 'close of 16 Dec'), the level, change % and points; 1M / 6M / 1Y and P/E)_
C52. [x] - OHLC readout line (cream strip): default = today; on hover/drag shows that bar's date (or "Week to …"), O H L C and % change vs previous bar; crosshair lines.  _(P4: the readout defaults to today (the live bar), hover shows that bar's date (or 'Week to …'), O H L C and the % change against the previous bar; crosshair lines)_
C53. [x] - Legend: 50-day average (amber), 200-day average (blue) — daily only; previous close dashed line; price tag at the right axis (green/red).  _(P4: the key reads 50-day average (amber) · 200-day average (blue) · Previous close (dashed), daily only (weekly bars draw no averages); the previous close is drawn as a dashed line; the price tag at the right axis is in the day's colour)_
C54. [x] - Candles: green up / red down, wick 1 px, body width ≤ 10 px; Bars: OHLC ticks; Line: close with soft area. Weekly bars aggregate Mon–Fri. Today's live bar is appended to stored history.  _(P4: candles green up / red down with wicks; Bars; Line in the day's colour; weekly bars aggregate Monday to Friday; today's live bar is added to the stored history. A close without open/high/low is added only to a closes-only history, so candles never turn into a line)_
C55. [x] - Stats: Period high · Period low · From the low · {period} change · From the high (i).  _(P4: Period high · Period low · From the low · {range} change · From the high (i))_
C56. [x] Right column: index table (Nifty 50, Sensex, Nifty Bank, Nifty Midcap 100, Nifty Smallcap 100, Nifty IT, India VIX; VIX change neutral colour; phone shows first 4) and **Breadth of [scope ▾]** card (split bar rising/unchanged/falling, counts, plain sentence, size-weighted and typical stock). Scope options: `07_market_breadth_and_heatmap_options.md`.  _(P4: the index table (Nifty 50, Sensex, Nifty Bank, Midcap 100, Smallcap 100, IT, India VIX); VIX's change in the neutral colour; phone shows the first 4. 'Breadth of' has 114 choices under the pack's keys (all + 7 + 8 + 18 indices + 22 sectors + 58 industries), each with the live count of members with a price, remembered in this browser (fd748-bscope). Size-weighted = companies above ₹100 Cr. An index without a member list says so (D-07))_
C57. [x] Below: "WHAT THE MARKET ADDS UP TO" + Show the six readings → (panel) and the verdict bar: cream panel, 4 px left edge coloured by the overall reading (gold = mixed, green = good, red = warning), "TODAY, SO FAR" label, three tags (1 good sign / 3 mixed / 2 warnings), one sentence.  _(P4: 'WHAT THE MARKET ADDS UP TO' with 'Show the six readings →' (side panel: verdict, the six readings, Breadth by size: Nifty 50 / Next 50 / Midcap 150 / Smallcap 250 / Microcap 250 / All listed); the verdict bar is a cream panel whose 4 px left edge follows the largest group (gold mixed, green good, red warning), 'TODAY, SO FAR' or 'AT THE CLOSE · date', three tags and one sentence. The six readings card that sat below the section is replaced by this bar and its panel)_
C58. [x] Phone: tabs `Chart | Indices and breadth`.  _(P4: on phone, tabs 'Chart | Indices and breadth')_

**07 Sectors and industries**
C59. [x] Left: **Today's move · 22 sectors** (3 up · 19 down): diverging bars around a centre line, top 6 + dashed "10 sectors in between · See all 22 →" + bottom 6; footnote on weighting. When the right card is taller, the left list adds rows to fill (never leaves a gap).  _(P5: 'Today's move · 22 sectors' with '3 up · 19 down', bars round a centre line, top 6 + dashed '10 sectors in between · See all 22 →' (the side panel, all 22) + bottom 6 (phone 4 + 4); footnote 'Each sector's move weights its companies (above ₹100 Cr) by market value'. While the right card is taller, a row is added at each end until both end on one line (desktop, side by side only))_
C60. [x] Right: **Your sectors, by share of your shares** (17 sectors), sentence "63% of your shares sit in sectors that are below trend on Sector Pulse.", table Sector (industries count) | Shares | Share of yours (bar + %) | Sector Pulse tag (i explains the five states). 6 rows + "See all 17 of your sectors →".  _(P5: 'Your sectors, by share of your shares' + 'N sectors', the sentence (Sector Pulse 'Below trend' share, rounded), table Sector (industries · phone: shares) | Shares | Share of yours (gold bar + %) | Sector Pulse tag (red / amber / green) with (i); 6 rows (phone 5, Compact 4) + 'See all N of your sectors →' (side panel). Decision: the states keep Sector Pulse's own names (e.g. 'No clear signal', not 'Steady'), so the dashboard and /sectors read the same; the (i) uses those names. Gold only, as Sector Pulse; Silver sees today's move and a line to the plans)_
C61. [x] Phone: tabs `Today's move | Your sectors · 17`. Links: Open Sector Pulse → · Sector Rotation →.  _(P5: phone tabs 'Today's move | Your sectors · N' (one card at a time); links Open Sector Pulse → · Sector Rotation →)_

**08 Dividends (full width)**
C62. [x] Left 38 %: two stat boxes (Received since 1 Apr ₹1,05,575 before tax, with i · Payouts 122 from 94 of your 114 companies) and **Coming up** (record dates: symbol, "₹x a share", date box, "≈ ₹ you receive"; 3 rows + See all; empty text when none). Right 62 %: Payouts by month bar chart (Apr–Dec, value labels) + note about missing buy dates (i).  _(P5: left 38%: Received since 1 Apr (i) + 'before tax', Payouts 'from N of your M companies'; Coming up · N: symbol, '₹x a share · Interim dividend', date box, '≈ ₹ you receive' (amount × shares held now, hidden with Hide amounts); 3 rows + See all (side panel); the empty line. Right 62%: Payouts by month (Apr to this month) with value labels, 170 px (Compact 130); the buy-dates note with (i). Phone: one column)_

**09 FII / DII flows and 10 Global markets (side by side, equal height)**
C63. [x] 09: FII / FPI net and DII net boxes (▲/▼, streak), legend, 10 / 30 sessions switch, bar chart (FII blue, DII amber), last-30 totals (i), link.  _(P5: the two net boxes (▲ / ▼, the run of days), legend, the 10 / 30 sessions switch (remembered), FII blue / DII amber bars, 'Last N sessions' totals with (i): 'Sum of daily net figures, cash market, exchange trades only. IPO and QIP allotments are not included.' Decision: the pack's '8 Nov was the Diwali session' is left out, as it is only true for that window)_
C64. [x] 10: tabs `US −1.1% | Europe −0.1% | Asia +0.8% | Commodities | Currency & yields` (region average in the tab), table Name (date under) | Last | 1 day | 1 week | 1 month. Stale feeds are greyed (e.g. Brent, WTI last updated 8 Dec).  _(P5: tabs 'US −1.3% | Europe −0.9% | Asia −0.4% | Commodities | Currency & yields' (16 Dec live; the average of the region's fresh indices, one decimal), one row (a phone scrolls it); table Name (place and date under) | Last | 1 day | 1 week | 1 month (the last two leave on a phone and in Compact); a feed more than 4 days old is greyed, 'stale · last updated <date>', its day move a dash. Headings still sort (kept from #616))_

**11 Heatmap**
C65. [x] Header: scope picker (Yours: My shares, My watchlist · 33 indices · 22 sectors · 58 industries), sort (Biggest gain first · Biggest fall first · A to Z · Market value), Grid | List, expand. Options: `07_…options.md`.  _(P5: Scope ▾ 'Yours' (My shares, My watchlist, each with its count) then Broad market 7 · Mid and small 8 · Sector and theme 18 · NSE sectors 22 · NSE industries 58, counts priced today ('Nifty 50 (50)'); Sort ▾ the four (keys gain / fall / az / mcap); Grid | List; expand. Remembered in this browser (hmScope, hmSort, hmView; the site heatmap's old choice carried over once))_
C66. [x] Grid: tiles sized to fit (min 98 px desktop / 64 px phone; compact 86 / 58), name + %, colour by move (9 steps, tokens `--hm1…9`), held stocks get a dark ring and dot. Big scopes show the first 120 (sectors/industries the 100 largest) with the expanded view for all. List: 12 rows + See all. Footer: "Nifty 50 · 18 up · 32 down · size-weighted −0.27% · ▢ you hold it" + colour legend −1.5 % … +1.5 %. Phone: scope full width, sort + Grid/List on the second row.  _(P5: tiles min 98 px (measured 100 at 1440) / 64 px phone (80 at 390, 4 across), Compact 86 / 58 (CSS, tested); name + %; nine steps --hm1…9 with --hmf text (all nine seen live); held = 2 px ink ring + dot (12 on the test portfolio, none in My shares); 120 in place (a sector or industry its 100 largest by market value), 'largest N of M … (all M in the expanded view)'; List 12 rows (Stock | Industry | Today | Market value) + See all (side panel); footer 'Nifty 50 · 12 up · 38 down · size-weighted −1.04% · 16 Dec close · ▢ you hold it' + legend −1.5% … +1.5% (9 swatches); phone: scope full width (332 px), sort + Grid | List on the second row; hover tip 'SYM · industry · move · ₹ Cr · you hold it' (02 #49))_

**FAQ and footer**
C67. [ ] FAQ: 9 questions in 2 columns (1 on phone), rows 44 px, + to open (answers in `02_i_button_texts.md`). Footer: dark slate in both themes, 4 link columns, © and disclaimer.

**3. Density**
C68. [ ] **Detailed** (default) and **Compact** (remembered, key `density`). Compact: card padding 14/16 px, table cells 5 px vertical, section subtitles and explanatory notes hidden, charts shorter (market 200 px, dividends 130, flows 150), heatmap tiles 42 px, top box 107 px. Same data, nothing removed. Page height: Detailed 7,350 px → Compact ≈ 5,850 px at 1440.

**4. Themes**
C69. [ ] Light (default, or the device setting on first visit) and Dark (live FinLit dark palette). Switch: sun/moon button in the header, remembered (key `theme`), applied before first paint (no flash) via `html[data-theme]`. All colours are tokens — see `03_colours_and_styles.md`. Charts, heatmap, pills and tags all switch.

**5. Layout presets ("Set up for")**
C70. [ ] My own layout · Long-term investor (opens money, alerts, sectors, dividends; folds flows, global, heat) · Mutual fund investor (opens money, dividends, brief; folds flows, global, heat, sectors) · Active trader (opens market, brief, heat, flows, global, sectors; folds dividends). Customise panel: on/off per section, starts open/folded, Reset.

**6. Preview-only (do not build)**
C71. [ ] - "Preview a busy results week" switch in Customise and the striped sample bar — sample data to show how lists stay short.
C72. [ ] - Toasts that say "would open …" for links.
C73. [ ] - Sample numbers and portfolio names ("Portfolio A · Upstox").

## D. Problems U-01 to U-20 and data fixes D-01 to D-12 (05)

U-01. [x] AI summary box at the top adds length and repeats other sections -> Removed  _(P1)_
U-02. [x] Your money has no portfolio choice -> "All portfolios ▾" picker next to the tabs, directly above the table; summary, table and movers follow it  _(P2: picking Portfolio A gives Holdings 2 (2 shares · 0 funds · 0 ETFs); movers and table follow)_
U-03. [x] Watchlist box too big and overlapping; separate section -> Watchlist is a tab in Your money with search, compact table, 6 rows + See all  _(P2: Watchlist tab with search, compact table, 6 rows + See all)_
U-04. [x] Alerts are large text-heavy tiles; 30 results would mean 30 boxes -> Summary bar + ranked list (5 rows) + See all panel with search and grouping  _(P3: a summary bar, a ranked list of 5 rows and the See all panel with search and grouping (the tiles were removed))_
U-05. [x] Market breadth and heatmap do not offer every index, sector and industry -> 114 breadth choices, 115 heatmap choices (07)  _(P4: breadth offers the 114 choices; P5: the heatmap the 115, with counts; every index offered has its member list)_
U-06. [ ] Market brief is thin -> Timeline, lead sentence, "What it means for you" panel (dragging / lifting / watch / today), 4 tiles
U-07. [x] Page gets stuck while scrolling -> Scroll-spy must only scroll the section bar, never call `scrollIntoView` on the page during scroll; no `backdrop-filter` on large sticky areas in light mode; one rAF-throttled scroll handler  _(P1)_
U-08. [x] BSE codes shown as company names (526443 etc.) -> Always the short company name  _(P2–P4 rows use the company name; P6: a heatmap tile outside the price universe takes its name from Your money)_
U-09. [~] Big empty spaces next to short boxes -> Equal-height columns, lists that fill spare height, Dividends full width, controls moved into headers  _(P3: the Week and News columns are the same height and fill their space; Dividends full width and the header controls come in P5/P7)_
U-10. [ ] Lists grow the page when opened ("show all" in place) -> Every "See all" opens the side panel; page height never changes (checked: opening every control left the page at the same height)
U-11. [x] "Your funds this week" repeats the Mutual funds table -> Section removed; its weekly checks are the top strip of the Mutual funds tab  _(P1)_
U-12. [ ] Market chart modes must not be lost in the rework -> Keep live's Nifty 50 / Sensex, D / W, Candles / Bars / Line, 1M–5Y and OHLC on hover; add 50/200-day averages, previous-close line, returns row and the stats row
U-13. [~] Explanations written as paragraphs inside cards -> (i) dots with popovers, same component as the portfolio pages  _(P1: the (i) component and its popover; each section moves its explanations to (i) in its own phase)_
U-14. [~] Hard-coded colours break dark mode -> Every colour is a token; light and dark values in 03; all text passes WCAG AA  _(P1: every colour of the dashboard is a token (light and dark, the pack 03 values); the WCAG run is P7)_
U-15. [~] Small tap targets (20 px text links), no focus ring -> 28 px links, 36 px buttons, 44 px FAQ rows, visible focus ring  _(P1: as C8)_
U-16. [x] "All sections" did nothing when already at the top -> Opens the sections panel (jump list with live summaries, Fold all / Open all)  _(P1)_
U-17. [x] Holdings count includes a followed ETF (126 instead of 125) -> Held ETFs only  _(P1)_
U-18. [x] Alerts KPI "7 automatic" while the section shows 5 -> Both count alert groups ("5 this month")  _(P1)_
U-19. [x] Heatmap List view adds ~1,870 px of rows -> 12 rows + See all  _(P5: List view 12 rows + "See all N" in the side panel; tests heat616)_
U-20. [x] Ticker text slides under the "LIVE" label ("ISTNifty 50") -> Label sits above the moving track  _(P1)_
D-01. [x] `/api/indices` has BSE SENSEX twice -> One row per index; the preview hides the duplicate  _(P6: `one_per_name` keeps one row per name and exchange: SNSXBSE30 dropped, 279 → 278 live rows. Found in Step 1 too: after the bell Dhan sent Sensex −0.81 pts / −0.00% (its previous close was the day's close) and BANKEX, ENERGY, POWER with no move; the move now comes from the official previous close FinEdge holds whenever Dhan's is missing or more than 0.1% off: −923.40 / −1.09%. Tests test_indices, test_indices_dhan)_
D-02. [x] Sensex history `/api/indices/SNSXSENSEX/history` starts 26 Dec 2024, has no rows for 8–14 Dec and the last rows are weekly -> Daily OHLC back to at least Dec 2021 like Nifty 50 (1,232 rows); until then 3Y/5Y stay disabled for Sensex and the chart shows "History to 7 Dec"  _(P6: a history that is short or misses more than a tenth of the last 90 days' weekdays is filled from Dhan's daily index candles (Sensex id 51), only when the two agree (median gap ≤ 0.5% over ≥ 20 shared days); `filled` counts the days added; first visitor gets FinEdge's rows, Dhan asked behind; a failure is saved so Dhan is not asked again at once. Measured live: 481 rows from 26 Dec 2024, 1–4 and 8–10 Dec missing. 3Y/5Y stay off with the reason until the history covers them (P4))_
D-03. [x] Brent and WTI last updated 8 Dec -> Fix the feed; keep greying any figure older than its normal update time  _(P6: the card reads Brent and WTI from the front-month futures first, as /world/markets does, with EIA spot (published weekly) behind; measured live: EIA 8 Dec against futures of 16 Dec. Row line "Front-month futures · 16 Dec · Yahoo Finance"; a figure older than 4 days stays greyed (P5). Tests test_global_markets_294, global616)_
D-04. [x] US indices show the 14 Dec close at 10:25 IST -> Correct, but every row must carry its close date (done in the design)  _(P5: every row shows its date or place and session line)_
D-05. [x] Some holdings have only a BSE code (526443, 505890, 544937) -> Map to the company master's short name everywhere (tables, movers, alerts, heatmap)  _(see U-08)_
D-06. [x] Followed ETFs come back inside holdings -> Flag held vs followed in `/api/me/*`  _(P6: `/api/me/etf-portfolio` items carry `held` (units above zero) and the answer `heldCount` / `followedCount`; the dashboard reads the flag. Test test_etfportfolio_api)_
D-07. [~] Only 33 of 279 indices have member lists in `/api/markets/members` -> Member lists for the remaining 246 so they can be offered in breadth and heatmap  _(Every index the pack offers (33) has its list. Probed NSE's archive: 17 more lists exist (Core Housing, CPSE, Defence, Tourism, Mobility, Total Market and others); not added in this task because the Stock screener's index filter reads the same table and would change too. Recorded as a next idea. BSE indices: no public list)_
D-08. [x] Mutual funds sit in separate fund books, so picking one equity portfolio shows no funds -> Link fund books to portfolios, or keep the note "Mutual funds are kept in separate fund books…"  _(P2: the note "Mutual funds are kept in their own fund books, so they show under All portfolios.")_
D-09. [~] Sector Pulse is weekly (11 Dec) -> Daily update (the header chip shows the date either way)  _(The sector board has updated every morning since 5 Dec; the Sector Pulse states are read on weekly bars by its model (docs/SECTORS.md), so the chip shows the week's date and says so (P5). The model is left as it is: a Sector Pulse change, not a dashboard one)_
D-10. [x] Holdings have no buy dates -> Buy dates on the Equity portfolio for exact dividends and SIP detection; until then show the notes in the design  _(P5: the buy-dates note with i on Dividends)_
D-11. [x] Results / filings / corporate-actions feeds -> Need: results board-meeting dates for the coming week, meet schedules, record dates with amount per share, and "Recently passed" (30 days) per company  _(P3: Week ahead reads the results calendar, meets, record dates with amount per share and Recently passed)_
D-12. [x] Alerts -> Need per alert: stock, type, date, figures (profit %, revenue %), note, and a "seen" flag for "n new since your last visit"  _(P3: alerts with stock, type, date, figures and note; "n new since your last visit" from POST /api/visits/dash-alerts)_

## E. Acceptance checklist (06)


**Layout and look**
E1. [ ] Section order, numbers and titles exactly as 01 §2 (11 sections; no Watchlist or Your funds sections).
E2. [ ] Top box is two rows (≈117 px desktop); controls one group, all 34 px tall.
E3. [ ] Section bar is its own card; edge fades + arrows when it overflows; "All sections" opens the sections panel.
E4. [ ] Nothing runs outside its box at any width (no sideways scroll on phone except the intended swipe rows: tabs, section bar, brief tiles, chart toolbar, heatmap scope).
E5. [ ] Paired boxes end on the same line (Market chart / index column, Sectors left / right, FII-DII / Global, the three columns in Week ahead and News).
E6. [ ] Fonts, sizes, radii, paddings as 03; all colours from tokens (no raw hex in components).

**Lists stay short (core rule)**
E7. [ ] Alerts 5 rows (phone 4), industries 4 (phone 3), week/news columns 3, holdings tables 6, Your sectors 6 (phone 5), dividends Coming up 3, heatmap List 12.
E8. [ ] Every "See all", "Recently passed", "sectors in between" and "Show the six readings" opens the side panel; the page height does not change.
E9. [ ] Panels with more than 8 items have a search box and grouped rows.
E10. [ ] With 30 results, 46 market results, 12 IPOs, 40 filings and 18 record dates, the desktop page grows by no more than about 5 %.

**Your money**
E11. [x] Summary bar: Value, Today (with up/down counts), 1 year (with Nifty), Holdings (held ETFs only).  _(P2 (money748 figures; drive in 4 views))_
E12. [x] Portfolio picker + Hide amounts sit right above the table; picking a portfolio updates summary, table and movers; Hide amounts stays correct across tabs.  _(P2 (money748 picker; drive))_
E13. [x] All table has no score/trend columns; rows open their tab.  _(P2 (money748))_
E14. [x] Equity: search filters as you type (focus stays in the box), score / trend / sector / up-down filters combine, counter and Clear work, headers sort.  _(P2 (money748 Equity tab; drive))_
E15. [x] Mutual funds: weekly checks strip + aligned table. Watchlist tab complete.  _(P2 (funds616, money748))_
E16. [x] "What your stocks say" = two chips; popovers open on hover (desktop) / tap (phone) and close on outside tap.  _(P2 (money748; drive popover check))_

**Charts and pickers**
E17. [ ] Market chart: Nifty 50 / Sensex, D / W, Candles / Bars / Line, 1M–5Y; Sensex 3Y/5Y disabled with tip; OHLC readout follows the mouse/finger; 50/200-day lines on daily only; price tag at the right axis.
E18. [ ] Breadth scope has all 114 choices (07) and the sentence and counts change with it.
E19. [ ] Heatmap scope has all 115 choices, 4 sorts, Grid/List; held stocks ringed; colours match the 9 steps in both themes.

**Text and data**
E20. [ ] Every i text, popover and FAQ answer word-for-word as 02.
E21. [ ] No BSE codes as names; true minus; Indian grouping; "—" for missing; every non-live figure shows its date.
E22. [ ] Data fixes D-01…D-12 done or their fallback notes shown.

**Access and behaviour**
E23. [ ] All text passes WCAG AA in both themes (run `reference/tests/contrast.py` against the build).
E24. [ ] Text links ≥ 28 px tall, buttons ≥ 36 px, FAQ rows ≥ 44 px; focus ring visible; icon-only buttons have names.
E25. [ ] Theme switch remembered and applied before first paint (no flash); density, layout, folds, alert order remembered.
E26. [ ] Scrolling never jumps or sticks (no backward jumps; scroll handler < 16 ms).
E27. [ ] Every clickable element does something (run `reference/tests/crawl.py`).

## F. Standing rules

F1. [ ] Numbers correct and current, and every blank says why.
F2. [ ] Describe, never advise (no buy, sell, hold, target, "best").
F3. [ ] The disclaimer stays.
F4. [ ] Each plan sees what it allows (Free, MF+ETF, Equity, combined, Gold, Platinum; task #410).
F5. [ ] Desktop and phone, light and dark.
F6. [x] No job is stopped or weakened.  _(P1)_
F7. [ ] i texts and FAQ word for word as 02.
