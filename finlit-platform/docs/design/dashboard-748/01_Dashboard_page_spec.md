# 01 · Dashboard page spec (desktop + phone)

Page: `https://finlitventures.com/dashboard` · approved preview: `reference/preview/index.html` (open it in a browser; it runs offline).
Widths checked: 1440, 1024 and 390 px · themes: light and dark · density: Detailed and Compact.

The preview is the source of truth for every size, colour and word. Where this file and the preview disagree, the preview wins; tell us so we can correct the file.

---

## 0. Page rules that apply everywhere

1. **One rule for every list: summary → top few ranked → "See all N →" in the side panel.** The page never gets longer when data grows. Limits: alerts 5 (phone 4), industry changes 4 (phone 3), each column list in Week ahead / News 3, holdings tables 6, Your sectors 6 (phone 5), dividends Coming up 3, heatmap List view 12. The side panel has a search box when it holds more than 8 items and groups rows (by day, by holding size, Rising/Falling…).
2. **No section expands in place.** Every "See all", "Show the six readings", "Recently passed", "sectors in between" opens the side panel (`#drawer`, right side, 430 px desktop / full width phone). Tabs and filters may change a section's height; nothing else may.
3. **Company names, never BSE codes.** When a holding only has a BSE code (e.g. 526443, 505890, 544937), show the short company name (see `reference/source/app1.js → CODE_NAMES` for the map used in the preview; the live site must use the company master).
4. **Numbers:** Indian grouping (₹2,03,16,326), true minus sign "−" (U+2212), "+" on gains, % to 2 dp in tables (1 dp for 1-year returns), "—" for missing. Positive = green token, negative = red token, |x| < 0.005 = neutral.
5. **Every figure carries its time** where it is not live: "NAV 14 Dec", "Close of 14 Dec", "NSE provisional · 14 Dec", "Sector Pulse · 11 Dec".
6. **Info dots (i):** 17 px circle, surface background, 1 px gold border, italic serif "i". Hover (desktop) or tap (phone) opens a light popover (title in small gold caps + text). Same component as the portfolio pages. All texts: `02_i_button_texts.md`.
7. **No buy/sell wording anywhere.** Footer and FAQ say: information only, not investment advice; FinLit is not a SEBI-registered research analyst.
8. **Tap targets** at least 28 px tall for text links, 36 px for buttons, 44 px for FAQ rows. Keyboard focus shows a 2 px gold ring (light) / purple (dark).
9. **Sticky:** site header (58 px) and the section bar under it. Scroll-spy highlights the current section and scrolls only the bar, never the page.

## 1. Above the sections

### 1.1 Ticker (dark tape, 30 px)
"● LIVE · 10:25 IST" label on the left sits above the moving track (the track must never show under the label). Items: index name, level, ▲/▼ and %. Colour of the tape stays dark in both themes.

### 1.2 Banner (dismissable)
Extension promo with "Add to Chrome" and ×. Dismiss is remembered.

### 1.3 Top box (two rows, 117 px desktop, 107 px compact)
- Row 1 left: **Good morning** (serif 30 px, semibold) + "● Market open" pill (green dot with soft pulse; no pulse when the user prefers reduced motion).
- Row 1 right (one group, all 34 px tall): **Layout · My own layout ▾** (presets: My own layout, Long-term investor, Mutual fund investor, Active trader), **Compact | Detailed**, **Customise**.
- Row 2 (fine divider above): `Tue, 15 Dec · Live 10:25 IST · 114 shares · 7 funds · 4 ETFs · 2 followed` (numbers bold, dot separators). Right side: "▶ 30-second tour" text button and the setup chip "Setup 2/5 ▬ Continue ×".
- Phone: title + pill; then Layout picker (full width) + Customise icon; then Compact | Detailed full width; then the counts line (date dropped, "followed" dropped) with tour and setup side by side.

### 1.4 Today in five figures (KPI cards)
Your money today (with i) · Nifty 50 live (sparkline) · Alerts ("0 new" / "5 this month · 0 set by you") · Results and IPOs · FII · DII (mini bars). Each card jumps to its section. Phone: first card full width, others 2 per row.

### 1.5 Section bar (sticky, inside its own card)
White card, 1 px border, 16 px radius, 5 px padding. First item **All sections** opens the panel listing every section with its current one-line summary, plus Fold all / Open all / Customise. Then numbered pills `1 Your money … 11 Heatmap`. When the bar overflows: edge fades + round ‹ › arrows (desktop only). Active pill: dark fill (light theme) / cream fill (dark theme).

