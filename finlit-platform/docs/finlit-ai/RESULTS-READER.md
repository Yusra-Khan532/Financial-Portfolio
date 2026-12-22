# The results reader (task #923, RESULTS-READER)

FinLit's own reader of company results filings. It uses rules only (no model) and ties every figure to the filing's own totals.

## Why

- FinLit's access to FinEdge ends on **26 Dec 2026, 23:59 IST**.
- The owner's read-only check on 22 Dec showed that the FinLit Data platform answers statements, ratios, metrics, shareholding, dividends and segments from a stored copy of FinEdge (`X-FDP-Source: finedge-copy`).
- So from 27 Dec every financial figure would freeze at its last stored period.
- The first new figures members expect are the Oct–Dec 2026 quarterly results, from about 10 Jan 2027, then the Dec 2026 shareholding by about 21 Jan.
- Target: live by **5 Jan 2027**, quarterly profit and loss first.

## Sources (the plan the coordinator approved, 22 Dec 2026)

| Source | Format | How it is read | Status |
|---|---|---|---|
| Results filings FinLit already keeps | Page text in `document_pages` | The reader reads stored text only and fetches nothing. | Reader v1 (this step) |
| NSE Integrated Filing (Financials) | XBRL | Second input, added after reader v1 passes the proof. It is fetched only through the existing `earnings/transcripts.Fetcher` path, under its caps, with no new host. It is scoped like doc-history (top 500, latest quarters), and the extra request count is measured before it is switched on. | Later |
| Companies' investor-relations sites | Results PDF | Test fixtures and the 50-company proof only. robots.txt obeyed, one request per 5 s per host, stop at the first 403 or 429, no relay. | Fixtures |

How the filings reach `document_pages`:

- doc-history and filing-day fetch them from the exchange archive with the polite fetcher.
- NSE refuses the server's AWS address. That fetcher then asks again through the owner-approved Cloudflare relay (`deploy/amfi-relay`, 7 Nov 2026).
- The coordinator decided on 22 Dec that the reader reads `document_pages` whatever fetched the text, and adds no fetch path of its own.

Closed hosts (never fetched; the coordinator holds the full list): bseindia.com, acuite.in, indiaratings.co.in, pib.gov.in, crisil.com and the rest of that list. On 22 Dec www.infosys.com, www.tcs.com and www.nestle.in refused robots.txt (403) and were not asked again.

## Measured on 22 Dec 2026, from the session's container

- NSE dropped every request at connect (HTTP/2 stream reset; nothing over HTTP/1.1). That covers both archive hosts, the results API and the home page. Nothing more was sent.
- The repository had no XBRL reader and no NSE results load.

## Reader v1: `backend/finlit/resultsread/pl.py` (pure functions, no database, no network)

What it reads:

- Each statement of results in a filing's pages, standalone and consolidated. A statement that runs onto the next page is read with that page appended.
- **Columns** come from the table's head and must make SEBI's shape: the quarter, the previous quarter and the same quarter a year ago; then the half year or nine months of this year and last year; then the last full year. A fourth-quarter filing has this year and the year before.
- Dates are read in every form `kpireg/bank_results.header_dates` reads, plus dates a PDF split in two: the month and day of each column on one line, and the years on the lines after.
- **Unit** comes from the head: crore, lakh, million, billion or thousand. Rupees count only when the head says so in words; a bare "(₹)" is the EPS line's unit.
- A page with no unit takes the filing's unit only when every page of the filing that names one names the same unit. Otherwise the table keeps nothing.
- **Basis** comes from the statement's title anywhere on the page, because pypdf often puts the title last. A statement that never says "consolidated" is standalone.
- **Rows** need exactly one figure per column. Wrapped labels and figure-only lines are joined, and a leading note number is dropped. A row FinLit saw but could not read is listed in `notRead`, and the ties it is part of are not run.
- Rows whose label the PDF lost are named by their place, only where the format fixes it:
  - the row right after total expenses is the profit before exceptional items;
  - the row right after the share of associates printed after tax is the profit for the period.
- An unnamed or unlabelled line between "Expenses" and "Total expenses" counts in the expenses tie.

### The ties

Each tie is checked column by column. Within rounding means (n + 1) units of the last printed decimal for a sum of n figures.

| Tie | Check |
|---|---|
| income | revenue + other income = total income |
| expenses | every expense line = total expenses |
| before_exc | total income − total expenses = profit before exceptional items and tax |
| pbt | that profit (or income − expenses) + exceptional items (+ share of associates) = profit before tax |
| tax | current + deferred + earlier years = total tax |
| pat | profit before tax − tax (+ discontinued operations) = profit for the period (or the profit before the share of associates, then + that share = the total) |
| owners | owners' share + non-controlling interests = profit for the period |
| eps | profit ÷ (paid-up capital ÷ face value) = basic EPS, within 3%. It bears out the EPS and the capital, never the profit. |

How figures are kept or dropped:

- A figure is kept when at least one tie it is part of holds.
- A figure that is only in failing ties is dropped, with the reason, and counted.
- A column where a tie fails although each of its figures holds elsewhere is inconsistent: every figure in it is dropped.
- Nothing is guessed.

### Output

- FinEdge's field names, in rupees, with EPS in rupees per share: `revenueFromOperations`, `otherIncome`, `income`, the expense lines, `expenses`, `financeCosts`, `depreciationAndAmortisation`, `exceptionalItemsBeforeTax`, `profitOrLossOfAssociates`, `profitBeforeTax`, `taxExpense`, `profitLossForPeriod`, `profitOrLossAttributableToOwners`, `nonControllingInterests`, `profitLossFromDiscontinuedOperationsAfterTax`, `eps`, `dilutedEps`, `paidUpEquityShareCapital`, `faceValue`, `shares`.
- `quarter_rows()` gives the quarter columns per basis with `period_end` as FinEdge stores it. These go through the site's own normalisation (`normalize/statements.profit_and_loss`) and guards (`duplicates.py`, `sanity.py`) unchanged.

### Tests

`backend/tests/test_results_reader_923.py` covers:

- synthetic Schedule III tables in crore and in lakh;
- each tie failing on its own;
- an unreadable row;
- an inconsistent column;
- no unit;
- a real filing: L&T's Sep 2026 quarter results from investors.larsentoubro.com, page text extracted with pypdf as production does (`tests/fixtures/results_reader_923/lt_sep2026_pages.json`). Both statements tie in all 6 columns: 198 figures kept, 0 dropped.

## Build order (approved 22 Dec 2026)

1. 23 Dec: reader v1 (this file), PR 1.
2. 24 Dec: the proof, a read-only `results-reader-check`. It compares against the stored figures for NIFTY 50 × the last 4 quarters and must reach at least 99% of lines, with every mismatch explained.
3. 26–29 Dec: the store path.
   - Migration 333 holds the read log and the change log.
   - Rows are stored with source "filing", the filing's date and link, through the guards and `faults_of`.
   - A stored FinEdge period is never overwritten unless the filing ties and differs, and every such change is logged.
   - The 7 copied periods are filled: TIMKEN Mar 2026 quarter, FY26 balance sheet and cash flow; NATIONALUM FY20 balance sheet; 512065 Jun 2026 quarter; MMTC Jun 2025 quarter; 504346 FY23 P&L.
4. 30 Dec – 2 Jan: the job `results-reader` (light, streamed, peak memory measured, a row on `/api/jobs/status`).
5. 3–5 Jan: a dry run on the stored Sep 2026 quarter filings, then live.
6. Then the half-yearly balance sheet, cash flow and shareholding patterns. Banks, NBFCs and insurers get their own P&L formats (reader 1b).
