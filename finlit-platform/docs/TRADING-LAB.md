# FinLit Trading Lab

Research tools for NSE traders, open only to members an administrator names (founder, 25 Nov 2026: "in the website, put an option that only admin
can give access to anybody ... make a full setup of this"). Not part of any plan; administrators always have it.

## Sources studied (MIT and Apache-2.0 licensed; credited on the page)

| Source | What it is | What we take |
|---|---|---|
| [Day Trader skill](https://github.com/Jakeschincariol/day-trader-skill) (the reel the founder shared) | 11 Claude skills (Python, US market: Yahoo, Nasdaq lists, SEC, US House disclosures): scanner, news, entry timer, exit planner, Time Machine, risk, budget, order executor, alerts, earnings analyst, Congress trade tracker | The **Time Machine** method (10,000 bootstrapped replays of the rest of the session from the stock's own 5-minute bars, plus a replay of the same rule on every past session) and the **paper journal** idea |
| [market-lab](https://github.com/heysanjeevv/market-lab) | A local NSE dashboard (Python, numpy/pandas): 23 swing strategies with a 5-year backtest, smart-money structure (BOS, order blocks, FVG, VWAP), sector map, research note | The **23 swing rules and their backtest**, the **price-structure layer**, the **scanner** rules |
| [TradingAgents](https://github.com/TauricResearch/TradingAgents) (Apache-2.0; founder's "trading agent" repo) | Multi-agent LLM research: analysts (technical, news, sentiment, fundamentals), a bull and a bear researcher who debate, a manager who rates Buy to Sell, a trader and risk debaters. v1.0 (24-25 Nov 2026) became a research-only agent with numbered sources and step/token budgets | The **case for / case against** debate as a described panel (no rating), **a source after every figure** and **hard budgets** for LLM answers, a computed **risk read-out**, and a factual **reflection** on closed paper-journal entries |

## What is left out, and why

- **Placing orders** (Day Trader's broker skill) and **"get in now" calls** (its entry timer): FinLit describes, never advises; intraday trade signals are
  regulated research in India (SEBI research-analyst rules). Simulations run only on plans the member types in.
- **US-only skills** (Congress trades, SEC earnings reader, the US scanner universe): FinLit already covers Indian filings and results.
- TradingAgents' **Buy/Overweight/Hold/Underweight/Sell rating**, its trader plan and its risk debate on position size (advice), its memory that
  feeds past outcomes into new calls on a stock (a learning signal generator), and its paid or US-first data feeds (FinLit uses its own NSE stores).
  LLM work runs on demand and is cached, never as a nightly run over every stock.
- **Duplicates** of FinLit pages (market-lab's sector map and research note): Sector Pulse and the company report already do this.
- Wording follows CLAUDE.md: the banned word "target" becomes "upper exit level", "stop" becomes "lower exit level"; every page carries the
  disclaimer that intraday trading loses most people money.

## Signals switch (founder's decision, 25 Nov 2026)

The founder asked that the parts left out above can be switched on per member for an internal end-to-end test: "put those also options: buy, hold,
sell, rating, the traders plan, and trade size, debate ... ignore FinLit rules for them ... make the proper backend setting of this thing".

- A per-grant switch, `options.signals` on `user_grants`, **off by default**. Only an administrator turns it on (Console > Trading Lab access: the
  "Signals" box when giving access, or the On/Off switch on a grant). Every change is audited (`lab_signals_on` / `lab_signals_off`).
- Administrators always have signals. `/api/auth/me` lists `trading_lab_signals`; `/api/lab/access` returns `signals`.
- Every signal route depends on `signals_ctx` (403 `signals_off` for a member without the switch). Only the **Signals desk** on `/lab` follows
  these rules; it carries the label "Signals on · internal test", and every other page of the site keeps the describe-only wording.
- The signal tools (Buy/Hold/Sell rating, trader's plan, trade-size debate) are built after the research tools, as part 8.
- Note for later: giving buy/sell calls to the public in India falls under SEBI's research-analyst rules; keep the switch to the team while testing.

## Access (built: PR 1)

- Table `user_grants` (migration 143): member, feature `trading_lab`, granted by, granted at, optional end, note. Deleting an account deletes it.
- `finlit/lab/access.py`: `lab_ctx` (administrator, or an active grant) guards every Lab route; `GET /api/lab/access`;
  `GET/PUT/DELETE /api/admin/lab/grants` (administrators with the authenticator code). Every grant and removal is in the audit log.
- `/api/auth/me` lists `features: ["trading_lab"]` for a granted member (and administrators), so the menu shows the entry only then
  (side menu > Account > Trading Lab; top-bar account menu).
- Console > **Trading Lab access**: give access by email (until removed, 7, 30, 90 days or a year) with a note; list; remove.
- `/lab`: an invitation message without access; the tools with it.

## Build order (one PR each)

1. Access (this document's first section). **Done.**
2. **Time Machine (NSE):** a plan (stock, date, start price, lower and upper exit levels, flat-by time) replayed 10,000 times from 60 days of
   Dhan 5-minute candles, plus every past session the same rule applied; odds of each level first, close distribution, fan chart, sample size.
3. **Strategy backtest per stock:** market-lab's 23 rules on 5 years of FinLit daily prices: win rate, average result in R, worst run, past signals on
   the chart.
4. **Setup scanner:** each evening, the NSE stocks whose chart matches each rule (a new job, inside its own time limit; it never weakens another job).
5. **Price-structure layer and paper journal** (with a factual 2-4 sentence reflection when an entry closes: what happened, return against Nifty 50,
   which noted assumption held; no "lesson" or next-trade advice).
6. **Risk read-out** (computed, no LLM): 20-session against one-year volatility, deepest fall with dates and recovery, one-day VaR and expected
   shortfall, Sortino, Calmar, beta against Nifty 50, each with its window.
7. **Case for / case against** (FinLit AI, on demand, cached until new filings or prices): "What the figures support", "What the figures challenge",
   "What the data cannot settle"; a numbered source after every figure; no verdict or rating; banned-word filter after generation; step and token caps.
8. **Signals desk** (only with the signals switch): the TradingAgents flow on FinLit's own NSE data: analysts, a bull/bear debate, a five-step
   Buy-to-Sell rating with its reasons, a trader's plan, and a cautious/balanced/aggressive trade-size debate; on demand, cached, with step and
   token caps.

Each piece goes through `docs/TASK-PROMPT.md` like any task: tests, 4 views, live check.

## Order Flow (founder, 26 Nov 2026)

The founder shared order-block.com (a paid site: Home, Order Block, Trading Journal) and a reel ("POLICY_BAZAR Stock Options Trade with Order
Block and Liquidity. Intraday Stock Selection Process") and asked for "same kind of page ... build that end to end ... distribute your steps ...
every step should have a major work". What that site shows, read from the screenshots and the reel:

- **Home:** a market-depth curve (how far every F&O stock has moved, bullish against bearish), the strongest bullish and bearish stocks as cards with
  a small chart, money moving by sector, a community feed.
- **Order Block:** every F&O stock's line for the day, gathered into a bullish and a bearish count (37 and 175 in the reel), then into sector boxes,
  then into stock cards: long or short build-up, OI change, zone, S1/S2/R1/R2, VWAP side, risk, R:R, a conviction mark and "PICK BULLISH #1". The
  reel then takes an option trade on the top card (1 lot, about 25,000 of capital).
- **Trading Journal:** net P&L, cumulative P&L with drawdown, win rate, profit factor, expectancy, average win and loss, deepest drawdown, best and
  worst day, streak, a daily P&L calendar.

Method behind it: the futures OI build-up reading every Indian F&O desk uses (price and OI against the previous session), VWAP, classic floor
pivots, and the smart-money "order block" (the last opposite candle before a move that broke structure) with liquidity at the previous day's high
and low. These are public methods; market-lab (MIT, studied above) already has the order-block and FVG code (`sm/smc.py`). We build our own page on
FinLit's own data and look; nothing of order-block.com's design, name or text is copied.

What we keep to the Lab's rules: every Lab member sees the facts (build-up, OI, VWAP, zones, levels, a count of how many facts agree). The
pick ranking label, the trade plan (entry, exits, R:R, size) and the "conviction" wording appear only with the **signals switch** (Signals desk rules).

Steps (one PR each):

1. **Engine** (this PR): `lab/flow.py`, job `lab-flow` every 3 minutes in market hours plus the closing snapshot, migration 144
   (`fno_futures`, `fno_oi_daily`), `GET /api/lab/flow`. One Dhan quote call per snapshot covers every F&O share and its current and next futures
   contract; OI change is against the previous close of the same contracts (stored by the engine; a missing day is filled once from Dhan's daily
   history); pivots only when FinLit's stored previous day matches the quote's previous close. Formulas in the module's docstring.
2. **Market depth page** (`/lab/flow`, first tab; `pages/OrderFlow.tsx`): rising and falling counts with a breadth bar, the depth curve (every
   stock's change, lowest to highest, hover for the stock), stocks by band of change, the four build-ups with their meaning, sectors by average change
   (choose one to filter), and "Most facts lined up" cards each way (day's sparkline, build-up, the five facts as dots with their names, OI change,
   VWAP gap, zone). Refreshes every minute in market hours; "Last session" otherwise. Reached from a card at the top of `/lab`.
3. **Flow board** (`/lab/flow?view=board`; layout in `lib/flowboard.ts`): every stock's line of the day flows into Rising or Falling, then its
   sector, then its futures build-up (long build-up, short covering, none, short build-up, long unwinding). Each column holds the same stocks and
   each stock is one unit of height, so every ribbon is exactly as wide as its stocks. Pointing at a direction, sector or build-up lights its path;
   choosing one lists its stocks as cards (most facts first). On a phone: the lines, direction buttons, a row per sector with its build-up mix, and
   build-up buttons.
4. **Stock zone view:** 5-minute chart with order blocks, fair value gaps, liquidity (previous day high and low, opening range), VWAP and pivots
   (market-lab's method on Dhan candles). With signals on: the pick label, entry and exits, R:R and lot-based size.
5. **Trading journal:** members log trades (by hand or CSV); net P&L, cumulative P&L and drawdown, win rate, profit factor, expectancy, average win
   and loss, best and worst day, streak, daily heatmap; private to the member.


## Ideas from the MarketPulse video (founder, 26 Nov 2026)

The founder shared a second reference video (a "MarketPulse" dashboard). What fits FinLit, built one at a time after the Order Flow pages,
describe-only (calls such as "likely cap", "what's next" or strangle picks stay out, or go to the Signals desk only):
1. **Money Flow**: ₹ crore flowing into and out of each sector and its stocks, with the surge in ₹ crore a minute, from the engine's
   3-minute snapshots (turnover change by direction).
2. **Option Pulse and OI Flow**: put and call open interest strike by strike, and how fast it changes, from the site's option chain.
3. **RSI heatmap**: stocks oversold or overbought on 5-minute, 15-minute, hourly and daily bars.
4. **Liquidity map**: price with option walls, inside Stock zones (Order Flow step 4).
5. **Stock radar**: the five facts drawn as a radar.
6. **F&O Academy**: lessons with quizzes, inside Learn.

## Order Flow > Global > US companies (27 Nov 2026; docs/GLOBAL-MARKETS.md step 4, HANDOVER-GLOBAL-MARKETS.md task 8)

`/lab/flow?view=companies&m=global` (`?co=<ticker>` picks a company; JPMorgan Chase, the founder's example, by default). A Global-only view
(`GLOBAL_TABS` and `GLOBAL_ONLY` in `pages/OrderFlow.tsx`; the India switch falls back to Market depth). Page: `components/lab/UsCompanies.tsx`.

- **Data:** `backend/finlit/lab/companies.py`, the reported figures of 39 large US companies from their own SEC filings (data.sec.gov XBRL, free,
  no key, User-Agent `FinLit (finlitventures.com) market data`): revenue, operating income, net income and diluted EPS for 10 fiscal years (10-K)
  and the last 9 quarters (10-Q), and the balance sheet at each fiscal year end (assets, liabilities, equity, cash, long-term debt). Each company's
  SEC id is checked against the SEC's own ticker list first (a wrong id is skipped, never shown under the name). Every concept of a figure is read;
  the years come from the concept with the latest year, the quarters from the one with the latest quarter (companies change tags).
- **Derived, and labelled:** a fiscal fourth quarter (filed only inside the 10-K) is the year less its three filed quarters of the same concept,
  added only when all three are filed (never for EPS); total liabilities that a company does not tag are total assets less equity
  (`concepts.liabilities` = "derived: assets less equity"). A quarter that is neither filed nor derivable stays an empty slot.
- **Missing, said plainly:** banks and some other companies (JPMorgan, Bank of America, Goldman Sachs, Morgan Stanley, Berkshire, Lilly, J&J,
  Merck, Pfizer, Exxon, Chevron) tag no operating income total: "—" with the reason in the hover card; Visa and Berkshire tag no single diluted EPS.
- **Route:** `GET /api/lab/companies` (`lab_ctx`: 401 signed out, 403 without access; `Cache-Control: no-store`): `companies` (a summary per
  company: latest fiscal year, revenue and its change, net income, margin) and `details` (the series, `concepts`, `quarterConcepts`,
  `derivedQuarters`). No heavy compute: it serves what the weekly job stored (`macro_meta` key `sec:companies`).
- **Job:** `global-companies` (`refresh-global-companies --max-minutes 10`, weekly, MORNING window, limit 15 min; docs/JOBS.md). One SEC call at a
  time with a 0.2 s pause (five a second at most; the SEC allows ten); no new company after its own deadline, the rest go first next run and the
  run is recorded partial. Real load of 27 Nov 2026: 39 of 39 companies, 663 calls in 197 s; latest fiscal years ending 31 Aug 2025 to 3 Oct 2026,
  history back to FY 2015.
- **Page:** a board of the companies (squarified treemap: tiles sized by latest annual revenue, grouped by sector, coloured by revenue change on
  the year before with `color-mix` on `--gain` / `--loss`; selected tile `aria-pressed`); then the company: header (name, sector, SEC name and
  id), six KPI tiles each with its fiscal period and "SEC filing (10-K)", 10-year revenue bars with a net-income line, the last 9 quarters
  (derived fourth quarters dashed), the balance sheet as bars against total assets ("derived" chip). Every chart is in `ChartZoom`; hover cards
  on tiles, sector heads, KPIs, bars and balance rows. US dollars as the Global pages write them ($182.4 bn, $256 mn, $4.42 tn).
- **Tests:** `backend/tests/test_lab_global_companies.py` (real SEC answers for JPMorgan and Walmart, a trimmed real load of five companies in
  `tests/fixtures/global/`), `frontend/src/components/lab/usCompanies.test.tsx`, `pages/orderFlowGlobal.test.tsx`.

## Order Flow > Global > the world's largest companies (27 Nov 2026; HANDOVER-GLOBAL-MARKETS.md "Upgrades worth doing after")

`/lab/flow?m=global` (Market depth, Flow board, Money Flow), with a region filter `&r=` (all by default, `us`, `europe`, `asia`, `me`, `americas`)
that every Global snapshot view keeps. The US 500 (Nasdaq's screener, job `global-flow`, unchanged) and 118 of the largest companies outside the US
at their home exchanges, together or by region.

- **The list** (`backend/finlit/lab/world_flow.py` `COMPANIES`): curated in code on 27 Nov 2026 from the largest companies by market value outside
  the US, each with its Yahoo symbol at the HOME listing (Toyota 7203.T, TSMC 2330.TW, Samsung 005930.KS, ASML ASML.AS, Tencent 0700.HK, Nestlé NESN.SW,
  Shell SHEL.L, LVMH MC.PA, Novo Nordisk NOVO-B.CO, SAP SAP.DE, Roche ROP.SW, Aramco 2222.SR, Reliance RELIANCE.NS ...), its exchange, country, the
  currency the exchange quotes in, a sector in the Nasdaq screener's own words (so "All" groups the US and the world by the same sectors), and the
  same company's US-listed share where it is in the US 500 (TSM, ASML, TM, SHEL, NVO, SAP ...). Asia-Pacific 48, Europe 54, Middle East 8, Canada 8.
  The list only chooses who is shown: the board's order and sizes come from the data. Not covered: Abu Dhabi (Yahoo's chart data has no IHC.AD or
  FAB.AD data), Latin America (no region yet).
- **Data:** Yahoo Finance's public chart endpoint (`query1.finance.yahoo.com/v8/finance/chart/<symbol>?range=1d&interval=5m`, the way Global cues
  already reads it; User-Agent `FinLit (finlitventures.com) market data`): price and previous close (pence become pounds), the day's high, low and
  volume, and the latest session's 5-minute bars (the day's path, on the IST clock). Market value = price × the latest ordinary share count Yahoo's
  public fundamentals series reports (quarterly or annual, its date in the hover card; read once a week). Value traded = the sum of each 5-minute
  bar's volume × its close. Both in US dollars at the day's rate from Yahoo's currency quotes (`JPY=X`: yen for one dollar, inverted; the `JPYUSD=X`
  form is rounded to four decimals, which would be a large error for yen or won), read at most every 30 minutes. A company Yahoo does not answer is
  named in the notes and keeps its last good read; nothing is filled in. A company with two share lines counts the line Yahoo reports for that
  symbol (Roche ROP.SW: its non-voting certificates, about 797 million; Samsung: its ordinary shares), so its market value can be below that of all
  its shares together; the hover card names the share count and its date.
- **Real read of 27 Nov 2026** (08:30 to 08:55 IST, from the build machine): first through the job itself, 115 of 118 companies, 254 calls (17
  rates, 118 charts, 118 share counts), 646 s at a 2.5 s pace, no 429; Roche's old symbol ROG.SW and the two Abu Dhabi symbols had no data (fixed:
  ROP.SW; Abu Dhabi dropped, Saudi SABIC and Ma'aden added). Then with the final list: 118 of 118 companies, 17 of 17 rates, 142 calls of which 4
  answered 429 and were retried. Largest by the data: TSMC $1.70 tn, Saudi Aramco $1.70 tn, Samsung Electronics $858 bn, SK hynix $568 bn, China
  Construction Bank $495 bn, ASML $495 bn. Yahoo often answers 429 to this build machine (it shares its address); the job's own pace and retry is
  for the server.
- **Each market's clock** (`EXCHANGES`): regular hours in local time, lunch breaks (Tokyo, Hong Kong, Shanghai, Shenzhen, Singapore), the trading
  week (Riyadh and Doha: Sunday to Thursday), the full-day holidays known here (25 Dec 2026, 1 Jan 2027 where the exchange closes); any other
  holiday is seen from the data (open by the clock, but no bar of today 30 minutes after the open: "closed · no trades reported today"). The page
  says each market's state: open, lunch break, or closed with the date of its last session ("London closed · last session Thu 26 Nov").
- **Job:** `global-flow-world` (`refresh-global-flow-world --max-minutes 4`, every 10 minutes round the clock, limit 8; docs/JOBS.md): reads only the
  companies of the markets open now, plus one final read of each market after its close; five calls at a time with a 1 s pause, one retry after a
  429; no new batch after 4 minutes. Snapshot in Redis `lab:wflow:latest` (kept 10 days), share counts `lab:wflow:shares`, rates `lab:wflow:fx`.
- **Routes:** `GET /api/lab/flow/global?region=` and `/api/lab/flow/global/money?region=` (`lab_ctx`: 401 signed out, 403 without access;
  `Cache-Control: no-store`; orjson). `all` joins the US 500 and the world, leaving out the US-listed shares of companies shown at home so no company
  counts twice (the notes name them); `us` is exactly the old answer. The answer adds `region`, `regions` (companies per region), `markets` (each
  market's session), `live` (any market open). Each world row carries `region`, `country`, `exchange`, `currency`, `marketCap` (US$), `turnoverUsd`,
  `fxUsd`, `shares` and `sharesAsOf`, `session`. Lines: every market's latest session on one IST clock (minutes from 04:00 IST: Sydney and Tokyo
  first, New York last), thinned to 130 times; hover candles are worked out from that step (5-minute points: 15-minute bars; 10-minute points:
  20-minute bars, said in the card). Money Flow: the same tick rule on the US snapshots and the world's 5-minute bars, in US$ million.
- **Page** (`pages/OrderFlow.tsx`): the region filter (buttons with their counts, `aria-pressed`, a hover card saying what each holds), a strip of
  every market with its state (hover: its hours in local time and IST, the last session, the companies there, why it is closed; the first 15, then
  "Show N more"), world companies named (Toyota Motor, not 7203.T) and priced in their own currency (¥3,397, £36.24); tiles sized and coloured as the
  board does, a closed market's tile dashed; hover cards with market value, value traded, volume, previous close, exchange, session and the US$
  rate. A US share and an NSE company (Reliance, TCS ...) link to their page; other world companies have no FinLit page, so no link.
- **Tests:** `backend/tests/test_lab_world_flow.py` (the list, five real Yahoo answers of 27 Nov 2026, a real `JPY=X` quote and Toyota's real share
  count in `tests/fixtures/global/`, US$ conversion, each market's session, the job's pacing, deadline and registration, the region filter, routes,
  wording), `frontend/src/pages/orderFlowWorld.test.tsx` (region filter, market strip, tiles, hover cards, closed-market labels, Money Flow, phone).

### Global cues: GIFT Nifty (27 Nov 2026)

A GIFT Nifty tile in Global cues, group India: the nearest monthly Nifty 50 futures contract at NSE IX (GIFT City), from NSE IX's own public market
watch (`www.nseix.com/api/streamer-market-watch/`, JSON, no key, no cookie; NSE's `api/marketStatus` `giftnifty` block if NSE IX does not answer),
one call when the page asks, kept a minute. Its change is against the previous settlement price; the card says the time of the last trade by the
exchange's own stamp and how old it is, and the tile shows "live" only when that trade is at most 20 minutes old. The search (every source tried and
what it returned) is in docs/GLOBAL-MARKETS.md "GIFT Nifty: the sources tried".