## 2. Sections (order, number, title)

| # | id | Title | Header right side |
|---|----|-------|-------------------|
| 01 | money | Your money | expand (desktop) |
| 02 | alerts | Alerts | Create an alert · All alerts → |
| 03 | week | Your week ahead | date chip 15 to 21 Dec |
| 04 | news | News, results and IPOs | Your stocks / Whole market |
| 05 | brief | Market brief | Updated 10:25 IST · expand |
| 06 | market | The market | All 279 indices → · expand |
| 07 | sectors | Sectors and industries | Sector Pulse · 11 Dec |
| 08 | divs | Dividends | To 15 Dec |
| 09 | flows | FII / DII flows | NSE provisional · 14 Dec |
| 10 | global | Global markets | 10:25 IST |
| 11 | heat | Heatmap | scope ▾ · sort ▾ · Grid/List · expand |

Removed from the old page: AI summary, separate Watchlist section (now a tab in 01), separate "Your funds this week" section (now the top strip of the Mutual funds tab in 01).
Every section header: number in gold serif, title serif, one-line subtitle (hidden in Compact), fold chevron. Folding is remembered (key `collapsed2`). Phone hides the expand buttons.

---

### 01 Your money
1. **Summary bar** (4 cells, bordered, first cell cream): VALUE ₹2,03,16,326 + portfolio name · TODAY −₹1,25,382 + "−0.61% · 49 up · 76 down" · 1 YEAR +18.3% + "Nifty 50 −0.7%" · HOLDINGS 125 + "114 shares · 7 funds · 4 ETFs". Followed (not held) ETFs are **not** counted as holdings. Phone: 2 × 2.
2. **Tab row:** tabs `All 125 | Equity 114 | Mutual funds 7 | ETFs 5 | Watchlist 4` on the left; **All portfolios ▾** and **Hide amounts** on the right, directly above the table (phone: picker full width above the tabs, Hide amounts becomes an eye icon). Tabs scroll sideways on phone; "Mutual funds" shortens to "Funds".
3. **All tab table:** Investments | Value | Today (₹ and %) | Up or down today (green/red split bar + "43 up · 71 down") | Biggest move today (name + ₹) | 1 year | Share of total (bar in the row colour) | ›. Rows Equity, Mutual funds, ETFs, Total. A row click opens that tab. No score or trend columns here.
4. **Equity tab:** toolbar = search (name, symbol or industry, live filter) · All scores ▾ · Any trend ▾ (short-term rising / sideways / falling) · All sectors ▾ (sectors present in holdings) · All / Up today / Down today · counter "7 of 114 · Clear" when any filter is on. Table: Stock (name + company · industry) | Qty | Value | Today (% and ₹) | Fundamental score pill | Short-term | Long-term; sortable headers. 6 rows, then "See all 114 shares →" (opens the expanded table) and "Open Equity portfolio →".
5. **Mutual funds tab:** strip "THIS WEEK · 15 TO 21 DEC" with SIP debits / Manager changes / Slipped in category (icons, i on two). Table: Fund (category under; "2nd folio" in the category line) | Value | Today | 1 year | Share | Mutual Fund Score. Note: NAVs of 14 Dec. Phone: score pill under the name.
6. **ETFs tab:** ETF | Tracks | Value (or "Followed") | Today | 1 year | Share.
7. **Watchlist tab:** search · My watchlist 4 / With holdings 116 · + Add a stock; score distribution bar; table (Stock, Held tag, Price, Today, Fundamental score, Short-term, Long-term, Peer label with i), 6 rows + See all; strip "Strong on fundamentals and value" + Open in screener.
8. **What your stocks say** (All/Equity/MF/ETF tabs only): one line with two signal chips — "● Profit grew at 90 of 112 ⓘ" and "● 47 lead their peers, 19 lag ⓘ". Hover/tap opens the popover with tag, explanation, split bar, legend and the button (See the 22 that fell → / See the names →).
9. **Moved most today:** 4 cards (2 biggest gains, 2 biggest falls): name, %, company · industry, S/L trend.
10. Links: All my investments · Equity portfolio · MF portfolio · ETF portfolio.

