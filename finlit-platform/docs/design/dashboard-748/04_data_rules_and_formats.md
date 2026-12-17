# 04 · Data, APIs, rules and formats

The preview was filled from the live site's own APIs on 15 Dec 2026, 10:25 IST (snapshot in `reference/source/data1.js … data4.js`). On live, every number must come from the APIs below at request time.

## 1. APIs used (all exist on live today)

| API | Used for |
|---|---|
| `/api/me/*` (portfolios, holdings, watchlists, alerts) | Your money tabs, summary bar, holdings tables, watchlist, alerts "set by you", what you hold in alerts |
| `/api/indices` (279 indices) | Ticker, KPI Nifty card, index table, "All 279 indices" panel, breadth labels |
| `/api/markets/members` (33 member lists) | Breadth and heatmap scopes for indices |
| `/api/screener/universe` (all listed companies with price, change, market value, sector, industry) | Breadth counts, size-weighted and typical moves, sectors move, heatmap tiles, movers |
| `/api/sectors` (22 sectors, 58 industries, Sector Pulse states) | Today's move by sector, Your sectors, industries that changed state |
| `/api/indices/NIF50/history`, `/api/indices/SNSXSENSEX/history` | Market chart (daily OHLC), 50/200-day averages, returns, period high/low |
| `/api/flows` | FII / DII flows section and KPI card |
| `/api/global-markets` | Global markets section, brief tiles (Asia now, US last night) |
| `/api/ipos` | IPO column, KPI card, brief Today row |
| `/api/world/brief` | Market brief timeline texts |
| `/api/prism/scores` | Fundamental score pills, Strong-on-fundamentals strip, score distribution |
| results / filings / corporate actions feeds | Alerts (Results), Week ahead columns, Latest filings, Dividends Coming up and Received |

## 2. Section data rules

### 01 Your money
- Value = Σ live price × qty (shares, ETFs) + Σ latest NAV × units (funds). Today ₹ = Σ value × chg / (100 + chg). Today % = Today ₹ / (Value − Today ₹).
- Up / down counts: change > +0.004 % / < −0.004 %; funds count only under All portfolios (funds sit in separate fund books).
- Holdings = shares + funds + **held** ETFs (followed ETFs are shown in the ETFs tab as "Followed" but not counted).
- 1-year return is for all portfolios together; when one portfolio is picked show "—" and "Worked out for all portfolios".
- Biggest move today per row = holding with the largest |₹ change today|.
- Equity tab default sort: Value high → low; any header sorts; filters combine (AND). Search matches symbol, short name, company name, industry, sector.
- Mutual funds "This week" checks: SIP shows once two monthly buys of the same amount with dates exist; Manager changes from the fund feed; Slipped = Mutual Fund Score band fell this week against its category.
- Signals: "Profit grew at X of Y" = holdings that reported the Sep quarter, net profit year on year > 0 (not reported are left out of Y); "lead / lag" = 12-month price strength against the ranked peer group (between-runs and no-peer-group are left out).
- Moved most today: 2 biggest % gains + 2 biggest % falls among the picked portfolio's shares.

### 02 Alerts
- Group alerts by stock + type (one row per group, "2 alerts" note when more than one).
- Order "Biggest holding" = held value desc, then newest; "Newest" = date desc. Not held → "Following".
- Results line: "Profit ±x% · revenue ±y%" (rounded to whole %), profit coloured by sign. Industry line: "Now <state>", note = industry · rank.
- Summary: results with profit up / down; newest date; "n today".
- KPI card Alerts: "n new" (since last visit) and "n this month · n set by you" (n = alert groups, same as the section).

### 03 Week ahead
- Results due: board meetings on results for held + followed companies in the week range; sort by date, then held value. Busiest day = date with most meetings.
- Meets: analyst / investor meet schedules filed in the last 7 days. Record dates: next two weeks, with amount per share where declared. Recently passed: last 30 days.

### 04 News, results and IPOs
- Whole market / Your stocks (held + followed). IPOs: open now; sort closing today first, then subscription (×) desc. Filings newest first; "Yours" tag on held/followed.

### 05 Market brief
- Dragging / Lifting = the 3 holdings with the largest ₹ loss and the 2 with the largest ₹ gain today. Watch = a holding whose foreign listing moved notably last night (e.g. INFY ADR). Tiles: Nifty now, Asia now (region index moves), US last night (close date), FII · DII last session.

### 06 The market
- Chart: daily OHLC from history + today's live bar (O/H/L/C from the index feed). Weekly = Monday–Friday aggregation (open of first day, max high, min low, close of last day). EMA 50 / 200 on daily closes (stored closes only; today's bar does not move the average until close).
- Periods: 1M 31 days, 3M 92, 6M 183, 1Y 366, 3Y 1096, 5Y 1830, counted back from the last bar. Returns 1M/6M/1Y use the close on or before that date.
- Breadth: rising / unchanged / falling among members with a price today; size-weighted = market-value-weighted change for companies above ₹100 Cr; typical stock = median change. Sentence: falling > rising × 1.15 → "More stocks are falling than rising"; the reverse → "rising than falling"; else "close to even". Big companies: |size-weighted| < 0.15 % → "close to flat".
- Six readings (Today, Big moves, Leadership, Short term, Bigger trend, Industries) with Good / Mixed / Warning; the verdict edge colour follows the overall reading.

### 07 Sectors
- Sector move = market-value-weighted change of its companies above ₹100 Cr. Your sectors share = value of your shares in the sector / equity value. Sector Pulse states from `/api/sectors` (weekly today — see 05, D-09).

### 08 Dividends
- Received since 1 Apr = Σ (shares held before each ex-date × amount per share), before TDS. Without buy dates every dividend this year counts as if held all year (note shown). Coming up: record dates announced, "≈ ₹" = qty × amount.

### 09 / 10
- Flows: NSE provisional, ₹ crore, positive = net buying. Streak = consecutive sessions with the same sign.
- Global: each row shows its own close date; a feed older than its normal update time is greyed with its date.

### 11 Heatmap
- Tile colour steps by change: ≥ +1.5, +0.75, +0.25, +0.05, ≥ −0.05 (flat), −0.25, −0.75, −1.5, below. Tile tooltip: "SYMBOL · industry · ±x.xx% · ₹ market value Cr · you hold it".
- Grid columns: as many as fit at the minimum tile width, preferring a column count that leaves the last row full (allow one column fewer at most).

## 3. Formats
- Money: ₹ with Indian grouping; crore as "₹1,742 Cr". Percent 2 dp (1 dp for 1-year). Index levels 2 dp. True minus "−". Missing "—". Dates "15 Dec", times "10:25 IST".
- Names: short symbol (or short name for BSE-only companies), never the BSE code.
- Sorting: numbers numeric, text A–Z (locale compare), missing values last.

## 4. Choices remembered per user (preview keys, prefix `flp-`)
`pf` (portfolio), `collapsed2` (folded sections), `hidden` (hidden sections), `density`, `layout`, `theme`, `alertSort`, `extHidden` (banner), `setupHidden`. Suggested additions on live: `bScope`, `hmScope`, `hmSort`, `hmView`, `mtab` (last Your money tab).
