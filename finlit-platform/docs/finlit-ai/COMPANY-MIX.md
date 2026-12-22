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
300 a run, within 10 minutes, and records every read. It uses the database only: no network, no model. A new reader version reads everything
again.

## The routes (public, the same for everyone, cached 10 minutes)

- `GET /api/company-mix/<symbol>` returns `mix.business` and `mix.geography`. Each holds the five quarters and up to three full years, each
  segment a row of cells. A cell is either a share, revenue, unit, crore value, document (kind, filed, page, link), quote and `src` (A14's
  contract), or no value with its reason:
  - `due`: the results are not due yet;
  - `no_document`: no results filing is kept for the quarter;
  - `not_read`: the filing is kept but not read yet;
  - `not_printed`: the filing prints no segment table FinLit could read (a one-segment company prints none);
  - `segment_not_printed`: that quarter's table does not name the segment (added, renamed or merged).
- A kind with no table at all carries its reason under `missing`. For example, a company that reports its segments by business has
  `missing.geography` saying so, and that its revenue by geography is in its annual report.
- `GET /api/company-mix/reader` gives counts only: files read by outcome, rows by kind, companies, the newest period, and the most common
  reasons a block was not read.

## Part 2: geography from the annual report (`read_annual`, reader `segments-annual-1`)

A company managed by business prints its geography once a year in its annual report's segment note (Ind AS 108's entity-wide disclosure:
revenue from external customers by the customers' location).
- **Opening:** the block opens at a geography heading ("Geographical information", "Information about geographical areas", "Entity-wide
  disclosures").
- **Columns:** its two year columns are read from the note's head ("For the year ended March 31, 2026 / 2025", "2025-26 / 2024-25", "FY26").
- **Rows:** each row is a label and exactly two figures. A column head ("For the year ended March 31, 2026 ...") is never taken as a row.
- **Closing:** the block closes at its total (a line of two figures, or "Total") or at the next item (non-current assets, major customers,
  capital expenditure).
- **What is kept:** at least two places, most names places, and the rows add up to the total when one is printed. The consolidated note is
  preferred.
- Rows are stored like the quarterly ones, with `annual` = true, the period FYxx and `kind_doc` 'Annual report'.
- **Pages read:** only the pages naming a geography note leave the database (`AR_PAGES`), because an annual report runs to hundreds of pages.
- **Measured 21 Dec 2026:** the worker command peaks at 158.5 MB reading 300 results filings and 60 annual reports of 331 pages each, in 4.1 s.

In the table, a kind known only from annual reports has no quarter row (`quarters` empty) and its years. `from` names the document kinds each
block comes from.

## Limits, said plainly

- A company whose annual report is not kept (doc-history keeps documents for about the 500 largest companies) has no geography until it is.
- Investor presentations print finer splits (an IT company's North America share each quarter). Those come from the KPI registry's IT rows
  (`geo_north_america`, `geo_europe`, `geo_india`) when FinLit keeps the presentation.

Describes, never advises; the disclaimer travels with every answer.