### 02 Alerts
1. **Summary bar** (4 cells): RESULTS n + green/red bar "x profit up · y down" · INDUSTRY MOVES n · SET BY YOU n (or "Create one") · NEWEST date + "n today" / "nothing new since your last visit".
2. Filter `All · 5 | Results · 4 | Industry moves · 1 | Set by you · 0` and **Order: Biggest holding | Newest** (remembered).
3. **Ranked list** (no tiles): Type tag | Stock (name + company) | What happened ("Profit +94% · revenue +35%" — profit coloured by sign — and the note "Sep quarter, year on year · 2 alerts") | What you hold (₹ + "you hold", or "Following") | Date | ›. Biggest holding order = held value desc, then newest. 5 rows (phone 4), then "See all N alerts →" + "n more · search and filter in the panel". Panel: search, groups "Holdings over ₹3 lakh / ₹1–3 lakh / under ₹1 lakh / Stocks you follow" (or by date when ordered by Newest). Clicking an alert opens its detail in the panel with "← All alerts".
4. **Your industries that changed state · week to 11 Dec:** table Industry | Your share | Last week tag → This week tag | Read (▲ Improved / ▼ Weakened / ● Mixed). Sorted by your share. 4 rows + See all. Phone: tags under the name.
5. Footnote: information, not advice.

### 03 Your week ahead
Optional one-line summary when results are due: "30 of your companies report results this week · busiest day Mon 15 Dec with 9 · 18 record dates · 22 meets".
Three equal-height columns (cards): **Results due** (sorted soonest first, then biggest holding) · **Analyst and investor meets** · **Record dates, AGMs, bonus and splits** (+ footer "Recently passed · 4 →"). Each: icon, title, count badge, subtitle, link (Results → / Filings → / Corporate actions →), 3 rows (symbol, what, date box, "filed"), "See all N →". Empty column: centred icon + title + one line. Phone: tabs `Results · n | Meets · n | Record dates · n`, one column at a time.

### 04 News, results and IPOs
Header toggle Your stocks / Whole market. Columns: **Results this week** (3 rows; when only one, a quiet note fills the space) · **IPO open now** (closing today first, then by subscription; pill "Closes today" / "Closes 17 Dec", "11.19× subscribed"; note "The offer document is the final word on every issue.") · **Latest filings** (Yours tag, 2-line clamp, Today/Yesterday). 3 rows each + See all (panel groups by day / Closes today–later). Phone: tabs.

### 05 Market brief
Timeline `Before open 07:43 | At the open 09:15 | Now 10:25 | After close from 15:30` (height kept steady when switching on desktop). Lead sentence (serif), one plain line. **What it means for you** panel: left block "Your money today −0.61% / −₹1,25,382 / Nifty 50 −0.28% · slightly weaker" (click → Your money); right rows DRAGGING (chips SILVERBEES −₹59,081 …), LIFTING, WATCH (INFY −1.64% + note), TODAY (3 IPOs close · no results this week). Chips open the company. Four tiles: Nifty 50 now · Asia now · US last night · FII · DII on Monday (each with i). Phone: tiles become a swipe row. Read the full brief →.

### 06 The market
Left card (chart):
- Toolbar: **Nifty 50 | Sensex** · **D | W** · **Candles | Bars | Line** · **1M 3M 6M 1Y 3Y 5Y** (Sensex: 3Y/5Y disabled with tip "FinLit's stored Sensex history starts on 26 Dec 2024"; switching to Sensex on 3Y/5Y falls back to 1Y). Phone: toolbar is one sideways-scrolling row.
- Head: "Nifty 50 · live 10:25 IST", level, change % and points; returns 1M / 6M / 1Y and P/E.
- OHLC readout line (cream strip): default = today; on hover/drag shows that bar's date (or "Week to …"), O H L C and % change vs previous bar; crosshair lines.
- Legend: 50-day average (amber), 200-day average (blue) — daily only; previous close dashed line; price tag at the right axis (green/red).
- Candles: green up / red down, wick 1 px, body width ≤ 10 px; Bars: OHLC ticks; Line: close with soft area. Weekly bars aggregate Mon–Fri. Today's live bar is appended to stored history.
- Stats: Period high · Period low · From the low · {period} change · From the high (i).
Right column: index table (Nifty 50, Sensex, Nifty Bank, Nifty Midcap 100, Nifty Smallcap 100, Nifty IT, India VIX; VIX change neutral colour; phone shows first 4) and **Breadth of [scope ▾]** card (split bar rising/unchanged/falling, counts, plain sentence, size-weighted and typical stock). Scope options: `07_market_breadth_and_heatmap_options.md`.
Below: "WHAT THE MARKET ADDS UP TO" + Show the six readings → (panel) and the verdict bar: cream panel, 4 px left edge coloured by the overall reading (gold = mixed, green = good, red = warning), "TODAY, SO FAR" label, three tags (1 good sign / 3 mixed / 2 warnings), one sentence.
Phone: tabs `Chart | Indices and breadth`.

