# Mutual fund red flags (task #655)

Code: `backend/finlit/mfflags/` (catalog = every rule of the rulebook, defaults = the rulebook's starting numbers, config = the threshold table, calc = small
pure figures, engine = the rules, job = the nightly run and the back-test, api = the two routes), migration `240_mf_red_flags.sql`,
tests `backend/tests/test_mf_red_flags_655.py`. Source document: "Mutual Fund Red-Flag Rulebook" (12 Dec 2026).

Backend only: no page shows the flags yet. The flags sit beside the Mutual Fund Score and never read or change it. Words describe the fund's own
figure; they never show a threshold and never say buy, sell, hold, switch or exit.

## What runs, and when

* Nightly job `refresh-mf-flags` (registry job `mf-flags`, group funds, priority 58, after that night's `mf`, `facts` and `portfolios`; NIGHT and
  MORNING windows; 30 h SLA; docs/JOBS.md). Run by hand: `python -m finlit.worker refresh-mf-flags`. Database only, one transaction, idempotent; a
  failed run leaves the last night's rows. Its result is at `/api/mf/status` (`run:refresh-mf-flags`), with Amber / Red shares per category.
* Cadence, as the rulebook asks: NAV flags (excess return, rank, risk) and TER flags move every night with the NAVs and TERs; portfolio, AUM and folio
  flags move when a new month's portfolio or AUM arrives (the run re-reads the same month until then).

## Tables

| Table | What |
|---|---|
| `mf_flag_thresholds` | Every Amber / Red / Watch trigger and setting, one row per (flag ID, asset class, level, param). Filled at start-up from `defaults.py` with `ON CONFLICT DO NOTHING` (`store.migrate` seeds): a row the team changed is never overwritten. Asset class is the most specific that has a row: the sub-category key (e.g. `small-cap`), then `equity` / `hybrid` / `debt` / `liquid` / `fof` / `passive`, then `active` / `passive`, then `all`. |
| `mf_red_flags` | One row per scheme family from the latest run: `flags` (ID, title, level, critical, the fund's value, data date, sentence; Critical first, then Red, Amber, Watch in the rulebook's order), `not_enough` (rules the fund is too young for), counts. |
| `mf_flag_history` | Values FinLit did not keep before (direct TER, benchmark, managers, category, and `mix_amfi`, the large / mid / small mix per portfolio month by AMFI's list; `mix`, recorded 12-27 Dec 2026 by live market cap, is no longer read), one row each time a value is first seen or changes. Insert-only. |
| `mf_meta` `mfflags:run`, `mfflags:backtest` | Counts of the latest run per category and per rule; the 5-year back-test. |

## API

* `GET /api/mf/{code}/red-flags` (open, cached by data version): the fund's flags, `notEnough` ("Not enough history", with why), `notWorkedOut` (the rules
  FinLit cannot work out and the missing field), `readFrom` (the direct-plan growth code the figures came from), `computedAt`. No threshold is sent.
  An ISIN redirects to the code. A fund the job has not reached answers with `unavailable` and the reason.
* Every flag carries `dataDate`, the date of the figure it rests on (2 Jan 2027; 508 flags had none before): the month-end or disclosure for portfolio, AUM and NAV rules; the TER date for cost rules; for C6 the exit-load disclosure; for I8 the last session of the 20-session average; for M3 the disclosure that names the manager; for M5 the month-end of the 3-year ranks; for H11 the run's day (the category as read); for G1 the launch date, or the first stored month-end when no launch date is held.
* `GET /api/admin/mf-red-flags` (administrators): latest counts, the back-test, the threshold table, the rule list with states, the gap list and what
  the history has recorded.

## Common rules, as built

* Same SEBI sub-category (`mf.classify`), active funds' direct-plan growth option (regular-plan growth where a family has no direct plan).
* Full window or nothing: a rule runs only when every month-end of its window is stored; a younger fund gets "Not enough history". Funds under 1 year
  get only the AUM, cost, portfolio and AMC rules, plus the New fund Watch (G1).
* Persistence: a return or risk flag is Red only when its Red test held at 2 of the last 3 month-end checks; otherwise Amber.
* A percentile needs 8 funds in the category; a median needs 3.
* De-duplication: outflow A3 / A4 / A5, rank P1 / P6, risk-adjusted R4 / R5, closet R10 / E9, credit D1 / D6 count once, at the worst level; the
  others are named in `alsoCounts`.
* Critical (shown first): E1, E4, E8, D1, D2, D3, D7, D9, D10, D13, H1, H2, M8 at Red.

## Decisions taken where the rulebook leaves a choice

