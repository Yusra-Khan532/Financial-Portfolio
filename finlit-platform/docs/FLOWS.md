# FII / DII institutional flows

`GET /api/flows` returns the `Flows` payload of `frontend/src/lib/flows.ts`. Code: `backend/finlit/flows_sources.py` (pure parsers),
`backend/finlit/flows.py` (store, nightly job, payload, route), migration `051_flows.sql`, tests `backend/tests/test_flows.py`
with recordings in `backend/tests/fixtures/flows/`. Same pattern as `macro.py`: steps fail independently and keep the last good data.

## Sources (all public, plain GET or the site's own date form, User-Agent `FinLit-data/1.0 (+https://finlitventures.com)`)

| Id | What | URL | History |
|---|---|---|---|
| `fii` | FPI (FII) cash-market equity buy / sell / net, Rs crore, stock-exchange route; all-asset view (debt, hybrid, MF, AIF, total, US$ mn, rate) | NSDL FPI Monitor `https://www.fpi.nsdl.co.in/web/Reports/Latest.aspx`, `Monthly.aspx`, `Archive.aspx` (the site's "To Date" form returns every reporting day of the month up to the date) | stored from Jan 2010 |
| `dii` | DII cash-market equity buy / sell / net, stock-exchange route: banks, insurance, mutual funds, AIFs, others | NSDL `https://www.fpi.nsdl.co.in/web/Users/DIIGenerateReport.aspx?Rep=L` (latest) and `?Rep=A` ("Enter Date" form, one day) | **from 1 June 2026 only**; NSDL has nothing earlier |
| `participant-oi` | Futures and options open interest (contracts) of FII, DII, Pro, Client | `https://archives.nseindia.com/content/nsccl/fao_participant_oi_DDMMYYYY.csv` (plain CSV, one per trading day; the host answers an honest UA) | last ~150 days kept; page shows the latest day |
| `nifty` | Nifty 50 daily closes for the correlation | FinEdge via `indices._fetch_levels` (same code as `/api/indices/NIF50/history`) | 5 years |
| `nse-cash` | The exchanges' own FII/DII cash report | not used | `unavailable`: nseindia.com / bseindia.com do not answer an honest identified client (bot protection, which we never get around) |
| `manual` | A day typed in by an administrator | see below | |

Probed and not useful: SEBI's MF statistics page (mutual funds only, one day, already inside NSDL's DII), CDSL (no FPI statistics pages found),
AMFI (no daily equity flow), `archives.nseindia.com` other paths (no cash-market FII/DII file exists there; `fii_stats_*.xls` is derivatives turnover).
`robots.txt` of `www.fpi.nsdl.co.in` redirects to an HTML page and of `archives.nseindia.com` is a 404: no rule disallows these paths.

## Definitions
* **Equity flow = stock-exchange route** (secondary market) for both FII and DII, as the exchanges' reports measure it. The primary-market route
  (IPO/QIP allotments) and the two-route sub-total are kept apart; `fpi.equityNet` is the sub-total (both routes), alongside debt and hybrid.
* `fpi.usdMillion` = total net in US$ mn; `fpi.inr` = the rupees-per-dollar rate NSDL converted at.
* Options open interest: calls and puts added together (long = held long, short = written); `net` = long - short.
* Streak, velocity, last30, mood, `fiiShareOfSelling` (a fraction 0..1), `combinedNet`, correlation: as specified (correlation = Pearson of daily net
  with the Nifty 50 same-day % change, from 30 common sessions).
* A window sum (period, month, year) is given only when every session in it has the figure; a part-sum is never shown. DII totals therefore
  show null for windows reaching before 1 June 2026; such a period then carries `common` (FII, DII and their sum over the sessions from the first DII day, with
  the dates), and `diiDays`. `coverage` has `diiFrom` (first DII day shown), `diiPublishedFrom` (the date NSDL's DII report begins) and `diiReason`. The page
  draws the DII and Overall lines and totals only over sessions that have both, names that period beside every total, and shows days before
  `diiPublishedFrom` as "not published" (empty outline), distinct from "missing session" (hatched, a day the report should have). `index` (optional) is the Nifty close over the same sessions as `days`.
* NSDL's daily figures are provisional and revised; the job re-reads the current and previous month nightly. Rows with a net that is not
  purchases minus sales, out-of-range amounts or future dates are left out at publish time.
* No number is ever estimated; unavailable = null and `sources[]` says so.

## Source and basis of every figure (task #564, 6 Dec 2026)
* **Two publishers, two dates.** NSE's provisional FII/DII report (NSE, BSE and MSEI together) is dated by the **trade day**. NSDL's daily FPI and DII
  figures are dated by the **reporting day**: the evening report holds the previous session's trades. Each session's figure is NSE's where the
  `nse` step could read it (source `nse`), else NSDL's figure for the same trades, from NSDL's report of the next working day (source `nsdl`),
  or an administrator's entry (`manual`). NSDL's own figures are kept in `flows_daily.nsdl_*` (migration 186) and filed under their trade session
  at publish time (`flows.align`). A session with neither figure is a gap ("no figure yet", with the reason), never 0, and a window over it has no total.
* Before this, NSDL rows were filed under NSDL's own date: November 2026 counted 23 Nov twice and lost 26 Nov (FII +1,36,451.24 against NSE's
  +1,35,884). Aligned: FII +1,35,911.86, DII -61,084.83 (two sessions from NSDL).
