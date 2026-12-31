# Periods that copy an earlier period (task #907)

For #907 (launch-critical, launch 25 Dec 2026). Found by the data-even session on 21 Dec 2026: in 88 of 3,666 companies checked, two different
periods of one company had every profit-and-loss line equal, 131 pairs (25 yearly, 71 quarterly as that session counted them), 34 of them a
2026 or FY26 period. Every growth rate (YoY, QoQ), TTM sum, CAGR and ratio built on such a period was wrong.

## What was seen live (21 Dec 2026, eight requests to the public API, one at a time)

`GET https://finlitventures.com/api/stocks/<SYM>/financials`, each answer saved as a test fixture in
`backend/tests/fixtures/duplicate_periods_907/` (the report each was built from is named by its `meta.generatedAt`):

| Company | Built | Profit and loss copies | Also copied | Quarters held around it |
|---|---|---|---|---|
| TIMKEN | 18 Dec 17:43 UTC | Mar 2026 = Mar 2025 (revenue 1,089.83, net profit 158.31) | FY26 balance sheet and cash flow = FY25 | Mar 2025, Dec 2025, Mar 2026, Jun 2026, Sep 2026: Jun and Sep 2025 missing |
| DALMIASUG | 20 Dec 10:27 UTC | FY26 = FY25; Mar 2026 = Mar 2025 | FY26 cash flow = FY25 | Jun and Sep 2025 missing |
| DHANUKA | 18 Dec 15:01 UTC | FY26 = FY25; Mar 2026 = Mar 2025 | FY26 balance sheet and cash flow = FY25 | Jun, Sep, Dec 2025 and Jun 2026 missing |
| SGIL | 19 Dec 06:09 UTC | FY26 = FY25; Mar 2026 = Mar 2025 | FY26 balance sheet and cash flow = FY25 | only Mar 2025, Mar 2026, Jun 2026, Sep 2026 held |
| AARTIDRUGS | 20 Dec 03:57 UTC | Jun 2025 = Jun 2024 (every money line; EPS 5.91 against 5.86) | none | none missing |
| MMTC | 21 Dec 07:22 UTC | Jun 2025 = Jun 2024 | none | none missing |
| SURAJEST | 18 Dec 16:50 UTC | Jun 2025 = Jun 2024 (every money line; EPS 4.45 against 4.80) | none | none missing |
| KRISHNAGVK | 21 Dec 02:27 UTC | Sep 2026 = Sep 2025 | none | Jun 2026 missing |

All 11 profit-and-loss pairs of the task's examples were confirmed. Not counted by the other session, and found here: seven balance-sheet or
cash-flow years (FY26 = FY25) in four of the same companies.

## The cause, as far as it can be settled from the code

* **FinLit's ingest does not copy a period.** The provider's rows reach the tables unchanged: `finedge.FinEdgeClient.fetch_bundle` stores each
  answer as received; `normalize/statements._ordered` keys every row by the provider's own `period_end` and keeps the last row per date (no fill,
  no carry-forward, no label from another field); `upstox.supplement` only fills a statement the provider left empty and builds its own
  `period_end` from the second source's period label; the data platform path (`dataplatform.py`) forwards the same request to
  `data.finlitventures.com/compat/finedge/v1` or answers it from the raw copy `finedge_raw` by the exact request key (statement requests carry no
  date window, so no other answer can be substituted). The served figures of all eight companies are exactly what the builder makes of rows in
  which the later period already holds the earlier period's figures.
