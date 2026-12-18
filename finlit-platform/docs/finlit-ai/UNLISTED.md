# Unlisted companies: the data pipeline (FinLit AI plan A12b)

The owner, 18 Dec 2026: "In the deep documents there should be also unlisted companies, not only listed companies. Apply this update to
everywhere where it is to be updated." Plan step A12 (`PLAN.md`); workspace task #790, split into A12a (the documents: the A3 session) and
A12b (this data pipeline). Part 1 is task #791.

## What is built (part 1, task #791)

| Piece | Where | What it does |
|---|---|---|
| Tables | migration `292_unlisted_companies.sql` | `unlisted_company` (name, CIN where known, NSE basic industry, industry, sub-industry document, ownership kinds, parent, what it does, aliases, own website, status, basis), `unlisted_figure` (company, measure, period, period end, value, unit, source kind, source name, link, page, exact quote, source SHA-256, reader, fetched at, superseded at), `unlisted_flag` (documents to rebuild), `unlisted_industry_total` (A12a's official industry counts and totals: the base of a listed-and-unlisted count or a market share; official hosts only), `unlisted_source` (one row per source family: rhythm, state, last read, counts, unmatched names) |
| The rules | `backend/finlit/unlisted/store.py` | a figure is refused without a value, unit, period, period end, exact quote or link, when its link is not on its source kind's hosts (an annual report: only the company's own site), when it is a price-based measure (market value, market cap, P/E, P/B, EV/EBITDA, dividend yield, share or total return: an unlisted company has no share price), or when the company is not in the register or is listed now. A figure is never changed in place: a new value for the same company, measure, period and source kind is a new row and the old row is superseded (both kept). A changed value, or a period at least as new as any held, flags the company's sub-industry and industry documents (`unlisted_flag`, as C1 flags a document whose figures moved); an older period read for history flags nothing |
| The register | `backend/finlit/unlisted/register.json` | the editor's list of 43 unlisted companies the readers may write figures for, each with the names each source uses for it. A name a source gives that is not here is recorded as unmatched (`unlisted_source.unmatched`), never added by guess. Ownership is the editor's reading of each company's own disclosures; where it was not sure it says `not_checked`. "foreign_owned" means a foreign group holds the majority; a joint venture names both parents instead. `listed_names` holds the names a source uses for listed companies (HDFC Mutual Fund and others), so their rows count as listed, not unmatched |
| The listed check | `store.mark_listed` | at every run each company's name is compared with FinLit's listed universe (`companies`); one listed now is marked listed with its symbol, never shown as unlisted, and refused new figures here (its own filings cover it) |
| Per-industry files | `backend/finlit/unlisted/files.py`, `docs/learn-deep/unlisted/` | A12a's checked files load through the same rules (shape in that folder's README: a company's `site`, a bare domain or an address, is the only host an annual_report link may use; `totals` go to `unlisted_industry_total`); a file's companies replace the register's row of the same key (the file has sources); a file that does not parse is skipped and named. The Dockerfile copies the folder into the image |
| Readers | `backend/finlit/unlisted/readers/` | AMFI and TRAI (below), rules only, no outside AI model (Track F) |
| The job | `backend/finlit/unlisted/job.py`, `refresh-unlisted`, docs/JOBS.md row "unlisted" | weekday nights, light (157 MB measured); each family read only when due |
| For the fact builder | `store.figures_for_doc(pool, doc_id)`, `store.totals_for_doc(pool, doc_id)` | the unlisted companies of a sub-industry or industry document with each measure's newest current figure, its period, link, page and quote; `store.coverage(pool)` gives the counts for the scorecard and A8 |

## The source families (the plan's A12 list), measured 18 Dec 2026

