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
   Dhan 5-minute candles, plus every past session the same rule applied; how often each level came first, close distribution, fan chart, sample
   size. **Built 26 Nov 2026** (section "Time Machine" below).
3. **Strategy backtest per stock:** market-lab's 23 rules on FinLit's stored daily prices (as many years as are stored, said on the page): win
   rate, average result in R, worst run, past triggers on the chart. **Built** (see "Strategy backtest" below).
4. **Setup scanner:** each evening, the NSE stocks whose chart matches each rule (a new job, inside its own time limit; it never weakens another job). **Built** (see "Setup scanner" below).
5. **Price-structure layer and paper journal** (with a factual 2-4 sentence reflection when an entry closes: what happened, return against Nifty 50,
   which noted assumption held; no "lesson" or next-trade advice).
6. **Risk read-out** (computed, no LLM): 20-session against one-year volatility, deepest fall with dates and recovery, one-day VaR and expected
   shortfall, Sortino, Calmar, beta against Nifty 50, each with its window. **Built** (Order Flow tab "Risk read-out"; section below).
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

1. **Engine** (this PR): `lab/flow.py`, job `lab-flow` every 3 minutes in market hours plus the closing snapshot, migration 144 (task #951, 27 Dec 2026: it starts only on trading days, retries included, `SESSION_DAYS` in `jobs/registry.py`; a day without a session has no new snapshot to take; Dhan's market feed was down over the 25-27 Dec holiday weekend, and the 25 Dec closing snapshot's retries took the run-alone turn all weekend)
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


### Stock zones (built 26 Nov 2026)

Tab `/lab/flow?view=zones`, route `GET /api/lab/zones/{symbol}` (Lab members only; `backend/finlit/lab/zones.py`). It reads the stock's 5-minute
candles of the last five sessions through `intraday.load(..., "5D")`, so it shares the stock page's Redis copy, Dhan pacing and daily cap: no new
Dhan calls for a stock someone already looked at in the last minute. The chart shows the latest two sessions. Every area is a fixed rule:

* Order block: the last candle against the move when, within three candles, price closes beyond it by at least twice the average range of the 20
  candles up to it. Untested, tested (price came back into it) or broken (a close through its far side).
* Fair-value gap: three candles where the third's low is above the first's high (or its high below the first's low), at least 0.1% wide. Open,
  part filled or filled.
* Previous day high, low and close; opening range (first 15 minutes); VWAP; floor pivots.

Describe-only: the tab says where prices traded and whether price came back, never what to do.

### Strategy backtest (built 27 Nov 2026)

Tab `/lab/flow?view=backtest`, route `GET /api/lab/backtest/{symbol}?exit=<exit>` (Lab members only, `lab_ctx`; 60 answers per member in 10
minutes; `Cache-Control: no-store`; 400 for a bad symbol or exit, 404 when no daily prices are stored or fewer than 400 sessions). Code:
`backend/finlit/lab/backtest.py` (pure numpy/pandas functions, loaded only when a backtest runs), `frontend/src/components/lab/StrategyBacktest.tsx`,
`frontend/src/lib/backtest.ts`, `frontend/src/styles/backtest.css`. Tests: `backend/tests/test_lab_backtest.py`,
`frontend/src/components/lab/strategyBacktest.test.tsx`.

* **Attribution.** The 23 rules, their indicators, the seven exits, the trade loop and the delivery cost model are re-implemented from
  [market-lab](https://github.com/heysanjeevv/market-lab) (MIT, (c) 2026 Market Lab contributors), `lab/swing.py` and `lab/features.py` at
  commit `ba3f771` (3 Nov 2026). The module's docstring lists each rule's source function (`s_breakout20` ... `s_rs_leader`). Three names were
  reworded for FinLit's wording rules (the two "dip-..." rules became "... dip under 10 EMA", and the engulfing rule became "Rising engulfing
  candle at 20 EMA"); the logic is unchanged. The page calls the moment a rule's conditions are met its "trigger".
* **Data.** The longest daily series FinLit stores: the report's price series in `snapshots` (section `price`, about six years, the main data
  provider's daily quotes) joined at the first exchange candle to `daily_candles` (Dhan, NSE first, about three years), the older part scaled to
  meet the candles (`candles.merge`, the same join the report uses). `price_daily` (500 days) and `price_history_long` (weekly closes) are shorter
  or not daily. Provider volumes (about a fifteenth of NSE's) are dropped before the first candle, so the four volume rules (52-week high + volume,
  pocket pivot, gap and go, VCP) are tested only on exchange volumes, from 50 sessions after the first candle. Nifty 50 closes for rule 23 come
  from the shared index copy (`/api/indices/NIF50/history`, Redis, refreshed at most every six hours). No Dhan call is made. The page states the
  real span in the form "<years> years of daily prices, <first day> – <last day> (<sessions> sessions)"; never "5 years" when fewer are stored.
* **Method.** Trigger at a session's close from bars up to that session only; entry at the next session's open; the lower exit level is fixed at
  the trigger; R = entry minus that level; each session the lower exit level is checked first (an open under it fills at the open), then the
  upper exit level (2R / 3R exits), then the exit rule. One trade at a time per rule; the first 260 sessions warm the indicators up; trades with a
  risk above 25% of the entry, or near a one-day move above 35% (a split or a bad print), are skipped. A trade still running at the last bar is
  left out of the figures (market-lab's backtest counts it at the last close; we do not, so no open position is shown).
* **Exits** (one for all rules at a time, chosen on the page; default market-lab's chart default, the 3-ATR trail): trailing 3 ATR (and to the entry
  once 1R up, at most 120 sessions), close under 20 EMA (120), 2R or 20 sessions, 3R or 40 sessions, 5 sessions, 10 sessions, close above the 5-day
  SMA (the three mean-reversion rules only, 10).
* **Costs** (market-lab's `cost_frac`, delivery/CNC, on Rs 1 lakh): 0.1686% when a trade opens (STT 0.1%, stamp duty 0.015%, exchange 0.00297%,
  SEBI 0.0001%, GST on those charges, slippage 0.05%) and 0.1724% when it closes (STT 0.1%, exchange, SEBI, DP about Rs 15.93, GST, slippage
  0.05%); 0.341% round trip; no brokerage. Net by default; a switch shows gross.
* **Figures per rule:** trades (with "fewer than 30 trades" plainly flagged), win rate (result above 0 R), average, median and total R,
  longest losing run (count and dates), deepest drawdown of the running total of R (size and dates), every closed trade (trigger, entry, exit,
  prices, lower and upper exit levels, how it ended). All 23 rules are always listed, in market-lab's order by default; any column can be sorted. On a phone each rule is a card (the first 15, then "Show 8 more"; the chosen rule stays in view); a stock's
  past triggers show 15, then "Show N more". A result that reads 0.00 R carries no sign or colour and is drawn hollow on both charts.
* **Speed and cache.** About 45 ms of compute per stock for all rules and exits (measured on a 1,500-bar series in this container; the first run
  in a process adds about 0.2 s to load pandas). Answers are cached in Redis per (stock, last bar, Nifty's last day, method version) for 24 hours;
  the compute runs in a worker thread behind a process-wide semaphore of 1.
* **Wording.** "Past results of fixed rules on past prices; not a forecast or a recommendation." No rule is called good or bad, nothing is ranked
  by result, and the page never says what to do.
### RSI heatmap (built 26 Nov 2026)

Tab `/lab/flow?view=rsi`, route `GET /api/lab/rsi` (Lab members only, `no-store`; `backend/finlit/lab/rsi.py`). RSI(14) by Wilder's method
(`analytics.indicators.rsi`, the same code as the company report's technicals) for every F&O stock on four timeframes:

* 5 minutes: Dhan's 5-minute candles. Only the closes are kept, in Redis `lab:rsi:c5:{SYMBOL}` (about 30 calendar days, TTL 3 days).
* 15 minutes and 1 hour: grouped from those candles from 09:15 IST, a bar's close being its last 5-minute close. Hourly bars are 09:15, 10:15 ...
  14:15 and a short last bar 15:15 to 15:30.
* 1 day: FinLit's daily closes (`price_daily`), with today's latest price as today's close until today's daily row is stored (never twice). No Dhan call.

A value is shown from 50 bars; with fewer it is null with the reason. Bands are names only: 30 or less "oversold band", above 30 and below 40
"weak", 40 to 60 "middle", above 60 and below 70 "strong", 70 or more "overbought band". The page says "RSI is a fixed formula on past closes; it is
not a forecast." The grid (`lab:rsi:latest`, TTL 7 days) holds per stock the four values, the value one bar before, the band, the bar count, whether
the latest bar is still forming and the bar times; per sector the average of each timeframe; per timeframe the count of stocks in each band. The
route adds `asOf` and `stale` (older than 30 minutes in market hours, or 80 hours outside them).

The page: under the heading, when the grid was worked out, the number of stocks and the sources (5-minute bars from Dhan, daily closes
from FinLit); band-count bars per timeframe (choosing a part filters the list to it), then the stocks by sector (each sector closes and opens, with its
average row), cells 5m | 15m | 1h | 1D coloured by band; sort by name or by a timeframe's value, band, sector and search filters; a hover card on every
cell (name, sector, price, the four values and bands, the value before and the change, the bar times, "includes the bar still forming"). On a
phone (560px or less): a timeframe chooser and compact tiles, no sideways scroll. "How it is worked out" gives the formula.

Job `lab-rsi` (`refresh-lab-rsi --max-minutes 6`, limit 9 minutes): every 15 minutes in market hours plus a closing pass at 15:45 on weekdays, only
when Dhan is set up. The first fill of a stock asks 30 calendar days of 5-minute candles in one call; later runs ask only from the last stored bar
and merge (no duplicates, trimmed to 30 days); a stock whose stored candles already end with the session's last bar, fetched after the close, is not
asked again before the next session opens. Stocks fetched longest ago go first. Every call takes a slot of the shared Dhan Data API pacer
(`intraday.slot(..., share=True)`: a second's slot only when no other call used that second, so the job makes at most one call a second and
visitors keep the rest of the allowance) and counts against the 90,000-a-day cap. At its deadline the run stops starting calls and builds the grid
from what is stored; stocks not reached keep their candles and go first next run. Budget: about 27 runs a weekday × 210 stocks ≈ 5,700 calls a
day, about 6% of the cap. To check live: the 60-minute grouping is ours (from 5-minute bars), so it does not depend on how Dhan aligns its own
60-minute candles; compare a stock's hourly value with a charting site that anchors hourly bars at 09:15.
### Stock radar (built 26 Nov 2026)

Tab `/lab/flow?view=radar` (`components/lab/StockRadar.tsx`, formulas in `lib/radar.ts`). It reads the same snapshot as the Flow board
(`GET /api/lab/flow`): no new route and no backend change. One stock's five facts are drawn as a radar with five axes; each axis is a 0 to 1
strength measured from the number behind the fact, along the stock's own move, and the dashed ring at 0.5 is where the fact begins (outside it the
fact is met). The ✓ / ✕ / ? on each label is the engine's own fact (`agreement.facts`); a number that is not known leaves its axis blank with the
reason from the engine's `notes`, never drawn as zero.

* New positions: 0.5 + OI change % ÷ 10 (OI −5% at the centre, no change on the ring, +5% at the rim).
* VWAP side: 0.5 + (direction × gap from VWAP %) ÷ 2 (1% on the other side at the centre, 1% on the move's side at the rim).
* Beyond R1 / S1: straight lines through the pivots; for a rise S1 = 0, P = 0.25, R1 = 0.5, R2 = 1 (mirrored for a fall: R1, P, S1, S2).
* OI change 5%+: |OI change %| ÷ 10 (5% on the ring, 10% or more at the rim).
* Range end: the price's place in the day's range, low to high for a rise (high to low for a fall); 0 to 0.75 maps to 0 to 0.5, 0.75 to 1 maps to 0.5 to 1.

A stock is chosen by search or by chips (the three stocks with the most facts each way); up to two more can be laid over it (each a different
colour, dash and marker). Pointing at an axis shows each stock's fact, its number and its strength. Below, small radars show the four stocks with
the most facts lined up each way (choosing one shows it). Describe-only: it says where each stock stands against the five facts, never what to do.
### Time Machine (built 26 Nov 2026)
Tab `/lab/flow?view=timemachine`, route `POST /api/lab/timemachine` (Lab members only, `no-store`; `backend/finlit/lab/timemachine.py`), on the
5-minute candles stored by the job `lab-candles` (`backend/finlit/lab/candles5m.py`, table `candles_5m`, migration 156).
* **The plan:** an F&O stock, a date D (a weekday, at most 7 days ahead, with at least 20 full stored sessions before it), a start time t0 (09:15 when
  left out, on a 5-minute bar), a start price P, a lower level L and an upper level U (each 0.1% to 20% from P; all three rounded to the 0.05 price
  step) and a flat-by time F (a multiple of 5 minutes, at least t0 + 5, at most 15:30). A fault answers 422 `{"status": "invalid", "field", "detail"}`;
  the page checks the same rules as you type. A symbol outside the F&O list answers 404 `not_listed`.
* **The sample:** the latest 60 stored sessions strictly before D with at least 70 of their 75 bars (a missing bar is drawn flat at the close before
  it). Nothing on or after D is read, so later candles never change a past plan. A session that opened more than 25% from the close before it (a split,
  bonus or other corporate action) is left out and counted. Fewer than 20: `no_history` with the count ("The 60-session store fills after the close
  each weekday").
* **10,000 replays** (stratified block bootstrap by time of day): each bar's move is r = ln(close / previous close), h = ln(high / previous close),
  l = ln(low / previous close) (a session's first bar from its own open). A replay walks the slots from t0 to F in blocks of 6 bars (30 minutes), each
  block copied from one past session picked at random at the same slots; the close path is P · e^(cumulative r), a bar's high and low the close before
  it times e^h and e^l. First touch: the first bar with high ≥ U or low ≤ L; both in the same bar is "Both in one bar (order unknown)"; neither by F is
  "Neither by F". Out: the count of each of 10,000, the price at F as a 40-bin histogram (the path continues after a touch), the 5th, 25th, 50th, 75th
  and 95th percentile after each bar (the fan), and the median bars to the first touch.
* **Every past session:** the same rule on each session of the sample, from that session's open at t0 with the levels at the same % gaps: date,
  outcome, touch time, % change at F, and the totals ("Upper first on 14 of 58 past sessions").
* **Seeded and cached:** seed = int(sha256(rounded plan + method version + time of the last bar used)[:16], 16) for numpy's `default_rng`; the same
  plan on the same candles always gives the same answer (the seed is shown). The answer is kept in Redis `lab:tm:{hash}` for 24 hours. Work runs in a
  thread behind one semaphore per process (a wait over 5 s answers 429 with Retry-After); numpy is imported only when a replay runs (10,000 replays of
  75 bars take about 50 ms here; the test allows 300). New replays are limited to 6 a minute and 30 an hour per member (the site's Redis limiter); a
  cached plan is not counted.
* **The page:** the form (stock, date, start time, start price, lower, upper, flat-by), the outcome bar ("Upper level first in 3,412 of 10,000
  replays"), the fan chart (5-95 and 25-75 bands, the median, dashed lines at L, U and P, a time axis), the histogram of the price at F, and the
  past-session table (cards on a phone); a hover card on every band, bar and row; the sample line ("58 sessions, 12 Aug–25 Nov 2026; 10,000 replays;
  seed …"), "How it is worked out", and "Describes how the stock moved in the past; not a forecast or a recommendation."
Job `lab-candles` (`refresh-lab-candles --max-minutes 6`, limit 10 minutes): weekdays from 15:55 IST and again from 19:30 for the shares the first run
did not reach, only when Dhan is set up. The shares with the fewest stored sessions go first, then the oldest last bar. A first fill is one call of 89
calendar days (Dhan answers at most 90 per call); later runs ask from the last stored bar; a share that already has the latest session's 15:25 bar is
not asked. Every call takes a slot of the shared pacer (`intraday.slot(..., share=True)`): "budget" stops the run, "busy" skips the share (first next
run). Bars are written with `INSERT ... ON CONFLICT DO UPDATE`. With TimescaleDB, `candles_5m` is a hypertable (7-day chunks, compressed after 7 days
by share, dropped after 100 days); on plain PostgreSQL the job deletes rows older than 100 days. Budget: about 210 calls for the first fill, then about
210 a weekday, at most one a second. To check live: after the first weekday run, `SELECT count(DISTINCT security_id), min(at), max(at) FROM candles_5m`
shows about 210 shares and 89 days; on the server, `SELECT * FROM timescaledb_information.jobs WHERE hypertable_name = 'candles_5m'` lists the
compression and retention policies.

### Trading journal (built 26 Nov 2026)

Tab `/lab/flow?view=journal`, routes `/api/lab/journal` (GET list and stats, POST add, PUT/DELETE one, POST `/import` CSV), Lab members only, every
query filtered by the member's own id (`backend/finlit/lab/journal.py`, table `lab_journal`, migration 145; deleting an account deletes its trades).
Up to 5,000 trades a member, 2,000 rows per CSV; a bad CSV line is listed with its reason and never stops the rest. P&L of a closed trade:
(exit − entry) × qty for a long, (entry − exit) × qty for a short, less fees. Stats over closed trades in exit order: net P&L, win rate, profit
factor, expectancy, average and largest win and loss, deepest drawdown from the running peak, best and worst day (exit date, Indian time), runs,
P&L by the member's own setup tag, the cumulative P&L curve and a daily P&L calendar. A record of the member's own trades: it suggests none.

### Journal reflection (built 26 Nov 2026)

Build order item 5's reflection. Every closed trade (exit price and exit time) in `GET /api/lab/journal` carries `reflection`: three plain
sentences worked out on read by `reflection(trade, nifty)` in `backend/finlit/lab/journal.py`. No model, no provider call, nothing stored (so no
migration); PUT and POST answer with the trade's reflection too. Open trades have `reflection: null`.

1. **What happened:** side, symbol, quantity, entry and exit price, time held ("45 minutes", "1 hour 30 minutes", "2 days 4 hours"), the net
   gain or loss in ₹ after the fees entered (or "with no fees entered"), and the return on the position: net P&L ÷ (entry price × quantity).
2. **Nifty 50 over the same period**, from the Nifty 50 daily closes in `flows_index` (code `NIF50`; the flows job's `nifty` step keeps five
   years and adds each session after the close; read with one query per request covering every closed trade). The window is the last close at
   or before the entry to the first close at or after the exit (a day's close counts from 15:30 Indian time), and the sentence names both
   dates. A long is set against the index's move; a short against the index's move with its sign turned (a short gains when prices fall), in
   percentage points above or below. When either close is not stored within a week of the trade (for example the exit was today and the flows
   job has not added today's close yet), it says "Nifty 50 data for that window is not stored". A trade opened and closed on the same day says
   the same, with the reason: the site keeps Nifty 50's daily closes, not its prices inside a session (the 5-minute store, `intraday.py`, holds
   stocks only), so a day's close-to-close move is never passed off as the trade's window.
3. **The noted level:** only a simple, explicit case is read: a number written after "expected", "expecting", "target", "tgt", "aim" or
   "looking for" in the setup or notes (at most 40 characters of words between, no percentage, not after "stop" or "SL", and between half and
   twice the entry price). The direction is the one written ("above", "below", ...) or else the trade's side (long: above, short: below). The
   sentence says whether the exit price reached it, and that prices between entry and exit are not checked. Two different levels: "no single
   noted level is checked". Nothing written: "No assumption was noted to check." Nothing else is inferred from the text.

Describe-only: a test runs every combination (long and short, win, loss and flat, fees, intraday, multi-day, Nifty missing, each kind of note)
through a banned-word guard (lesson, should, next time, better, mistake, good, bad, best, buy, sell, hold, target, will, likely, forecast,
expect ...). Page: a "Reflection" expander (`aria-expanded`) under each closed trade's row, the reflection in the row's hover card (`.oflow-pop`),
and a "Reflections" list of the five latest closed trades above the table.
### Risk read-out (built 27 Nov 2026; Build order item 6)

Tab `/lab/flow?view=risk`, route `GET /api/lab/risk/{symbol}` (Lab members only, `lab_ctx`; `Cache-Control: no-store`; at most 40 a minute per
member; one Redis copy per stock for 30 minutes; worked out in a worker thread, two at a time; `backend/finlit/lab/risk.py`, formulas in its
docstring). Computed, no LLM and no Dhan call: it reads only stored daily closes.

* **Data.** The stock: `daily_candles` (exchange daily candles through Dhan, NSE first; about 1,150 days, refreshed every evening and from the
  exchanges' end-of-day files) or `price_daily` (500 days). The store whose newest day is within a week of the newer one and that holds more
  closes is used, so normally `daily_candles`; the answer names it with its first and last day and count. The Nifty 50: `flows_index`, code
  `NIF50` (the flows job's five years of closes). Any stock with stored closes works; the picker lists the F&O stocks and takes any typed symbol.
* **Figures** (one year = 252 sessions, three years = 756; "Stored history" when fewer than 756 are stored; each figure shows its window, its
  count of daily returns and a one-line explanation; a 1- or 3-year figure from fewer than 200 returns is marked "Short"):
  volatility over the last 20 and 252 sessions (sample deviation of daily log returns × √252) and their ratio; the deepest fall over 1 year and over
  3 years with the high, the low and the day back at the high, or "not recovered yet" with the sessions and days since the high; one-day historical
  VaR and expected shortfall at 95% and 99% from the last 252 simple returns (k = n × 5% or 1%, rounded up: the k-th worst loss and the average of
  the k worst), in % and in rupees per ₹1 lakh held; Sortino (MAR 0, downside deviation) and Calmar (compounded yearly return ÷ deepest fall) over
  1 and 3 years; beta and correlation with the Nifty 50 on the days both have a close in the stock's 1-year window (the aligned days and the days
  only one side has are counted, never filled in). The same figures for the Nifty 50 sit beside each one as the reference.
* **Charts** (each in `ChartZoom`, each with hover cards): the fall below the running closing high ("underwater") with the deepest fall marked,
  the 20-session volatility of each day of the last year against the 1-year level, the last year's one-day returns as a histogram with the VaR and
  expected-shortfall lines, and each day's stock return against the Nifty 50's with the fitted line (its slope is the beta).
* **Honest numbers.** A one-day move of 30% or more is named with its day (a split or bonus the stored prices may not adjust for would overstate
  the swings); prices are never changed. A Nifty 50 that ends earlier than the stock is said. The page says: "Measures of how the stock moved in
  the past; not a forecast or a recommendation."

### Setup scanner (built 27 Nov 2026)

Tab `/lab/flow?view=scanner` (after Strategy backtest), route `GET /api/lab/scanner` (Lab members only, `lab_ctx`; `Cache-Control: no-store`; a
Redis read, no compute). Job `lab-scanner`, worker command `refresh-lab-scanner --max-minutes 12`. Code: `backend/finlit/lab/scanner.py`,
`frontend/src/components/lab/SetupScanner.tsx`, `frontend/src/lib/scanner.ts`, `frontend/src/styles/scanner.css`. Tests:
`backend/tests/test_lab_scanner.py`, `frontend/src/components/lab/setupScanner.test.tsx`.

* **What it lists.** Per rule (all 23, in their list order, 0 shown as 0), the NSE stocks whose latest daily bar matches the rule's conditions:
  the rule's trigger fires on that bar. Rows go in rule order, then by symbol; nothing is ranked by a result. "Stocks whose latest daily bar matches
  each fixed rule's conditions; not a recommendation."
* **Reuse.** The rules, the indicators and the data join are the Strategy backtest's own functions (`backtest.features`, each rule's trigger function, `join`; no
  rule logic is copied). Each match carries the rule's lower exit level and its distance under the close, volume against the 50-session average
  (`vavg`), sector, the last 40 closes, and **that rule's past results on that stock** (`backtest.trades` + `stats` with the backtest's default
  exit, trailing 3 ATR, net of the 0.341% round trip): the same trades, win rate and average R the backtest tab shows for that stock (checked
  in a test, and by hand for one stock: 10 trades, 30.0%, +0.856 R in both). Fewer than 30 trades is said plainly. A flag says when the backtest
  would skip a trade from this trigger (lower exit level more than 25% away, a one-day move above 35% in the last six sessions, no usable level).
* **Universe (decided and measured, 27 Nov 2026).** Every stock whose newest stored candle (`daily_candles`) is an NSE candle, F&O stocks
  (`dhan_instruments.fno`) first, then the rest. A scan of 2,300 stocks (NSE's equity list size; 1,500 sessions for half, 760 for the rest)
  took 26 s with a peak of 229 MB in the worker process, one core, so the whole NSE list is scanned, far inside the 12-minute deadline.
  Skipped and counted on the page: fewer than 400 sessions (the backtest's minimum), no candle on the latest session (suspended or not loaded),
  no stored prices, a read failure. No Dhan or paid call: stored candles, the report's price series, and the shared Nifty 50 copy in Redis
  (`idx:px:NIF50`, rule 23; when it cannot be read, rule 23 says it was not checked).
* **Batches and memory.** 100 stocks per batch (two queries: the report series and the candles), checked in a worker thread; only the matches
  are kept. numpy and pandas load only inside the functions that compute (a test checks the web process never imports them for this module).
* **Deadline.** No new batch after `--max-minutes 12` (limit 16, the time-limit contract's 3-minute gap). A run that reaches it stores what it
  checked with "Stopped early after N of M stocks ..." on the page, exits partial (degraded, retried), and the stocks not reached are never
  counted as "new today" the next session.
* **New today.** The matches of the last 20 sessions are kept in Redis (`lab:scan:history`); a match is "New today" when the stock did not
  match the same rule on the previous stored session, "Also yesterday" (with the run of sessions) when it did, and "—" when no earlier session
  is stored. The latest scan is `lab:scan:latest` (45 days).
* **Schedule.** Weekdays, bulk lane (one at a time with the heavier bulk jobs), priority 12 right after `price-sections`; AFTER_CLOSE from 19:40
  IST (NSE's end-of-day file is in `daily_candles` from about 17:00 via `eod-candles`), never while `eod-candles` or `candles` is running or due
  (prerequisites); MORNING as a catch-up; and a probe (`lab-scanner`, at least 60 min apart) that runs it again when a newer session reaches the
  candle store (Dhan's candles that come late). SLA `session`, 14 h.
* **Page.** A summary of matches per rule (bars, the share new today in green; choosing a rule filters), filters (rule, sector, New today, F&O
  only), a table on wide screens and cards on a phone, 15 rows then "Show N more", hover cards on every bar and row, and each stock opens the
  Strategy backtest for that rule (`/lab/flow?view=backtest&symbol=…&rule=…`; the backtest tab now reads those two parameters).

## Ideas from the MarketPulse video (founder, 26 Nov 2026)

The founder shared a second reference video (a "MarketPulse" dashboard). What fits FinLit, built one at a time after the Order Flow pages,
describe-only (calls such as "likely cap", "what's next" or strangle picks stay out, or go to the Signals desk only):
1. **Money Flow**: ₹ crore flowing into and out of each sector and its stocks, with the surge in ₹ crore a minute, from the engine's
   3-minute snapshots (turnover change by direction).
2. **Option Pulse and OI Flow**: put and call open interest strike by strike, and how fast it changes, from the site's option chain.
3. **RSI heatmap**: stocks oversold or overbought on 5-minute, 15-minute, hourly and daily bars.
4. **Liquidity map**: price with option walls, inside Stock zones (Order Flow step 4).
5. **Stock radar**: the five facts drawn as a radar (built 26 Nov 2026: "Stock radar" above).
6. **F&O Academy**: lessons with quizzes, inside Learn.

## Liquidity map (built: inside Stock zones, MarketPulse idea 4)

An F&O stock's **option walls** are drawn on its Stock zones chart. A wall is simply a strike where open interest is concentrated: the three strikes with the most put OI, and the three with the most call OI, in the stock's nearest unexpired expiry.

- **Data:** `GET /api/lab/zones/{symbol}/walls` (`backend/finlit/lab/walls.py`, Lab members only). It reads the site's own option chain through `options.cached` with key `oc:chain:<symbol>:<expiry>`, so it shares Option Pulse's cache and Dhan pacing. It adds no new Dhan caller and no job.
  - Each wall carries its OI, today's change in that OI, and its distance from the last price. The PCR (OI) of the expiry is shown too.
  - Answers: busy gives 503 with Retry-After; Dhan down gives 502; a stock without options gives 404 `not_fno`. In every one of these cases the zones still show.
- **Chart:**
  - A wall inside the drawn price range is a dashed line: green for put walls, red for call walls.
  - Its label sits above the candles, so it can always be hovered; the line itself stays behind them.
  - Every wall, near or far, is listed in the side panel's "Option walls".
  - The "Option walls" button switches them off.
- **Wording:** the hover card says where open positions sit, "not a level the price is bound to respect". There is no support or resistance language, and no advice.
## OI Flow (built after the Trading journal)

Inside Option Pulse, for the five indices (NIFTY, BANKNIFTY, FINNIFTY, MIDCPNIFTY, SENSEX): how fast call and put open interest changes by strike.
- Job `lab-oi-flow` (every 3 minutes in market hours; `refresh-lab-oi-flow`): for each index the nearest unexpired expiry's chain through the
  site's own cached fetch (`options.cached`, key `oc:chain:<u>:<expiry>`), so a copy younger than 45 s costs no Dhan call and a new one is
  asked in the site-wide chain turn (one request in 3.1 s for the whole site). An index whose turn is more than 15 s away is skipped until the
  next run; nothing waits. Each snapshot keeps call and put OI of the 20 strikes either side of ATM in Redis (`lab:oi:series:<u>:<day>`, 4 days).
- `GET /api/lab/oiflow/{u}` (Lab members): OI change over 15 minutes and 1 hour (against the latest snapshot at least that long ago; the real gap
  is shown) and today (against the previous close), the largest additions and closures each side, and the strike-by-time heat map of the change
  between consecutive snapshots. Every figure is a plain difference of stored OI; nothing is estimated and nothing tells anyone what to do.

## Global cues (`/lab/flow?view=global`; `backend/finlit/lab/global_cues.py`)

What moved outside India that Indian markets react to (plan and step list in docs/GLOBAL-MARKETS.md). Live parts are read when the page asks:
the international ETFs on NSE and India VIX (one shared Dhan quote call, kept a minute) and world indices, US futures, the US VIX and metals
(Yahoo's chart endpoint, kept five minutes). USD/INR is the FBIL rate the macro job stores. The daily series below are loaded by the job.

**Daily series: each from its official publisher (since 28 Nov 2026).** All free and key-less; checked from a cloud machine on 28 Nov 2026.

| Series (stored as) | Publisher and file | Terms |
|---|---|---|
| US 10-year and 2-year yields (`glob.dgs10`, `glob.dgs2`) | Federal Reserve Board H.15 (since 3 Dec 2026), Data Download Program preformatted package "Treasury Constant Maturities" (id `bf17364827e38702b42a58cf8eaa3f78`, daily, business days; columns `RIFLGFCY10_N.B` and `RIFLGFCY02_N.B`). Only when the Board does not give them: the US Treasury's own par yield curve, one CSV a year (`home.treasury.gov/.../daily-treasury-rate-archives/par-yield-curve-rates-<year>.csv`) | Board website: public domain unless noted, cite the Board; the Treasury's file: US government work, public domain |
| Effective Fed funds rate (`glob.dff`) | New York Fed markets API (`markets.newyorkfed.org/api/rates/unsecured/effr/search.json`), one rate a business day | NY Fed Terms of Use: use, copy and share allowed; its reference-rate notice must be shown with the data (the tile's hover card and the "How it is worked out" text carry it) |
| Broad dollar index, EUR, JPY, CNY (`glob.dtwexbgs`, `glob.dexuseu`, `glob.dexjpus`, `glob.dexchus`) | Federal Reserve Board H.10, Data Download Program preformatted packages "Daily Indexes" and "Daily rates" (CSV); weekly release, Mondays | Board website: public domain unless noted, cite the Board |
| WTI and Brent spot (`glob.dcoilwtico`, `glob.dcoilbrenteu`) | U.S. EIA daily history pages (`eia.gov/dnav/pet/hist/RWTCd.htm`, `RBRTEd.htm`; the XLS needs a library the site does not have, the HTML table parses cleanly) | public domain; EIA asks for the publication date in the credit, so the source reads "U.S. EIA, release of 25 Nov 2026" |

- **The yields since 3 Dec 2026 (H.15 first).** The live run of 3 Dec 2026 13:00 UTC saved 7 of 9 series: the Treasury's yield curve CSV
  (`daily-treasury-rates.csv/<year>/all?type=daily_treasury_yield_curve`) and its XML feed (`pages/xml?data=daily_treasury_yield_curve`)
  both answer HTTP 404, its TextView page now fills its table with JavaScript (no rows in the HTML), and FRED still does not answer. The
  yields now come from the Board's H.15 through the same Data Download path as H.10 (`frb_url` takes the release from `FRB_PACKAGES`), and
  the tile reads "Federal Reserve Board (H.15)". FRED's DGS10 and DGS2 are themselves copies of these H.15 series (Treasury constant
  maturities, the Treasury's par yields), so the stored history carries on unchanged. The TextView page reads one public CSV a year
  (listed in its manifest, `home.treasury.gov/api/rates/manifest.json`) with the same columns as the old download; the job asks for it only
  when the Board did not give the yields (2 Yr and 10 Yr matched H.15 on all 296 days both files had, checked 3 Dec 2026), then FRED last.
  H.15 is published each US business day in the afternoon (New York time) for the business day before, so its latest yield is one US
  business day older than the Treasury's own same-day file.
- **FRED is only the last fallback**, per series, when no publisher gave it. The stored keys stay `glob.<FRED id>` so the history and the page
  carry on whichever source answered. Each tile names the source of its latest download (stored in `macro_meta` "glob.sources"); a series
  stored before this change and not refreshed since is named as FRED's copy ("Federal Reserve (H.10) via FRED").
- **Why (28 Nov 2026):** the owner's notices showed "FinLit job failing: global-cues". FRED stopped answering (from a cloud machine: HTTP/2
  reset, then no answer within 30 s even for its home page) while the Treasury and the New York Fed answered in about 0.6 s. The old job asked
  FRED nine times with a 60 s time-out each (about 9 minutes), past its 5-minute limit, so it was killed every run and the page kept older numbers.
- **Time limits:** each request has 15 s (connect to last byte); a publisher that does not answer is not asked again that run (its other series
  are reported "not asked"); the run stops asking after `--max-minutes 2` (limit 5) and saves what came. Publishers are asked at the same time,
  then the Treasury for the yields if the Board did not give them, then FRED for what is still missing. Measured from a cloud machine on
  28 Nov 2026: about 1 s, about 13 s when the Board was still building its file.
- **The Board's file:** a date range it has not been asked for lately comes back as an empty page for a few seconds while it is built; the job
  asks again every 3 s, up to 8 times (H.15 does the same: empty, empty, then the file, 3 Dec 2026). The dates must keep their slashes (an
  encoded `%2F` gives an empty file). The Board says it removes the preformatted packages on 31 Mar 2027 and the Data Download pages on
  1 Jul 2027 (12 Nov 2026 notice, on the H.10 and the H.15 "Choose a package" pages alike); from then the yields come from the Treasury's
  file (then FRED) and the H.10 series from FRED until a new Board file is wired in.
- **Result** (`/api/mf/status`, `run:refresh-global-cues`): `series` (points saved), `from` (source by series), `latest` (newest day by series),
  `failed` (series: plain reason, e.g. "Euro: Federal Reserve Board (H.10): answered HTTP 500; FRED: no answer within 15 s"; for a yield
  each of H.15, the Treasury and FRED is named), `partial`,
  `seconds`. Some series saved is `ok` with the rest listed; none saved is `failed`. Nothing is filled in or guessed.
- Tests: `backend/tests/test_lab_global.py` (each parser on a saved real answer, H.15 included; each package URL with its own release; the
  yields from H.15 with the Treasury and FRED not asked; the Treasury only when the Board did not give them; FRED for the yields only when
  neither did; a publisher that hangs, the run's own deadline, a partial answer, the Board's empty first answer, the stored keys, the
  route's source names and the NY Fed notice).
## F&O Academy (built 27 Nov 2026; MarketPulse ideas, item 6)

`/learn/fno-academy` (Learn menu > F&O Academy; `pages/FnoAcademy.tsx`, content in `frontend/src/content/academy/`, styles `styles/academy.css`).
**Open to everyone, inside Learn**, not a Lab page: Learn's other pages (glossary, guides, blog) are public and education is describe-only, so
there is no Lab gate. Only module 5's "See it on live data" links (to Option Pulse and Order Flow) are shown, and only to Trading Lab members.

- **Curriculum:** 10 modules, 55 lessons (what derivatives are; futures; options basics; the Greeks; OI, PCR, max pain and build-ups;
  volatility and IV; structures with payoff diagrams; costs and taxes; risk; rules and protections). Each lesson: short text, a worked example
  in ₹, a 3-question quiz with a reason for every option, and the reminder that F&O carries a high risk of loss. Lessons are addressed
  `/learn/fno-academy/<lesson-id>`; tools `/learn/fno-academy/payoff-diagram | greeks-explorer | costs-calculator`.
- **Facts and sources (read on 27 Nov 2026):** STT from 1 April 2026 (Finance Act, 2026: futures 0.05%, options 0.15% of premium, exercise
  0.15% of intrinsic value); NSE charges from 1 March 2026 (NSE/FA/73061: ₹183 and ₹3,553 per crore); SEBI's measures of 1 October 2024
  (SEBI/HO/MRD/TPD/P/CIR/2024/132) with the effective dates SEBI's July 2025 study records; expiry days (26 May 2025 circular; NSE Tuesday
  from 1 September 2025); position limits (29 May 2025 and 1 September 2025 circulars); risk disclosure (19 May 2023). Loss figures are quoted
  from SEBI's studies only: the 23 September 2024 press release (FY22-FY24), the July 2025 study (FY25) and the two August 2026 studies
  (FY25-FY26). Every changing rule says "check the exchange's current circular". Lot sizes and premiums in examples are illustrative.
- **Tools:** payoff diagram for every structure (`lib/payoff.ts`: breakevens, largest profit and loss, a hover card per price with each leg),
  the Greeks explorer (`lib/blackScholes.ts`, Black-Scholes-Merton with its assumptions on the page; across prices or days left; an
  implied-volatility box), and the costs calculator (`lib/fnoCosts.ts`; the site had none). Charts sit in ChartZoom with `useTip` hover cards.
- **Progress:** where Learn already keeps a member's things (the Word of the Day bookmarks): the site prefs, in the browser for everyone and
  with the account when signed in (`academyDone`, `academyQuiz`, `academyLast` in `lib/prefs.ts` and backend `PrefsIn`). A visitor's progress
  joins the account's on the first sign-in on that browser (`lib/academyMerge.ts`); it leaves the device on sign-out. Module bars, an overall
  bar and "Continue where you left off" on the hub.
- **Wording:** no buy/sell/hold/target/best/forecast/signal/strategy words anywhere (`content/academy/banned.ts`); the nouns buyer, seller and
  writer name the sides of a contract. Tests scan the content, the source strings and every rendered page.
- **Quiz access:** every option is a real button (Tab, then Enter or Space); each answer is announced in a polite live region ("Question 1:
  not right. The right answer is: ..." with the reason) and the score when the quiz ends. State classes are prefixed (`fa-ok`, `fa-no`, `fa-on`,
  `fa-pos`, `fa-neg`, `fa-s0..2`): the site's global `.no` (stock2.css, opacity 0.5) faded a picked wrong answer before the prefix.
- **Tests:** `content/academy/academy.test.ts` (schema, sources, wording), `lib/payoff.test.ts`, `lib/blackScholes.test.ts` (Hull's values),
  `lib/fnoCosts.test.ts`, `lib/academy.test.tsx` (save, reload, continue, sign-in merge), `pages/fnoAcademy.test.tsx` (routing, quiz flow,
  hover cards, Lab-only links, phone CSS, rendered wording); backend `test_auth.py` (prefs fields) and `test_seo.py` (public page, lesson
  addresses).