* Return and risk rules are read at the latest complete month-end and re-read each night (the same ruler as the screener).
* The equity portfolio rules (E1-E15) skip index funds and ETFs: SEBI exempts index-replicating schemes from those caps.
* E1 and E2 read AMFI's half-yearly list of large, mid and small companies, as the rulebook says (`caplist.py`; one step of the nightly `refresh-facts`,
  which asks AMFI only while the last half-year's list is not held; kept in `mf_meta` `amfi:caplist`). Until 27 Dec 2026 they used today's market-cap
  rank: 19 of the 26 funds shown below their mandate then were not. A list is used for the portfolios after its date; in the first month (January, July)
  the list before it counts too and the milder answer stands, because SEBI gives schemes a month to follow a new list. E1 is Red only when the fund is
  below the minimum even if every company missing from the list (listed since, or abroad) had the size it lacks, and runs only when 90% of the equity is
  on the list. With no list for the month E1 answers "not loaded yet".
* REITs count towards the least equity of E1 and H1, and towards the size split: SEBI's circular of 28 Nov 2025 makes them equity-related from 1 Jan
  2026, and AMFI's list has them. InvITs stay out. H1's upper edge reads shares alone (REIT units bought before 2026 may sit outside equity), and so does
  H2 (tax treatment looks at shares).
* C6 leaves out a free allowance ("not more than 12% of the original cost: Nil") and an old entry or sales load still in AMFI's text (`exitload.py`).
  The Mutual Fund Score and the screener read the text with their own reader (`mfscore/exitload.py`), which this task does not change.
* R4 is not read for liquid, overnight and money market funds while the risk-free rate is a fixed 6%: their return over the T-bill is a few hundredths of
  a point, so the 6% would decide the answer (14 of 16 overnight funds were Red on it). PXY and P1 cover them.
* Red is for serious problems only (owner, 27 Dec 2026): a broken limit or long underperformance. The rulebook's triggers are kept as written and decide
  the level first; two settings in the table then soften what is shown. `red_shows_as_amber` (A1, A3, A4, A5, A7, R1, I4, I5, C1, C6, M3, M5): Amber at
  most. `one_level_softer` (C5; E4 for sector / thematic funds): Red shows as Amber, Amber is not shown. Set a row to 0 to go back. Estimate on 866 live
  funds: Red about 14% (55% before, 51% with the faults alone fixed), Amber about 62%, so the Amber triggers still need their own round.
  Measured on the first run with it (2 Jan 2027, 2,114 funds): Red 16.2%, Amber 60.0%.