| Family | State | Measured | Why / next |
|---|---|---|---|
| (e) AMFI fund-house average AUM | **read** | `https://www.amfiindia.com/api/average-aum-fundwise?fyId=1&periodId=1`: JSON, about 10 KB, 57 fund houses for July - September 2026; the last four quarters are read (fyId 1 is this financial year, periodId counts back from its newest quarter). 40 unlisted fund houses in the register: 80 figures a quarter (average AUM excluding domestic fund of funds, and domestic fund of funds), rupees lakh as AMFI gives them. Through the AMFI relay (AMFI refuses the AWS address) | the market share of each fund house can be worked out by the document from AMFI's own total of all 57 |
| (g) TRAI operator-wise subscribers | **read** | the monthly release PDF (October 2026: 6 MB, 25 pages, published 1 Dec 2026); three "Top five" broadband tables on pages 2 and 3 (total, fixed wired, wireless), read with pypdf. Reliance Jio Infocomm, BSNL and Atria Convergence (ACT): 8 figures a month, million subscribers. Bharti Airtel and Vodafone Idea are listed (their own filings); Kerala Vision Broadband and IBus Virtual Network Services are unmatched (not yet in the register: their ownership not checked) | the wireless (mobile) subscribers by operator are in the annexures as charts and state-by-state columns that pypdf does not read reliably: not read. Whether trai.gov.in answers the AWS server is not measured (it answered a test machine); if it refuses, the family records "failed" with the reason and the relay needs trai.gov.in added (a Cloudflare Worker change, asked on the task, never done from here) |
| (a) listed-debt results on BSE/NSE | not built | BSE's API answered HTTP 403 to an automated request; NSE refuses the AWS server | the relay's `/fetch` already allows the exchanges; needs a per-company list of debt-listed unlisted companies and result parsing (part 2) |
| (b) DRHP/RHP on SEBI | not built | the offer documents are 300 to 600 page PDFs | per-layout rules for the restated financial tables, each with its page (part 2) |
| (c) RBI bank-wise and NBFC tables | not built | yearly workbooks (Statistical Tables Relating to Banks); DBIE did not answer a test machine | part 2 |
| (d) IRDAI insurer-wise premiums | not built | monthly workbooks | the layout measured over several months before any figure is stored (part 2) |
| (f) SIAM / FADA maker-wise sales | SIAM never; FADA not built | SIAM's maker-wise detail is sold by subscription (zero budget: never read). FADA's monthly release has maker-wise retail tables in its PDF | FADA in part 2 |
| (h) PNGRB/PPAC, CEA/Grid-India | not built | sources to be measured | part 2 |
| (i) MCA free master data | not built | `www.mca.gov.in` answered HTTP 403 to an automated request and its search asks for a captcha; MCA documents are paid and never bought | CINs come from the per-industry files until a free route exists |
| (j) the company's own annual report | not built | one rule set per layout | after the per-industry files name each company's site; the store already allows only the company's own host |
| (k) rating agencies' rationales | not built | seven agencies, seven layouts | part 2; the store already allows their hosts for unlisted figures only |

Every family not built is recorded every run with its reason (`unlisted_source`, state `not_built`), so no count ever treats it as covered.

## Rules (kept by the code and its tests, `backend/tests/test_unlisted_791.py`)

- Describe, never advise. Reported figures with their period and source, never estimated, never live.
- No price-based figure for an unlisted company: no market value, P/E, P/B, yield or return.
- Free official sources only (zero budget), each host's robots.txt and terms respected, at least 2 s between two requests to a host, at most
  10 a host a run, conditional requests where the source allows them; no outside AI model.
- No member data.

## Next (parts 2 and 3, each its own task linked to #790)

1. More readers: FADA, IRDAI, listed-debt results, RBI's tables, rating rationales, offer documents.
2. FinLit AI's search and entity names, the Learn search and the industry pages include the unlisted companies (an answer names one as unlisted,
   with source and period; never a market value, P/E, P/B or return); A8's coverage table and the scorecard count them (`store.coverage`); the
   deep report fact builder reads `figures_for_doc` with the per-industry file as its fallback.