* Every day side carries `src` (and `rep`, NSDL's report date); every total (`last30`, `monthly`, `yearly`, `periods`) carries `mix` (source counts)
  and `basis` (what it sums, how many sessions, trade-date range, cash market secondary only, sources). `bases` and `method` describe each label.
  `streaks.fii` / `streaks.dii` carry a `basis` too; a session without that side's figure ends a streak. Payload format 4 (PR #1297) replaces format 3
  (PR #1295, the same day), whose per-total `basis` object labelled the date-mixed sums as "Mixed sources" without lining them up.
* `reconcile`: per month, how many sessions are NSE's own figure and every other session by source. A month that is all NSE adds up to NSE's
  published month; NSDL's monthly FPI figure is by reporting day and can include IPO/QIP allotments, so it differs from both.
* FinLit AI's `get_fii_dii_flows` returns these labelled totals (and a month's days with `month=YYYY-MM`) and tells the model never to add the days.
* The `flows` job's probe (`flows.needs_refill`) runs it once after the deploy to read NSDL's own figures for past months; `meta nsdl_raw_refill` marks it done.

## Running
* `python -m finlit.worker refresh-flows [--full] [--only fii dii oi nifty] [--max-age-hours N]`. The first run loads the missing months of FPI
  history (one request per month, paced 1 s; about 30 minutes) and every DII day since June. Boot step and 19:10 IST nightly + 21:30 retry in
  `deploy/scheduler.sh` and `backend/finlit/jobs/registry.py`.
* Storage: `flows_daily` (per side `*_source` = `nse` | `nsdl` | `manual`; `nsdl_*` = NSDL's own figure as reported), `flows_oi`, `flows_index`, `flows_meta` (published payload, step runs). Redis hash `flows:v4` (payload format 4), ETag/304.

## Manual entry (optional)
Administrators (with MFA) can type in a day from the exchange's published FII/DII report:
`POST /api/admin/flows` `{"d":"2026-10-22","fii":{"buy":9000,"sell":12000},"dii":{"net":3100.25}}` (give net, or buy and sell). Rows are labelled
`manual` in `sources[]`, replace NSDL's figure for that side and day, and are never overwritten by the nightly job.
`DELETE /api/admin/flows/{date}?side=fii|dii|both` removes manual figures only.

## Adding another DII or FII feed
Write a pure parser in `flows_sources.py` returning `Leg(buy, sell, net)` per day, add a step to `STEPS` in `flows.py` that saves with a new
source label (extend the `CHECK` constraints in a new migration), and add a `sources[]` note. Only permitted official sources; if a feed needs
a captcha, bot-check bypass or a browser disguise, do not use it.

## FPI flows by sector (task #562, 6 Dec 2026)
NSDL publishes, every fortnight (1st to 15th, 16th to the month's end), what FPIs bought and sold in each sector: the exchanges' 22 sectors
(the same names NSE uses) plus Sovereign and Others, net investment in the fortnight and holdings (AUC) at its end, Rs crore and US$ million.
* Source: the list `https://www.fpi.nsdl.co.in/web/Reports/FPI_Fortnightly_Selection.aspx`; each report a static page
  `StaticReports/Fortnightly_Sector_wise_FII_Investment_Data/FIIInvestSector_<Mon><dd><yyyy>.html` (month spelt Nov, November or NOV over the years).
* Code: `backend/finlit/flows_sectors.py` (parser, job, payload, route). The header is a grid of merged cells (period, currency, asset class,
  sub-class), so each column is named by the headings above it and found by name, never by position; when a page shows two fortnights the one
  ending on the report's date is taken. A report is kept only when its sectors add up to NSDL's Total row and Rs crore against US$ million give
  a rupee rate between 50 and 150; otherwise it is recorded as failed with the reason and asked again on the next run.
* Job `fpi-sectors` (`python -m finlit.worker refresh-fpi-sectors --max-reports 8 --max-minutes 4`): its own small job, never part of `flows`;
  after the close from 20:30 IST and in the MORNING window. One list page, then at most 8 fortnights a run, newest first, 2 s apart, never a
  report already read; about 13 months are kept (not before April 2022, when the 22-sector classification began). A fortnight NSDL has not
  posted is recorded as missing with that reason (NSDL usually posts it a few days after the fortnight ends). If the list page does not answer,
  each fortnight is tried at its usual addresses.
* Storage: `fpi_sector_reports` (one row per fortnight looked for: ok, missing or failed, with the reason and when it was checked) and
  `fpi_sector_flows` (the sectors and NSDL's total). Migration `188_fpi_sector_flows.sql`.
* Route: `GET /api/flows/sectors` (open to every plan, like `/api/flows`): `fortnights` newest first, each with `status` and either `sectors`
  (`equityNetCr`, `equityNetUsdMn`, `equityHoldingsCr`, `allAssetsNetCr`) and `total`, or `reason`; `dii` says why there is no DII figure by sector.
* DIIs by sector: not published by any official source (NSDL's DII report is one market-wide figure a day; AMFI's monthly data is by scheme
  category). Never estimated; the payload and FinLit AI say so.
* Tests: `backend/tests/test_fpi_sectors.py` (the report pages are built in NSDL's layouts, because NSDL could not be reached from the sandbox that
  wrote them; the first live run is checked at `/api/flows/sectors`).