* **The pattern is a results filing's year-ago column stored as the current period.** An exchange results filing for Jan-Mar 2026 prints the
  quarter, the quarter before, the same quarter a year earlier (Jan-Mar 2025), the year (FY26) and the year before (FY25). DALMIASUG, DHANUKA and
  SGIL have both Mar 2026 = Mar 2025 and FY26 = FY25: both year-ago columns of one Q4 filing. AARTIDRUGS, MMTC and SURAJEST have Jun 2025 = Jun
  2024 (a Q1 FY26 filing's year-ago column), KRISHNAGVK Sep 2026 = Sep 2025 (Q2 FY27). Where the EPS differs (AARTIDRUGS, SURAJEST) the copied
  period carries its own share count: the money lines were copied and the EPS worked out afterwards on the period's shares. Most of these
  companies also miss the quarters around the copy, which fits a source building quarters from filings, not FinEdge's own statement database.
* **Which source sent it is only settled on the server.** The data platform's code is not in this repository, and the server's raw copy is not
  reachable from here. These queries settle it (read-only):

```sql
-- 1. Did the provider's own answer hold the copy? The newest raw answers for one company's statements (finedge_raw, migration 159).
SELECT id, req_key, via, fetched_at, rows, first_period, last_period, sha256
FROM finedge_raw WHERE symbol = 'TIMKEN' AND endpoint LIKE 'financials:pl:%' AND http_status = 200 ORDER BY req_key, fetched_at DESC;
-- then, for each id: gunzip body_gz and compare the rows with period_end 2025-03-31 and 2026-03-31 (or run the script below with `raw`)

-- 2. Which source served statements when each report was built (FinEdge, shadow, platform or the stored copy)?
SELECT at, actor, dataset, from_mode, to_mode, via FROM data_source_log WHERE dataset IN ('statements', '*') ORDER BY at;
SELECT dataset, mode, changed_at FROM data_source_mode WHERE dataset = 'statements';

-- 3. When each company's report was built, and what the load recorded (status, errors)
SELECT symbol, statement, status, errors, started_at FROM ingest_runs
WHERE symbol IN ('TIMKEN','DALMIASUG','DHANUKA','SGIL','AARTIDRUGS','MMTC','SURAJEST','KRISHNAGVK') ORDER BY started_at DESC LIMIT 40;
```

  Reading: `finedge_raw` holds only the capture job's own answers from FinEdge (`via` capture, recheck or final; `finedge_capture.store_answer`
  is its only writer), not the answers the live loads used. A pair listed by `scripts/duplicate_periods.py raw` was therefore in FinEdge's own
  answer when it was captured. A pair listed by `stored` but not by `raw` came from an answer the raw copy does not hold: the data platform's
  (when `data_source_log` shows statements on platform or after the safety net moved them), or a FinEdge answer newer than the capture
  (compare `fetched_at` with the report's build time). Either way the platform team, with the platform's own store, settles the last step.

## The launch fix (no data deleted)

One shared rule, `backend/finlit/normalize/duplicates.py`:

* **Same figures**: two periods of the same table (one company, one statement basis, one period kind; profit and loss, balance sheet or cash
  flow) whose money lines are all equal, to two decimals as stored, over the same set of lines, with at least 4 of them non-zero. A sparse or
  empty period is never compared. EPS and the share count are not compared (the provider works EPS out on each period's own shares; AARTIDRUGS
  and SURAJEST would otherwise be missed).
* **The copy is the later period.** A results filing prints the year-ago column beside the current one, never the other way round, so the later
  period is the one without its own figures. With three or more equal periods every one after the first is a copy.
* **Shown blank with its reason**: every row of the copy's column is null (EPS included) and the table's `blanked` list names it:
  `{"period": "Mar 2026", "periodEnd": "2026-03-31", "sameAs": "Mar 2025", "sameAsEnd": "2025-03-31", "rule": "later period",
  "reason": "Same figures as Mar 2025; being checked"}`. Nothing is worked out from a null: no YoY or QoQ, no TTM, no CAGR, no ratio.
* **Nothing is deleted**: the provider's raw answer (`finedge_raw`, the bundle) is never changed; a stored report built before this change keeps
  its row exactly as it is and is served guarded.

Where it applies (each proved in `backend/tests/test_duplicate_periods_907.py`):

| Path | How it passes through the rule |
|---|---|
| Report build (`snapshot.build`, the stored `financials` section, the quarter results light path `results_light`) | `statements._table` runs the rule over every period the provider sent (a copy of a period just outside the shown window is still found) |
| `GET /api/stocks/{sym}/financials`, `GET /api/batch/stocks/financials`, FinLit AI's tools (in-process through the route), `ask/kpis`, DCF, checks, stress | `store.get_section` guards the stored `financials` section on read (`normalize/duplicates.guard_body`, remembered per etag; the etag gains `-p` only when something is blanked) |
| Screener (`q_revenue`, `q_sales_yoy`, `q_profit_yoy`, `q_sales_qoq`, `ttm_*`, `q_sales_up`), every minute for every company | `screener/compute.compute` guards the financials it is given (`screener/jobs.refresh_metrics_for` runs it on the stored inputs every minute, so stored reports are covered within minutes of the deploy) |
| Results page (quarter figures and operating profit growth from stored statements) | `results.py` guards the quarterly table it reads |
| Learn figures (P/E basis from four quarters) and the nightly quarter sums | `learn/figures.ttm_stored`, `learn/nightfacts.results_of` |
| Deep-report fact builder | `scripts/deep_report_facts.fetch_financials` guards what it reads and names each blank (`blanked`) per company |
| FinLit AI `get_financials` | the null and its reason in the result (`profitAndLoss.blanked`) and a runtime note; the tool's description and schema are unchanged (hashes pinned in `test_ask_sectors.py`, `test_world_ai_649.py`) |
| Company page | `stock/Sections.tsx` (`blankedNotes`) says under the statements table, the latest-quarter card and Trends why each blank is blank |

The report's "latest year" (margins, payout, `dataQuality.fundamentalsAsOf`) is the newest year not blanked (`statements.last_filled_period`), so
FY25's margin is never labelled FY26. The summary and ratio sections built before the deploy are rebuilt by the nightly refresh (reports older
than 24 hours, `store.pending_symbols`), which applies the rule at build.

