# 01 · Search panel — layout and behaviour

Everything here can be seen working in `reference/preview/index.html`. Screenshot names are in brackets.

## 1. Opening and closing
- Opens from the header search bar (desktop), the search icon (phone), **Ctrl K / ⌘K**, or **/** anywhere outside a text field.
- Opens with an empty box on the **All** tab (if the box was cleared last time). Focus goes into the box.
- Closes with **Esc** (first Esc clears the text, second closes), the Esc button, the back arrow (phone) or a click on the dimmed page.
- When it closes, focus returns to the header search bar / icon.
- The page behind does not scroll while the panel is open.

## 2. Panel size and layout (desktop)
- Box: `width: min(1240px, 100vw − 48px)`, `height: min(780px, 100vh − 48px)`, top `max(24px, 4vh)`, centred, radius 18, opaque `--surface`, `--shadow-lg`. Dimmed page behind: `--scrim` + 3 px blur.
- On screens 820 px tall or less: top 12 px, height `100vh − 24px`, smaller search box (44 px) and tabs (38 px) — so the preview still fits on a 1366 × 768 laptop.
- Inside, top to bottom: search row → tabs → filter row (only on Stocks / Mutual funds / ETFs) → body (results list | preview pane) → footer.
- Preview pane: **400 px**; **340 px** when the box is 1,200 px wide or less; **hidden** when the box is 900 px wide or less (then a tap on a row opens the details sheet, §8).
- **Sizes follow the panel width, not the screen width** (CSS container queries on the box and on the list). This was added because the live box today is 980 × 728 — with screen-width rules the wide table broke inside it (names vanished, last column cut). See `screenshots/laptop_and_narrow/04_live_box_size_980x728.png`.

## 3. Search row, tabs, footer
- Search box: 48 px tall, 1.5 px `--border-strong`, gold focus ring; magnifier left; clear (×) appears when there is text; "Esc" key button on the right (desktop).
- Placeholder: "Company, ticker, fund, ETF, index or page".
- Tabs: **All · Stocks · Mutual funds · ETFs · Indices · News · Learn & pages**, then a disabled "Global SOON". Each tab shows its result count when there is a query; tabs with 0 results are dimmed. Active tab: ink text + 3 px gold underline. On phone the tab row scrolls sideways with a fade at the right edge.
- **Tab** / **Shift+Tab** in the box moves between tabs; clicking a tab returns focus to the box (desktop).
- Footer (38 px): key hints (↑ ↓ move · Enter open · Tab next type · Esc clear · close), then the status line, then "Information only, not advice." after a thin divider. Status examples: "22 companies · 2 ETFs · 1 index · 2 pages and guides · 2 news items"; Stocks browse: "40 of 263 shown · prices live 11:54 am"; empty All: "Search 5,878 companies, 8,500+ funds, 279 indices, ETFs and pages". Key hints and the disclaimer are hidden below 960 px (the disclaimer then sits at the bottom of the details sheet).

## 4. Empty box (All tab)  [desktop 01]
Top to bottom:
1. **One line: Recent searches + Try.** Up to 5 recent searches as chips with a clock icon, "Clear", a thin divider, then "Try" chips (dashed outline) that are not already in Recent (3 when there are recent searches, 6 when there are none). The line scrolls sideways if it does not fit, with a fade at the right edge. Clicking a chip fills the box and searches.
2. **Recently viewed** — cards, not rows (§4.1).
3. **Your holdings moving most today** — top 5 held companies by size of today's move (table rows).
4. **Large companies moving most today** — top 5 of the 200 largest by size of today's move.
5. **Jump to a page** — Advanced screener, Sector Pulse, Results, Equity portfolio.

### 4.1 Recently viewed cards  [desktop 01, 15; phone 01]
- Holds the last **10** stocks, funds, ETFs and indices the user **opened** (Enter, "Open full report", "Open fund page" …), newest first. Typed text goes to Recent searches, not here.
- Heading "RECENTLY VIEWED" + count badge (gold) + "Clear".
- Card (≈ 140 px tall): logo (24 px; held stocks get a small green dot) · name (one line) · "Stock · Banks" / "Fund · Flexi Cap Fund" / "ETF · Gold ETF" / "Index · …"; price large with today's change in a green / red pill; middle line — stocks: 1-year mini chart + "1Y +77.0%" (if the 1-year data is not loaded: "ST Uptrend LT Sideways"); funds: 1Y and 3Y a year; ETFs: 1Y and 3Y a year; index: "3 ETFs track it"; footer: score ring + word (Prism Fundamental or fund score; ETF: "₹582 Cr a day"; index: time of value) and "25 min ago / 2 h ago / Yesterday / 3 days ago".
- Hover: lifts 2 px, soft shadow, gold border. Selected (arrow keys / click): gold ring, preview opens on the right. Watchlist star floats in the top-right corner on hover / when selected / when starred.
- **More than 4 items:** about 4½ cards fit across (about 3½ in a narrower panel), so the next card shows half, faded at the edge. ‹ › round buttons sit next to "Clear"; each moves one view along; the left one is disabled at the start, the right one at the end; a fade appears on the side that has more. Trackpad / mouse sideways scroll also works. Arrow keys move through every card and the strip scrolls to keep the selected one in view.
- Phone: cards 140 px wide, swipe, no arrows, no star (star is in the details sheet).

## 5. Results list  [desktop 02–12]
### 5.1 All tab with a query
- Optional line above the groups: **"Browse [Banks · 41 companies →]"** when the query matches an industry or sector (04 §3). Clicking it opens Stocks with that filter applied and clears the box.
- Optional line: "Showing ETFs first because you typed "etf"." / "Showing mutual funds first because you typed "fund"." (04 §2).
- Groups, ordered by their best match: **Companies · Indices · Mutual funds · ETFs · Learn & pages · News**. The first group shows 6 (companies) or 4 rows, the others: companies 5, indices 3, funds 3, ETFs 3, learn 3, news 2. "See all N →" in the group heading opens that tab.
- Matched text is highlighted (`--mark`) in names and tickers.

### 5.2 Table rows (companies, funds, ETFs)
- One header row per group (11 px caps, `--faint`, centred), sticky under the group title while scrolling.
- **Companies — wide list (800 px or more):** logo 36 | name + second line | **Price · today** (price over change, centred) | **Prism Fundamental** (ring + word under) | **Short-term trend** | **Long-term trend** | star column 28 px. Grid: `36px 1fr 100px 132px 124px 124px 28px`, gap 14. A thin vertical divider separates the fundamental column from the two technical columns (header and rows).
- **Companies — narrower list (under 800 px):** `36px 1fr 88px 100px 116px 28px`; the two trend rings sit side by side in one "Technical trend" column, labelled **Short** and **Long** under each ring; the trend word is in the ring's hover text. Header "Fundamental" instead of "Prism Fundamental".
- Second line: industry (or sector) · NSE ticker; BSE-only companies show "BSE" instead of the code. "Yours" pill after the name for held companies.
- Prism Fundamental cell: 34 px score ring (§03) + rating word under it (Strong / Healthy / Average / Weak / Poor) in the rating colour; "Not rated yet" when there is no score.
- Trend cell: 36 px **trend ring with the score inside** (+41, −9, −70) and the trend word under it with a small line icon (rising / flat / falling) — e.g. "↗ Uptrend", "→ Sideways", "↘ Strong downtrend". Hover text: "Short-term trend: Uptrend (+41 on a −100 to +100 scale) — Price has mostly been rising".
- Funds: logo | name + "AMC · category · Direct (regular also)" | **NAV · today** | **Fund score** (ring + word) | **1Y return** | **3Y a year** | star.
- ETFs: logo | name + "category · fund house · TICKER" | **Price · today** | **1Y return** | **3Y a year** | **Traded a day** | star. Narrower list: the last figure column is dropped.
- Row: min height 64 px, divider line between rows, hover `--hover`, selected `--sel` + 3 px gold bar at the left. **Watchlist star** appears on hover / selection (always shown when starred, gold); clicking it adds / removes without opening the row and shows a message ("HDFC Bank added to your watchlist").
- Indices: logo icon | name + "Index" tag + description | value + change. News: headline + "company · date · category" | tone pill (Positive / Neutral / Routine — same width). Learn & pages: icon | title + "area · description" | "Page" / "Guide".

### 5.3 Tab views without a query
- **Stocks** [06]: sort buttons **Size · Fundamental · Today · A–Z**, "263 companies" heading with a grey (i) (preview only), table, "Show 40 more · N left" (also loads automatically near the bottom).
- **Mutual funds** [08]: "Largest funds", one row per scheme (Direct; Regular only if the Plan filter asks for it).
- **ETFs** [09]: "Most traded ETFs". **Indices** [10]: "Main indices · 16 Dec, 11:54 am" + "Search any of the 279 NSE and BSE indices by name." **News** [11]: "Latest company news". **Learn & pages** [12]: grouped by area — My FinLit, My portfolio, Find ideas, Follow the market, Company 360, Quant Lab, Account, then "Guides in Learn".

### 5.4 No results  [13]
"No results for "xyzq"" + "Check the spelling, or search by company name, ticker, fund house or page." + "Did you mean" chips when a company name is 1–2 letters away (e.g. "relaince" → Reliance Industries…), otherwise example chips. The preview pane is hidden so the message uses the full width. With filters on: "Nothing matches these filters" + "Clear filters".

## 6. Filters and sorts
- **Only on their own tab** (not on All):
  - Stocks: All sectors (12 clean sectors with counts) · All industries (58 with counts) · Any size (Large = top 100 by market cap, Mid = 101–250, Small = 251+) · Any fundamental score (Strong … Poor) · **Any trend alignment** (the 9 labels, 02 §4) · Only mine · Clear.
  - Mutual funds: All categories · Direct and regular / Direct plans / Regular plans.
  - ETFs: All ETF types.
- Active filter: gold pill. Phone: "Only mine" + "Filters · n" button that opens the filter sheet (§8).

## 7. Preview pane (right)  [desktop 02, 17–20]
Fixed layout that **must fit without scrolling** (checked at 1024×768 and up); the action buttons stay at the bottom.
### 7.1 Stock
1. Logo 44 · name (serif 19) + "Yours" pill · "NSE: TDPOWERSYS · Heavy Electrical Equipment" · star button.
2. Price (23 px) · change (₹ and %) · "Live · 11:54 am".
3. 1-year mini chart (40 px) with "1 year" and "1M · 6M · 1Y" returns.
4. 52-week range bar with low, "% below high", high.
5. Card **PRISM FUNDAMENTAL [Strong] (i)**: 48 px ring · four part bars (Growth & profit, Valuation, Quality, Risk — green ≥ 70, gold 40–69, red < 40). Under a thin line: **TECHNICAL TREND (i)** with the **trend-alignment pill** on the right (e.g. "◆ Bounce in a downtrend", green / gold / red), then two halves: 36 px trend ring with score · "Short term" / **↗ Uptrend** / "5–20 sessions", and "Long term" / **↘ Downtrend** / "6–18 months". If the alignment pill does not fit next to the heading it moves to its own line (never outside the card).
6. Key numbers: Market cap · P/E · ROE · Debt/equity (P/B for banks).
7. Strengths (+, green) and watch-outs (!, amber), one line each.
8. Buttons: **Open full report** (primary) · **Prism report** · **Compare**. In a 340 px pane: "Open report · Prism · Compare".
### 7.2 Fund
Name + "AMC · category · plan"; NAV + change + "NAV on 15 Dec"; three return tiles (1 year, 3 years a year, 5 years a year); card **FUND SCORE [Healthy] (i)** with ring, "Rank 1 of 36 among flexi cap funds, direct plans" and four pillar pills (Performance / Risk / Cost / Quality: Strong / Fair / Weak); Fund size · Expense ratio · Plan. Buttons: Open fund page · Compare.
### 7.3 ETF
Name + "fund house · category ETF · NSE: TICKER"; price + change + "Close 15 Dec"; 52-week range; tiles 1 year · 3 years a year · Traded a day; "Other gold ETFs" with 1Y. Buttons: Open ETF page · Compare.
### 7.4 Index
Name + "Index · description"; value + change + time; "ETFs that track it" (3, with price and change) or "No listed ETF tracks this index exactly."; "Other main indices" (3). Buttons: Open index · How it works.
### 7.5 News
Company + "date · category · Exchange filing"; headline (serif); "Positive tone" pill (never a raw number); company card with price, change, Prism Fundamental ring and the two trend rings (Short / Long); "More company news" (3). Buttons: Read the filing · Company.
### 7.6 Page / guide
Title + area; one-line description; path; "Also in My portfolio" (or "Popular pages" when the area has no other page) / "More guides". Button: Open page / Read guide.
- Related rows in 7.4–7.6 are buttons: they fill the search box with that name.

## 8. Phone (≤ 640 px)  [phone 01–10]
- Full-screen, opaque sheet with its own header: back arrow · search box · clear. The site header, bottom bar and floating button must not show over it. Safe-area padding top and bottom.
- Rows: two lines. Company: name (+ green dot on the logo for held companies instead of the "Yours" pill) / "ST Uptrend · LT Strong uptrend" in colour; right side: price over change, Prism ring. Fund: name / "AMC · category · plan"; NAV over change; fund score ring. ETF: name / second line; price over change.
- Tap a row → **details sheet** from the bottom (max 88% height, grab handle, ✕) with the same preview card and buttons; "Information only, not advice." at its foot. Focus moves to the sheet (no focus ring on the ✕ when it opens).
- Filters: "Only mine" + "Filters · n" → filter sheet with native selects (Sector, Industry, Company size, Prism Fundamental score, Trend alignment, Only companies I own) and "Clear all" / "Show results".
- Tabs scroll sideways; recent line scrolls sideways; recently viewed cards swipe.

## 9. Keyboard and accessibility
- Box is a combobox (`aria-controls` = list, `aria-activedescendant` = selected row). Rows are options with a full `aria-label` (e.g. "HDFC Bank, ₹872.55, −0.19% today, Prism Fundamental 59 Average, short-term Uptrend, long-term Uptrend"; held: ", you own it").
- ↑ ↓ move (wraps), Enter opens, Tab / Shift+Tab change tab, Esc clears then closes, mouse hover also selects (desktop).
- Info (i) buttons are real buttons with an `aria-label` ("What is Prism Fundamental?"); the tip shows on hover and keyboard focus; 15 px with a 29 px hit area.
- Visible focus ring everywhere (`#6d5bd0`; dark `#a78bfa`). Motion reduced when the user asks for it.
