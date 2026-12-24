# A company's revenue mix by segment and geography (task #889)

UPGRADE-PLAN.md section 3 point 5 (20 Dec 2026 run: M6 Q11, no TCS/HCLTech geography). FinLit reads a company's revenue mix from its **own
quarterly results filings**, by rules, no model, each share with its document, page, date and the line it was copied from. Mutual fund scheme
holdings (task #892) and market shares by maker (task #893) moved to the A12b session.

## Where the figures come from

SEBI's listing rules (Reg 33) make every listed company with more than one reportable segment (Ind AS 108) print its segment revenue each
quarter, in its results table's column shape: the quarter, the previous quarter, the same quarter a year ago, the half year or nine months of
this year and last, and the last full year. A segment is what management reviews the company by:

- a **business vertical** (an IT company's banking and financial services, retail, life sciences ...);
- a **business** (IT services, engineering services, software products);
- a **geography** (Americas, Europe, India, rest of the world), when the company is managed by market.

So one filing gives three quarters of a company's mix and, when printed, the full year.

## The reader (`backend/finlit/kpireg/segments.py`, reader `segments-results-1`)

- The table is found by its "Segment revenue" heading. Its column dates come from the head above it (or an earlier page when the table runs
  over) and must make the results table's shape, else it is not read (counted).
- Each row after the heading is one segment: a label and exactly one figure per column, up to the first line that closes the block: the total,
  inter-segment revenue, revenue from operations, or segment results.
- **The segments must add up**: to the printed total, or to revenue from operations once inter-segment revenue is taken off. Otherwise that
  period is not kept. A block closed by segment results with neither line is kept, and its basis says so ("sum of the segments").
- At least two segments; no negative revenue. Rows whose cells the PDF put on lines of their own, and labels wrapped onto two lines, are joined.
- **Business or geography**: a geography when most of the segment names are places, else business.
- **Unit**: read from the page (crore, lakh, million, thousand, billion). `revenue_cr` is filled only when exactly one unit is named. The share
  (segment revenue / sum of the segments) never needs the unit.
- **Basis**: one block per period. The consolidated block is preferred to the standalone one, because segments are managed for the group.

## Storage (migration 330)

- `company_segment_values`: one row per segment, period and document, holding the kind, the name as printed, the revenue as printed, the unit,
  the crore value, the share, the basis, how the sum was checked, the page and the quote.
- `company_segment_reads`: one row per document read (ok, none or failed), with the blocks not read and why.

## The job

`company-mix` (light, priority 65, every 60 minutes while a filing waits; probe `company-mix`). It reads the kept results filings newest first,
300 a run, within 10 minutes, and records every read. In the time left it reads the kept annual reports for their geography note (below), a
seventh as many (42 at 300), largest company first. It uses the database only: no network, no model. A new reader version reads everything
again.

## Geography from the annual report (23 Dec 2026, `backend/finlit/kpireg/geo_annual.py`, reader `geography-annual-1`)

Ind AS 108 (paragraph 33) makes every company give, once a year in its financial statements, its revenue from external customers by geography,
whatever it manages its business by. The note is headed "Information about geographical areas" or "Geographic information". So a company whose
quarterly segments are by business (TCS, HCLTech, L&T) still gives two full years of its geography mix in each annual report.

- **Pages:** only the pages that mention geography (`geo_annual.PAGES`) leave the database. The rest of a 300-page report stays there.
- **The note:** found by its heading. Its two year columns are read from the lines under it, else it is not read (counted).
- **Revenue only:** the rows under the heading or a "Revenue" line, up to the block's "Total". The same note's non-current assets by
  geography are never read as revenue.
- **Rows:** each is a place (India, North America, Europe, Rest of the world, Outside India ...) with exactly two figures. A block whose
  names are mostly not places is not a geography.
- **Checks:** the regions must add up to the printed total in each year. At least two regions; no negative revenue. Consolidated is kept
  over standalone for the same year.
- **Storage:** rows go in `company_segment_values` with `kind_doc` "Annual report" and the read in `company_segment_reads`, the same tables.
- **The company's table:** `mix.geography` takes its full years from the annual report, with `source: "annual report"`, and each quarter's
  cell carries the reason `annual_only`. A company whose quarterly results print geography (Wipro's markets) keeps those names, and its
  annual report's regions are not mixed in.
- **Reader counts:** `/api/company-mix/reader` gives the annual reports' counts under `annualReports`.

## The routes (public, the same for everyone, cached 10 minutes)

- `GET /api/company-mix/<symbol>` returns `mix.business` and `mix.geography`. Each holds the five quarters and up to three full years, each
  segment a row of cells. A cell is either a share, revenue, unit, crore value, document (kind, filed, page, link), quote and `src` (A14's
  contract), or no value with its reason:
  - `due`: the results are not due yet;
  - `no_document`: no results filing is kept for the quarter;
  - `not_read`: the filing is kept but not read yet;
  - `not_printed`: the filing prints no segment table FinLit could read (a one-segment company prints none);
  - `segment_not_printed`: that quarter's table does not name the segment (added, renamed or merged);
  - `annual_only`: the company's geography comes from its annual report, a full year at a time.
- A kind with no table at all carries its reason under `missing`. For example, a company that reports its segments by business has
  `missing.geography` saying so, and that its revenue by geography is in its annual report.
- `GET /api/company-mix/reader` gives counts only: files read by outcome, rows by kind, companies, the newest period, and the most common
  reasons a block was not read.

## Limits, said plainly

- A company managed by business prints its geography only in its annual report (Ind AS 108 entity-wide disclosure), once a year. That is
  read now (above), but only for the annual reports FinLit keeps. Until one is read, `missing.geography` says where it is.
- Investor presentations print finer splits (an IT company's North America share each quarter). Those come from the KPI registry's IT rows
  (`geo_north_america`, `geo_europe`, `geo_india`) when FinLit keeps the presentation.

Describes, never advises; the disclaimer travels with every answer.

## Reading order (23 Dec 2026)

The job reads the latest results season first (filings of the last 120 days, `mix.SEASON_DAYS`), largest company first by market value
(`listing_quotes`), then every older filing newest first. Before this it read newest first only. On 23 Dec its first two live runs (600
filings) reached thousands of smaller companies' November filings, while the October filings of TCS, Infosys, HCLTech, Wipro, L&T and
Reliance still answered "kept but not read". Nothing is skipped; only the order changes.

## Version 2 of both readers (24 Dec 2026, from the large companies' live filings)

company-mix ran on the new jobs code on 24 Dec at 16:21Z. It read the October filings of TCS, INFY, LT, HCLTECH and WIPRO (the reading
order of #2459 working), and none gave its segment table. Measured on their public filings, extracted the way FinLit extracts them (pypdf):

| Company | Before | Cause | After (segments-results-2) |
|---|---|---|---|
| TCS | no column dates | dates split over two lines ("September 30, June 30, ..." above "2026 2026 2025 ...") | 24 rows, 6 verticals over 4 periods (BFSI 39.46% for Q2 FY27, page 9) |
| INFY | figures do not match the columns | a scan's "11 ,290"; footnote markers ("Retail <2>"); the column dates over three lines, in an order unlike the columns' | not read: the head's order cannot be told by rules |
| LT | no segment rows | a scan: "revenu e", "241 10.04", a row short of a column | not read |
| HCLTECH | nothing read | a scan with almost no text | not read |
| WIPRO | (not measured) | the PDF's text could not be extracted | not read |

What changed:
- **Split dates:** column dates split over two lines are read with `bank_results.head_columns`, the banks' and insurers' reader of that
  layout. Before, the date reader took "30, June" for a year and gave dates in 2030.
- **Scan fixes:** a scan's thousands comma with a space before it ("11 ,290") is one figure. A footnote marker after a segment's name
  ("Financial Services <1J") is taken out of the name.
- **Leftover numbers:** a number left over before the figures belongs to the name only when it is a one- or two-digit whole number
  ("Americas 1"). Any other leftover is a broken figure and the row is not read; before, "Retail 2,0" could be kept as a name.
- **Annual reports:** year dates split over two lines ("March 31, March 31," above "2026 2025") are read (geography-annual-2). In the live
  run, 7 notes were dropped for "no year columns".

Both reader versions read every kept filing again.