### 07 Sectors and industries
Left: **Today's move · 22 sectors** (3 up · 19 down): diverging bars around a centre line, top 6 + dashed "10 sectors in between · See all 22 →" + bottom 6; footnote on weighting. When the right card is taller, the left list adds rows to fill (never leaves a gap).
Right: **Your sectors, by share of your shares** (17 sectors), sentence "63% of your shares sit in sectors that are below trend on Sector Pulse.", table Sector (industries count) | Shares | Share of yours (bar + %) | Sector Pulse tag (i explains the five states). 6 rows + "See all 17 of your sectors →".
Phone: tabs `Today's move | Your sectors · 17`. Links: Open Sector Pulse → · Sector Rotation →.

### 08 Dividends (full width)
Left 38 %: two stat boxes (Received since 1 Apr ₹1,05,575 before tax, with i · Payouts 122 from 94 of your 114 companies) and **Coming up** (record dates: symbol, "₹x a share", date box, "≈ ₹ you receive"; 3 rows + See all; empty text when none). Right 62 %: Payouts by month bar chart (Apr–Dec, value labels) + note about missing buy dates (i).

### 09 FII / DII flows and 10 Global markets (side by side, equal height)
09: FII / FPI net and DII net boxes (▲/▼, streak), legend, 10 / 30 sessions switch, bar chart (FII blue, DII amber), last-30 totals (i), link.
10: tabs `US −1.1% | Europe −0.1% | Asia +0.8% | Commodities | Currency & yields` (region average in the tab), table Name (date under) | Last | 1 day | 1 week | 1 month. Stale feeds are greyed (e.g. Brent, WTI last updated 8 Dec).

### 11 Heatmap
Header: scope picker (Yours: My shares, My watchlist · 33 indices · 22 sectors · 58 industries), sort (Biggest gain first · Biggest fall first · A to Z · Market value), Grid | List, expand. Options: `07_…options.md`.
Grid: tiles sized to fit (min 98 px desktop / 64 px phone; compact 86 / 58), name + %, colour by move (9 steps, tokens `--hm1…9`), held stocks get a dark ring and dot. Big scopes show the first 120 (sectors/industries the 100 largest) with the expanded view for all. List: 12 rows + See all. Footer: "Nifty 50 · 18 up · 32 down · size-weighted −0.27% · ▢ you hold it" + colour legend −1.5 % … +1.5 %. Phone: scope full width, sort + Grid/List on the second row.

### FAQ and footer
FAQ: 9 questions in 2 columns (1 on phone), rows 44 px, + to open (answers in `02_i_button_texts.md`). Footer: dark slate in both themes, 4 link columns, © and disclaimer.

---

## 3. Density
**Detailed** (default) and **Compact** (remembered, key `density`). Compact: card padding 14/16 px, table cells 5 px vertical, section subtitles and explanatory notes hidden, charts shorter (market 200 px, dividends 130, flows 150), heatmap tiles 42 px, top box 107 px. Same data, nothing removed. Page height: Detailed 7,350 px → Compact ≈ 5,850 px at 1440.

## 4. Themes
Light (default, or the device setting on first visit) and Dark (live FinLit dark palette). Switch: sun/moon button in the header, remembered (key `theme`), applied before first paint (no flash) via `html[data-theme]`. All colours are tokens — see `03_colours_and_styles.md`. Charts, heatmap, pills and tags all switch.

## 5. Layout presets ("Set up for")
My own layout · Long-term investor (opens money, alerts, sectors, dividends; folds flows, global, heat) · Mutual fund investor (opens money, dividends, brief; folds flows, global, heat, sectors) · Active trader (opens market, brief, heat, flows, global, sectors; folds dividends). Customise panel: on/off per section, starts open/folded, Reset.

## 6. Preview-only (do not build)
- "Preview a busy results week" switch in Customise and the striped sample bar — sample data to show how lists stay short.
- Toasts that say "would open …" for links.
- Sample numbers and portfolio names ("Portfolio A · Upstox").