Nearby fault fixed with it (the same wrong growth): "a year ago" was counted as four columns back, so where quarters are missing it compared
across the gap (TIMKEN: Sep 2026 against Mar 2025). The screener's `quarter_block`, the build's quarterly growth fallback (`analytics/derived`)
and the company page's latest-quarter card now find the year-ago and previous quarter by date (`normalize/common.months_apart`), as the fact
builder already did (#810); without dates (older stored tables) nothing changes.
29 Dec 2026 (#940, live check): the same count was still made in the page text for search engines, the PDF, the members' alert on revenue against
profit, the stress page's quarter check, FinLit AI's question set, the learn pages' group figures, and on the website in the quarterly table, the
trend cards, the dashboard's results table and the written answers. State Trading's quarters skip Sep 2025, so Sep 2026 was set against Jun 2025
as "a year earlier". One rule for all now: `normalize/common.quarter_back` and its twin `frontend/src/lib/quarterBack.ts` find the quarter by when
it ended; without it no comparison is said.

## The ingest check

Every load (`worker.ingest_one`, the first paint and its rest) records the periods it refused: the run's row in `ingest_runs` carries
`errors.duplicatePeriods` (one line each: `quarterly pl Mar 2026: Same figures as Mar 2025; being checked`), the stored report keeps the period
blank with its reason (`financials.*.blanked`, `summary.dataQuality.duplicatePeriods`), and the bulk runs (`ingest-all`, `short-history`,
`score-all`) report `refusedPeriods`, `refusedCompanies` and the first 20 named (`refusedNamed`) in their summary. No migration was needed:
`ingest_runs.errors`, the stored sections and the run summaries hold it (migration 328, assigned for this task, is not used).

## Listing every pair (for the server team)

```bash
# what the site has stored ("served": still stored with figures, blanked on read; "blanked": stored blank since #907)
docker compose exec app python scripts/duplicate_periods.py stored            # add --symbols TIMKEN,DHANUKA or --json
# what the provider itself sent (the raw copy): settles the cause per company
docker compose exec app python scripts/duplicate_periods.py raw --symbols TIMKEN,DALMIASUG,DHANUKA,SGIL,AARTIDRUGS,MMTC,SURAJEST,KRISHNAGVK
# saved answers (the test fixtures)
python scripts/duplicate_periods.py files tests/fixtures/duplicate_periods_907
```

Read-only: the database session is opened with `default_transaction_read_only`. On the fixtures it lists 18 pairs in 8 companies.

## Next step (not built): the right figures from the company's own filing

Where FinLit holds the company's exchange results filing (`document_pages`, kind `Results filing`, kept about 400 days), the copied period's own
figures can be read as the reported-EPS work reads EPS (`finlit/repeps/`, #896): its reader already finds SEBI's column layout (the quarter, the
quarter before, the same quarter a year ago, the year, the year before) and the basis (consolidated or standalone). The step:

1. Extend the reader to the profit-and-loss lines (revenue from operations, other income, total income, total expenses, profit before tax, tax,
   net profit, and profit attributable to owners) of the column whose date is the blanked period's end.
2. Keep a value only when it ties out on the same page (revenue + other income = total income; total income - expenses + exceptional items =
   profit before tax; profit before tax - tax = profit for the period), and when the year-ago column of the same filing equals the period FinLit
   kept (the proof that the stored later period is the year-ago column).
3. Store them beside the provider's figures with document, page and column (a new table, the next free migration), and serve the period with
   those figures, labelled "from the company's results filing", in place of the blank. Until then the blank and its reason stay.