* The Amber round (owner, 2 Jan 2027, choice 3 of the table on workspace task #655): a third setting, `shows_as_watch`, shows what is left of a Red or
  Amber as Watch: the line stays in the fund's answer, with its sentence and date, at the lowest level. It is set for the cost, size, outflow, volatility
  and manager rules (A1, A3, A4, A5, A7, R1, I4, I5, C1, C5, C6, M3, M5, M6) and for I8 while only NSE's traded value is read. R4, R5 and P7 get
  `red_shows_as_amber`. Red then stays for broken limits (E1, E4, E8, H1, H2 and the others marked Critical) and the 3-year bottom tenth (P1) and
  long excess-return gaps. Order in `engine.shown`: `one_level_softer`, `red_shows_as_amber`, `shows_as_watch`; a row set to 0 goes back one step.
  Estimate on the 2,097 live funds of 2 Jan 2027: Red 16.1% -> 9.3%, Amber 60.0% -> 20.8% (the other choices: as Watch without I8 16.1% / 24.3%;
  with I8 11.7% / 18.5%; choice 3 with R4 R5 P7 and E4's Amber also as Watch 9.3% / 13.1%).
* M5 needs 3 other active schemes with a 3-year rank (`min_others`, FinLit's own setting, in the table): one other scheme is always 0% or 100%.
* Sortino counts months below 0 as downside. The risk-free rate is the configured 6% (row `RF`); the T-bill series is not stored.
* Equity and hybrid excess return against the benchmark TRI is not worked out (no TRI series); debt is measured against the category median, as the
  rulebook says.
* H7 (FoF cost layering): own TER minus the holdings' weighted TER above 0.5 points is Amber; own TER above 2 times it is Red.
* M1 can never be Red: the manager's start date and earlier record are not stored.
* Recording rules (C3, C4, P10, M1, M4, M9, E2) answer "Not enough history" until their window is covered; a change recorded inside the window shows
  at once.

## SEBI limits checked (12 Dec 2026)

Checked against SEBI's circular HO/24/13/15(2)2026-IMD-RAC4/I/5764/2026 of 26 Feb 2026 ("Categorization and Rationalization of Mutual Fund
Schemes", which replaced clause 2.6 of the Master Circular; schemes had 6 months to comply) and reports of the SEBI (Mutual Funds) Regulations, 2026
(notified 14 Jan 2026, in force from 1 Apr 2026).

| Limit | Rulebook | Current rule | Done |
|---|---|---|---|
| Large cap 80% large; mid cap 65% mid; small cap 65% small; large & mid 35% each; flexi cap 65% equity; ELSS 80% equity; focused at most 30 stocks | as written | same | kept |
| Multi cap | 25% each in large, mid, small | also 75% in equity in all | added `E1 multi-cap min_equity 75` |
| Value, contra, focused, dividend yield: least in equity | not stated (old rule 65%) | 80% | added `E1 min_equity 80` for each |
| Sectoral / thematic 80% in the theme | as written | same | not worked out: the theme's sectors are not stored |
| Overlap: value vs contra; sectoral / thematic vs other equity except large cap | 50% | 50%, also between two sectoral / thematic schemes; quarterly average of daily overlaps; existing sectoral / thematic schemes have 3 years (to Feb 2029, 35% / 35% / 30% of the excess a year) | E8 now covers two sectoral / thematic schemes; FinLit measures the month-end portfolios (no daily portfolios), so E8 reads "shares X%" and is not a breach finding |
| Hybrid bands: conservative 10-25, balanced 40-60, aggressive 65-80 equity; arbitrage 65; equity savings 65 gross and 10 debt; multi asset 10% in each of 3 | as written | same (balanced hybrid: no arbitrage) | kept; equity savings' 15-40% net equity is not worked out (hedged equity not read) |
| Solution-oriented schemes | 5-year lock-in | category discontinued from 26 Feb 2026, to be merged; new Life Cycle Funds | H11 still describes the lock-in of existing units; Life Cycle Funds' 3% / 2% / 1% exit loads in years 1-3 are SEBI's own, so C6 skips them |
| Most exit load | - | 3% (was 5%) | C6 Red stays above 2% |
| Expense ratio | TER | the 2026 Regulations call the limit the Base Expense Ratio | C2 listed as a gap: BER is not stored apart from TER |
| 10% of NAV in one company (E4) | 10% | the 2026 Regulations' text was not read here (only summaries) | kept as written; to be re-read against the notified text |

## Back-test

`engine.backtest` runs the NAV rules (the only ones with 5 years of stored data) at each of the last 60 month-ends with the same persistence filter and
gives, per category, the share of fund-months whose worst NAV flag was Amber and that carried a Red. The rulebook's aim is 10-20% Amber and 3-8% Red.
The rules that need portfolios, AUM or costs are counted on the latest run only (`mfflags:run`). Both are in the run record at `/api/mf/status` and in
the admin route. A category far off the aim is tuned in `mf_flag_thresholds`, not in code.

## Data FinLit does not have (listed, never skipped)

48 rules are worked out, 7 are recording their history from the release, 57 need a field FinLit does not have. Each answers in `notWorkedOut` with the
field. The admin route has the same list from `catalog.gaps()`.

| Missing field | Rules |
|---|---|
| Folio count per scheme | A8 |
| Largest single investor and top-10 investor share | A10 |
| AMC caps or stops on lumpsum / SIP inflows | A11, M11 |
| Benchmark total return index (TRI) levels | PX3M-PX5Y (equity, hybrid), P2, P3, P4, P5, P6, P8, P9, R3, R6, R7, R8, R9, R10, R11, R12, C8 |
| 91-day T-bill series (a configured rate is used where allowed) | P9, R4, R5 |
| Daily level of each index fund's / ETF's own index | I1, I2, I3 |
| ETF iNAV through the day | I6, I7 |
| BSE traded value (NSE's is used) | I8 |
| ETF bid-ask spread | I9 |
| Base Expense Ratio apart from total TER | C2 |
| Portfolio turnover ratio | C7 |
| Performance-linked expense terms | C9 |
| The sectors of a sectoral / thematic fund's theme | E1 (80% theme test only) |
| Constituent weights of the benchmark index | E5, E9 |
| Average traded volume per stock, or AMFI's liquidity stress test | E10 |
| Benchmark P/E | E11 |
| ASM / GSM lists and auditor resignations | E13 |
| Non-hedge derivatives and unlisted equity as separate lines | E16 |
| Sponsor-group companies of each AMC | E17 |
| Credit rating of each debt holding | D1, D2, D6, D7, D11 |
| Maturity, duration and YTM of debt holdings | D3, D4, D5, D14 |
| Issuer and business-group map | D7, D8 |
| Instrument type (AT1, CE / SO, unlisted, unrated) | D9, D10, D11 |
| Side-pocket events | D13, M10 |
| Hedged versus unhedged equity | H3, H5 |
| AMC stops on overseas inflows | H9 |
| Exchange price of closed-ended and interval schemes | H10 |
| Fund manager start date and earlier record | M1 (Red), M2 |
| Manager names for every fund house (part only today) | M3, M5 (counts can be low) |
| AMC sale and merger announcements | M7 |
| SEBI orders naming an AMC, its trustees or a scheme | M8 |
