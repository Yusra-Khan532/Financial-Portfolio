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
- real filings: Cipla's Jun 2026 and M&M's Mar 2026 consolidated pages (`cipla_jun2026_cons_page.json`, `mm_mar2026_cons_page.json`, from the companies' own sites, with the PDF's sha256), and L&T's Sep 2026 quarter results from investors.larsentoubro.com, page text extracted with pypdf as production does (`tests/fixtures/results_reader_923/lt_sep2026_pages.json`). Both statements tie in all 6 columns: 198 figures kept, 0 dropped.

### Layouts met in 20 real filings (22 Dec 2026) and what the reader does

- The tax printed as negative figures that the profit adds (M&M: "Profit after tax (7 + 8)"): the pat tie is tried with the tax added, and the tax is then stored as the positive cost FinEdge stores.
- A label wrapped onto the line of its figures (M&M): joined back into one row.
- "Profit before tax" that includes the share of associates (M&M, Eicher, Hindalco, Tata Steel): stored as the profit before that share, because FinEdge's `profitBeforeTax` is (the site's own check: pat = pbt − tax + associates).
- The profit after tax printed before the share of associates (Cipla, Tata Consumer): kept only as a tie member, never stored as the period's profit; the group total after the share is the period's profit. When no total after the share is read, no profit is stored.
- "Non - controlling interest", a brace for a bracket in a scan, dashes for blank cells before a label, "*10.67" (not annualised), "Total exceptional items", "Current tax in relation to earlier years": all read.
- A count's unit ("No. of two wheelers sold (In Lakhs)") is not taken for the amounts' unit.
- A note's summary of a few items ("the specified items of the standalone results") is not a statement and is not read.
- Column dates as a line of months over a line of days and years (Wipro), a doubled dash in a date (Titan), Roman serials with a full stop ("II. Other income"), revenue printed as parts with no total (Titan: summed, kept only when it makes total income).
- Stray labels at a page's end never reopen the expense block after its total (L&T Jun 2026). Only continuation text is joined to the label above it, never a row with its own serial.
- Profit before tax that includes a share of associates which no tie bears out (Titan consolidated, whose exceptional row cannot be read) is dropped with the reason, never stored on a mixed basis.
- A layout printed column by column (Hero MotoCorp standalone) or a scan with broken words fails its ties, and its figures are dropped with the reason.

### The proof: `backend/finlit/resultsread/proof.py` (pure)

`compare(symbol, readings, section)` puts every line of a company's last 4 stored quarters (revenue to EPS, through the site's own `statements.profit_and_loss`) beside the reader's. A quarter is taken from its own filing first, else from a later filing's comparative column. Each difference gets a cause:

- `restated`: read from a later filing's comparative column;
- `eps_more_shares` / `eps_issued_shares`: the same profit divided by more shares in the store (issued shares with an employee trust's treasury shares); the filing's EPS is over the weighted shares net of them;
- `eps_adjusted`: the store's EPS adjusted for a later bonus or split;
- `zero_fill` / `zero_fill_figure`: 0 on one side, a figure on the other;
- `basis`: stored expenses that include the exceptional items;
- `derived`: operating profit, worked out from other lines;
- `unexplained`.

A dash in the filing against 0 in the store counts as the same.

Measured on 22 Dec 2026 (17 NIFTY 50 companies, one filing each, from their own investor sites, against the stored figures fetched the same day through the batch route):

- 165 lines compared, 160 the same (97.0%).
- All 5 differences are EPS where the store divides the same profit by more shares (M&M, Hindalco, Eicher). The filing prints 41.77 for M&M's Mar 2026 quarter; the store has 37.53. Apart from that store convention, every line the reader kept matches.
- The proof compares only lines whose own figures the reader kept, never a line the site's normalisation works out from others (revenue from total income, operating profit from four lines).
- The same: L&T 36/36, Cipla 24/24, Tata Steel 16/16, Tata Consumer 9/9, Titan 8/8.
- Companies whose filing has no table the reader finds yet (Airtel, ITC, Reliance's integrated filing, Sun Pharma, Titan, Wipro, Tech Mahindra consolidated, ONGC, UltraTech consolidated, Adani Enterprises) count as missing, not as compared.
- The 99% target is measured on the server's own `document_pages` with the read-only check below.

### The check on the server: `results-reader-check` (`backend/finlit/resultsread/check.py`)

`bash /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh compose exec -T jobs python -m finlit.worker results-reader-check` (the owner runs it once the coordinator sends it; not a session).

- It reads the results filings FinLit already keeps (`document_pages`), the newest 6 per company, one filing's pages in memory at a time.
- It compares them with the stored quarters (the same `proof.compare`) and prints one JSON: the coverage, the summary, each company's counts, up to 200 differences with their causes, the peak memory (`peakMb`) and `writes: 0`.
- Coverage and match rate are reported apart, so layouts the reader does not read yet stay visible. `coverage` gives filings read / filings stored, the figures kept and dropped, the rows named by their place (`labelInferred`) and the filings not read. `summary` gives lines the same / lines compared.
- The stored quarters come from the snapshots table (`store.get_section`): no provider call, and a company with no stored section is skipped with that reason.
- Read-only: no migration, nothing written to the database or the cache, no fetch.
- Defaults: the 20 companies with the most results filings kept, at most 10 minutes (a few minutes in practice; never past 20). `--companies 50` checks 50; naming companies checks those (`results-reader-check LT CIPLA`); `--filings`, `--quarters`, `--max-minutes` and `--show` are its other knobs.

### Columns the text gives in blocks (Reliance, 22 Dec 2026)

Reliance's integrated filing prints the usual six columns, but its text layer gives the labels with the first two columns, then each further block of columns apart: a line of short dates ("30th Seo'25 30th Sep'26", OCR'd), then one line of figures per row. `stitch_blocks()` puts a block back beside the rows only when its line count equals the number of rows carrying figures in the first block exactly. The first block ends at the page footer: the first run of four lines without figures.
- A block that does not match is left out, and its columns stay unread.
- On the statement's next page (EPS, ratios) such a block's cells stay blank ("-"), never shifted: Reliance's year column there has one row more than the others.
- Short dates take the month's last day, OCR'd months are mapped (Seo, Sec to Sep), and OCR'd brackets ("{8,421)", "(5,554}") and split figures ("(4,1 40)") are mended first.
- The stitch is tried before the usual head finder, which would otherwise pair dates of separate blocks.
- Every figure still has to tie. Reliance Sep 2026: consolidated 106 figures kept, 0 dropped, all six columns tied; standalone 75 kept, 0 dropped (its EPS heading prints the face value as "1 Of-"; the capital line's clean "10/· each" is read first). Against the stored quarters: 22 of 22 lines the same.
- "Profit After Tax and Share of Profit/(Loss) of Associates and Joint Ventures" is the profit after tax; the "Profit After Tax" above it is the figure before that share.

### Scan damage mended without changing a digit (Tata Consumer, Tata Steel, 22 Dec 2026)

- A space a scan put inside a word ("Cost of Materia ls Consumed", "Non Controll ing Interest"): the label is tried with each single space removed, and named only when every reading that names it agrees.
- Decimals split off a figure, on a line whose other figures carry two decimals:
  - "406. 70" becomes "406.70";
  - a lone ".18" in the label, with the line's last figure printed without decimals, joins that figure ("79" becomes "79.18").
- Letters a scan confused ("Defen-ed" for Deferred, "fo," for for, "ExcepUonal"), each swap tried alone, under the same agreement rule.
- A face value printed cleanly ("10/- each", "10/· each") is read before a scan's "f 101-".
- Separators a scan misread, digits unchanged, on lines whose figures carry two decimals: "2.414.26" becomes "2,414.26", "2,017,60" becomes "2,017.60", and a space before a separator ("32 ,923.98") is joined. Adani Enterprises consolidated: 27 kept, where no table was read before; Tata Consumer consolidated: 86 kept; Titan standalone: 96 kept, 0 dropped.
- Every figure still has to tie. UltraTech standalone now reads fully: 84 kept, 0 dropped (it was 66 and 24). Tata Steel consolidated went from 102 kept and 12 dropped to 120 and 0; Tata Consumer consolidated from 18 kept to 54. The local proof stays at 194 of 199 lines the same (the 5 differences are the known EPS share-count convention).

### Grouped cells (Hero, 22 Dec 2026)

Hero prints some rows as one grouped cell: the group's labels one to a line ("[a] Cost of raw materials consumed" to "[g] Other expenses", or "Current tax" and "Deferred tax charge/(credit)"), then the group's figures column after column. `_grouped_cells()` puts them back as one row per label.
- It acts only when the figures number exactly labels × columns and at least one line holds figures alone.
- A first label that makes the count fail is tried as the group's heading ("7 Tax expense").
- A line starting lowercase continues the label above it.
- Every figure still has to tie. Hero standalone went from 27 kept to 67 (1 dropped); Hero consolidated from 52 to 76 (0 dropped).

### Rows whose label the PDF lost (the coordinator's rule of 22 Dec 2026)

A single tie can hold even when two unlabelled lines are swapped, so a row named only by its place is kept only when its identity is fixed, in one of two ways:
- the layout: the filing's other table (the other basis), or the company's previous filing (`read(pages, known=...)`), prints that label at that position, after the same labelled row;
- the arithmetic: in every column the row sits in two or more ties that hold, and no tie it is in has another row named by its place.

Otherwise its figures are dropped with the reason "a row whose label the PDF lost, at a position no labelled row of this filing fixes". Each kept one is counted (`counts.labelInferred`, and `labelInferredBy` layout or ties) and the check reports the total. L&T prints its profit before exceptional items and its profit after associates without labels; both are fixed by two ties each.

## The store path and the job (step 4): `backend/finlit/resultsread/store.py`, migration 333

- `plan()` (pure) turns one filing's reading into rows per basis and quarter, each in FinEdge's field names with its role. The role is current (the filing's own quarter, its first column) or comparative (an earlier quarter printed beside it, possibly restated).
- For a quarter the stored provider copy already holds, only the filing's own column can change it. A field changes only when it differs beyond rounding (the proof's `same()`), and each such field is an override and a logged change (`filing_statement_changes`).
- EPS is never changed: the store divides the same profit by its own share count, and the reported EPS is shown beside it by task #896. A line the site works out from others (operating profit) is never an override.
- `keep()` writes `filing_statement_rows`.
  - Rows are never updated in place: a new reading supersedes the old row.
  - A current reading is never replaced by a comparative one, nor a comparative by an older filing's.
  - The overrides of an unchanged row only grow, so the figure never flips back after a merge.
- `merge()` (pure) and `supplement()`, called in `worker._build_sections` before the build: a quarter the provider copy lacks is added whole, and a held quarter changes only in its overrides. The site's own normalisation and guards (duplicates, sanity) then read the rows as they read the provider's. `summary.dataQuality.filingQuarters` lists the quarters filled and changed. `supplement()` never raises.
- The job `results-reader` (registry, probe, `docs/JOBS.md`) reads each kept results filing once per reader version, newest first, 10 at a time, one filing's pages in memory at a time, and records each read in `filing_statement_reads`. Measured: 120 filings in 5.1 s, peak 67.8 MB with the worker's imports (64.6 MB without reading).
- The floor (the coordinator, 22 Dec 2026): from 27 Dec 2026, every quarter still from the provider copy (not filled, and not replaced whole, by a filing) is listed in `summary.dataQuality.filingQuarters.providerQuarters`, with `providerNote` "provider figures as of 26 Dec 2026" and `providerAsOf` 2026-12-26. Provider figures are never shown as fresh. This applies also to a company with no filing quarter at all (`store.provider_mark`).
- A company's report picks up its filing quarters at its next build: the results-day refresh, the routine refresh, or anyone opening it. After 26 Dec the build reads the provider copy (frozen) and the filing quarters together, with no outside call.

## Balance sheet: `backend/finlit/resultsread/bs.py` (step 5)

The Statement of Assets and Liabilities a filing prints at the half year and the year, read by the same contract as the P&L: one table per
basis, two columns (the half year's end and the last year end), FinEdge's field names in rupees, every figure kept only when a total bears it out.

- **Ties.** Each group (non-current assets, current assets, equity, non-current liabilities, current liabilities) must add up to its printed
  total; the two group totals of assets (with any line printed between them and the grand total, such as assets held for sale) to total
  assets; total equity and the two liability totals (with any line printed between, such as a suspense account) to total equity and
  liabilities, which must equal total assets. A line is kept only when its group ties; a group total only when its group ties and it enters
  a grand total that ties. A printed "Total liabilities" is checked against the two liability totals.
- **Subtotals without the word total** ("Equity attributable to owners of the Company" after share capital and other equity) are recognised
  by arithmetic: a line equal to the sum of the lines before it stands for them, tried only after the plain sum fails.
- **Group totals printed without a label** (Tata Consumer) are named by their place only under the label-inferred rule (b): they enter two
  ties, their group's and the grand total's, and both must hold. They are counted as labelInferred.
- **Columns the text layer gives apart.** Reliance and Sun Pharma's text gives every label as one block, then each column's figures as a
  block; Tata Consumer gives the first column beside the labels and the second as a block. They are put back only when a block's length is
  exactly the number of lines that carry a figure (group headings such as "Financial assets" carry none; "Trade receivables" or "Trade
  payables" is a heading only when its parts follow). A wrong pairing cannot pass, since every group still has to tie.
- **Fields stored:** propertyPlantAndEquipment, capitalWorkInProgress, noncurrentInvestments, currentInvestments, inventories,
  tradeReceivablesCurrent / Noncurrent (billed and unbilled added), cashAndCashEquivalents, equityCapital, reserves (other equity),
  equityAttributableToOwnersOfParent, nonControllingInterest, borrowingsCurrent / Noncurrent, leaseLiabilitiesCurrent / Noncurrent, the five group totals (noncurrentAssets,
  currentAssets, totalEquity, noncurrentLiabilities, currentLiabilities), liabilities (the two liability totals), assets and
  equityAndLiabilities. These feed `normalize/statements.BS_FIELDS` unchanged.

Measured on 22 Dec 2026 (tests/test_results_bs_923.py, fixtures from ril.com, techmahindra.com and tataconsumer.com):

| Company | Kept | Dropped | Against the store's FY26 |
|---|---|---|---|
| Reliance consolidated | 44 | 0 | 16 of 16 lines the same |
| Tech Mahindra consolidated | 44 | 0 | 13 of 16 the same; the 3 differ by the provider's convention: lease liabilities counted as borrowings (borrowings with leases: 2,186.2 crore, the store's figure exactly), the suspense account as a liability |
| Tech Mahindra standalone | 36 | 0 | (the store holds consolidated) |
| Tata Consumer standalone | 38 | 0 | (the store holds consolidated) |
| Adani Enterprises consolidated | 6 | 18 | 1 of 3 the same: the March column is restated (note 9 below); scan damage elsewhere |
| Airtel consolidated | 0 | 20 | scan damage; XBRL list |

The reader stores what the filing says (the coordinator, 22 Dec 2026), and two things keep a change of definition from reading as a real change:

- **Leases apart, one basis per series.** Lease liabilities are read as their own fields, and each column carries `borrowingsInclLeases`
  (borrowings plus lease liabilities, the provider's basis; Tech Mahindra FY26: 2,186.2 crore, the store's figure exactly). Every table carries
  `definitions`: borrowings "from 26 Dec 2026: the filing's borrowings; lease liabilities shown separately". Where a series switches from the
  provider's figures to the filing's, the store hook shows that definition, and net debt and debt to equity use one basis across all periods
  (the provider's periods with leases, the filing's periods with `borrowingsInclLeases`), so Tech Mahindra never shows a fall from 2,186.2 to
  69.6 crore that is only a change of definition.
- **Restated comparatives are marked.** When the notes after a statement say its comparative figures were restated, the table carries that
  sentence and the earlier column is marked `restated`; it is never taken for the year's figures as first reported. Adani Enterprises,
  Sep 2026: note 9, "the comparative figures have been restated to give effect to the Composite Scheme from the beginning of the previous year
  i.e. 1st April, 2025" (Ind AS 103, an amalgamation of group companies with appointed date 1 April 2026). That is the 1,361 crore by which its
  March 2026 reserves exceed the store's FY26. No Adani figure is stored from that column as FY26.

## Cash flow: `backend/finlit/resultsread/cf.py` (step 5)

The cash flow statement a filing prints at the half year (kind "H1") and the year ("FY"), by the same contract.

- **Grand ties.** Operating + investing + financing = the net change in cash; the net change + cash at the beginning + any line printed
  between (the effect of exchange rates, cash of a subsidiary acquired), wherever it is printed, = cash at the end. The three section totals
  and the net change are kept only when both hold.
- **Section ties.** A section's lines, with those whose label the PDF lost, add up to its total ("-" counts as nil inside a section, never
  in a grand tie; subtotals without the word total are recognised by arithmetic). A named line is kept only when its section ties too:
  purchase of property, plant and equipment (purchaseOfPPEClassifiedAsInvesting, or purchaseOfFixed&IntangibleAssets when the line also
  covers intangible assets, the name `normalize/statements._capex` reads) and dividends paid (dividendsPaidClassifiedAsFinancing). The
  operating section rarely ties line by line (adjustments, working capital and taxes print their own subtotals), so its total rests on the
  grand ties alone, which is what the site reads.
- **Scan marks.** A nil printed as a lone dot is read as "-"; a run of dashes after the two columns is a rule mark, not a third figure.
  "Net change in short-term borrowings" is a financing line, never the change in cash (the change must name cash).
- **Definitions** travel with each table: capex is the filing's purchase of property, plant and equipment, with intangible assets where the
  filing prints them in one line.

Measured on 22 Dec 2026 (tests/test_results_cf_923.py, fixtures from techmahindra.com and ultratechcement.com):

| Company | Kept | Dropped | Why dropped |
|---|---|---|---|
| Tech Mahindra consolidated | 12 | 0 | |
| Tech Mahindra standalone | 12 | 0 | |
| Tata Steel consolidated | 10 | 0 | |
| UltraTech standalone | 10 | 2 | the dividend: financing holds a figure whose other column the scan lost |
| Tata Steel standalone | 8 | 2 | lines inside sections do not tie |

The September filings give half-year cash flows; the store holds yearly ones, so the comparison with stored history comes with the March
filings (FY columns).

## Balance sheet and cash flow in the store: `backend/finlit/resultsread/statements.py` (step 5)

- **Kept.** The job `results-reader` reads each filing with all three readers (the version recorded per document is
  `results-pl-…+results-bs-1+results-cf-1`, so a new version of any one reads the kept filings again). Every balance sheet and cash flow
  column is a row of `filing_statement_rows` with statement `bs` or `cf` and role current (the filing's own period), comparative, or
  restated (a comparative the filing's notes say was restated). Migration 333 allows these (widened before it was first applied). A held
  current row is never displaced by a comparative or restated one, a comparative never by an older filing's; rows are never updated in place.
- **Merged** at every report build, after the quarters (`worker._build_sections`): into the yearly tables (`bs_annual`, `cf_annual`), only
  31 March columns (cash flows only of kind FY: a half year's cash flow is kept, never shown as a year). A year the provider lacks, or shows
  blank as a copy of another year (#907), is filled whole; a year the provider holds is never changed; a restated column never fills a year.
- **One basis per series** (the coordinator, 22 Dec 2026). Before a filed year joins the provider's years, the provider's borrowings are
  compared, on a year both hold, with the filing's own borrowings and with borrowings plus lease liabilities. The filled years then use that
  basis: with leases (`borrowingsFiling` keeps the filing's own figure beside), the filing's own, or, when no year settles it and the filing
  has leases, borrowings left blank. Net debt and debt to equity therefore never move because a definition changed. The summary's
  `dataQuality.filingYears` names, per statement, the years filled or replaced, the basis and its definition in words, and after 26 Dec the
  years still from the provider ("provider figures as of 26 Dec 2026").
- Measured on 22 Dec 2026 (tests/test_results_statements_923.py): Tech Mahindra's FY26 copy replaced from its September filing shows
  borrowings of 2,186.2 crore (the series' basis, with leases), the filing's own 69.6 crore beside; Adani's restated March column fills
  nothing. The job reads 120 filings in 12.6 s at a peak of 72.7 MB (65.1 MB for the worker's imports).

## SME half-yearly filings (23 Dec 2026)

A company on the SME platform files its results half-yearly (SEBI LODR Reg 33). Its table's columns are the half year, the previous half year,
the same half year a year ago and the year (with the March half: the year and the year before), and its head says "half year". C2 found the
reader read none of them (Rajesh Power, 544291). `pl.half_columns` reads that shape when the quarterly shape is not there. The columns are
`H1` (six months to 30 September), `H2` (six months to 31 March) and `FY`, with every tie of the quarterly reader. None is `Q`, so the store,
the proof and the XBRL check, which take quarters only, are unchanged, and quarterly reading is untouched (it is tried first). Half-years are stored
(24 Dec 2026, migration 342) as statement `pl_halfyear`, only from a half-year table (the first column a half year; a quarterly filing's
six-month column is never stored as one), each ending 30 September or 31 March (a check in the table). The quarterly path reads
`pl_quarterly` only, so a half year never fills a quarter. The reader version moved to `results-pl-2`, so the job reads every kept filing
again, 10 at a time (an unchanged row is not written again). Serving half-years on the site is a later step. The fixtures `abc_sme_h1fy27` and `abc_sme_h2fy26` are SYNTHETIC. The real layout is confirmed on Rajesh Power's own published H1 FY27
results (`rajeshpower_h1fy27_stand_LAYOUT_FIXTURE.json`, the standalone table only, fetched once with the coordinator's leave on 23 Dec 2026,
robots.txt allowing it; the PDF is not kept). It is a scan with a text layer, as pypdf gives it, and needed three things, all on the
half-year path only: a head whose months carry some days inline and take the others from the line below (`mixed_month_dates`), the
column rules taken out, and a short list of misread words and serials mended (`_rules_out`, never a digit). Of its H1 column, income,
expenses, profit before exceptional items and profit before tax tie, so revenue, every expense line and PBT are kept. Its garbled figures
("224328" for 2,243.28) are dropped with their reason, never guessed. Its consolidated head is too garbled to read and is declined.

## A printed nil and a gap (24 Dec 2026, reader version results-pl-3)

A line counts as nil only when the filing prints it as nil, zero or "-"; a line the filing does not print is a gap (the coordinator's rule).
The reader keeps a printed nil as 0.0, only when the column's ties hold, for the exceptional items, the share of associates, discontinued
operations, other income and the non-controlling interests, and, since version 3 (A13's derived KPIs read them), finance costs,
depreciation, purchases of stock-in-trade and changes in inventories. A line not printed stays absent. A stored quarter that gains such a
0.0 is stored again (its old row superseded), with the figures it held unchanged.

## A status line under a block's dates (26 Dec 2026, reader version results-pl-4)

Some filings give the labels with the first columns and then each further block of columns on its own (`stitch_blocks`, the Reliance layout), with a status line under each block's dates: `30.09.2025 30.09.2026` then `Unaudited Unaudited` (a scan may print `Un audited`). Until now the block's figure loop stopped at that line, so the block was left out and the statement was not read. Now up to two lines of status words only (audited, unaudited, reviewed) are passed over under a block's dates. Any other word on the line still ends the block, and the block's line count must still match the rows exactly.

Sun Pharma's Sep 2026 filing (standalone, page 3) has this layout, but a second cause stays: a row with one blank cell prints one figure and no dash (Exceptional items `315.3`, a scan's `(79 3)`), so the block has fewer lines than the rows and is not paired. Which column is blank can't be known from the text, so the reader never guesses. Its statement stays unread and the member sees the last held quarter with its date.

Measured: on the 21 local proof filings the reads are identical before and after (none of them has a status line under blocks without a blank cell). The number of server filings it opens comes from script 1's category 7 (table not recognised), compared with this shape. The version moves to results-pl-4, but the re-read is selective (the coordinator, 26 Dec 2026): the change only opens tables results-pl-3 did not recognise, so a filing read by results-pl-3 (every other part of the job reader the same) stays read when it gave profit and loss rows (`pl_quarterly` or `pl_halfyear`) and did not fail. Only the others are read again: no profit and loss rows (including a filing whose balance sheet alone was read), failed, an older version, or never read. `pl.READER_PRIOR` names the version accepted this way, and `store.PENDING` adds the condition (an EXISTS on `filing_statement_rows_link`). A later move that changes what a recognised table gives sets `READER_PRIOR = None`, and every kept filing is read again as before. Why rows and not the read's kept and dropped counts: those also count the balance sheet and cash flow figures, so a filing with an unrecognised profit and loss table but a read balance sheet would have stayed read. The expected number of re-reads is script 1's categories 3 to 9 (filings without profit and loss rows) on results-pl-3. The reading order (`store.ORDER`) puts every never-read filing before any re-read, so the move never delays a first reading before 5 January. Within each group it takes the latest season first (filed in the last 120 days), largest company first by market value from `listing_quotes` (a company without a quote after those with one), then newest; older seasons come after, newest first, the same order #2686 uses for the KPI readers.

Not changed with it: `bs.DEFINITIONS["borrowings"]` still begins "from 26 Dec 2026", the end date FinEdge had before. That definition is set on the balance-sheet table in memory and is neither stored nor shown to members (what the report bundle carries is `statements.DEFINITION`, statements.py:136, with no date). It is corrected when the balance-sheet reader version next moves for a reason of its own (the coordinator, 26 Dec 2026).

## The check against the exchange's XBRL: `backend/finlit/resultsread/xbrlcmp.py` (23 Dec 2026)

The coordinator asked for a read-only check of the reader against the XBRL that companies file with their Reg 33 results. The XBRL is on the
exchanges only. From the session's container NSE refused (so it is closed for this work) and BSE is a closed host, so the check runs on the
server, through the #2174 route and under its conditions: existing route, robots.txt, a request budget, the first refusal (403, 429, a dropped
connection) stops the run, nothing retried.

    python -m finlit.worker results-reader-xbrl-compare LT TCS ITC ... --scans 2 (at most 20 companies; --budget 60, --max-minutes 10)

`--scans N` adds N companies whose newest kept filing is a scan (its pages average under 200 characters), found by one SELECT, so the mix holds
a scanned PDF without the owner having to know one.

For each company, its newest kept results filing (document_pages) is read by the reader. For each basis read, the quarter column is put beside
the XBRL file the results list gives for that period and basis (never the nearest period, never the other basis), line by line. The cause of
each difference is one of: `match`, `rounding` (within half the printed unit or the XBRL's own precision), `scale` (a power of ten), `sign`,
`missing-in-xbrl`, `missing-in-pdf`, `disagree`. XBRL tags not in the map are listed with their counts, never guessed. It writes nothing; its
only queries are SELECTs on document_pages.

Both read-only commands (`results-reader-check` and `results-reader-xbrl-compare`) read each filing the way the job does: `store.tables_for` (A13's dispatch, #2461) by the company's NSE industry in company_classification, a bank's by the bank reader, a lender's by Division III, any other's (and a company with no classification) by pl.read. Each filing in their output names its reader (`store.reader_for`). Lenders' XBRL uses SEBI's banking taxonomy, which the tag map does not hold yet, so their tags show as unmapped.

The tag map follows the names of SEBI's Ind AS results taxonomy and is unconfirmed (`TAGMAP_CONFIRMED = False`) until the probe shows the tags
that real filings carry. A bank, an NBFC or an insurer is A13's: the reader declining one, with its reason, is the expected answer.

The newest quarter filed is September 2026 (filed in October and November): Q3 results are due by 14 February 2027 and start in January, so
"this week" holds almost no quarterly results.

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
