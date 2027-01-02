# IPO calendar: data path and how to see what the provider sends

Path: FinEdge `/ipo-calendar` -> `backend/finlit/calendars.py` (`ipo_rows`, `details_of`, `ipo_fields`) -> table `ipos` -> `GET /api/ipos` -> `frontend/src/pages/Ipo.tsx` (the compact layout of task #307: a KPI strip, a toolbar, cards for open, upcoming and closed issues, the listed issues as a table) and `IpoDrawer.tsx` (details).
`refresh-calendars` runs daily from the scheduler.

**Naming (task #544, 6 Dec 2026):** the page and every label on the site say "IPO", never "IPOs" (menu item and heading "IPO", the tab "Every IPO since 2020", Markets today "IPO this week", the dashboard card "IPO open now", the Google Calendar feed "FinLit: IPO and your results"). The addresses (`/ipo`, `/ipo?view=all`, `/api/ipos/...`) are unchanged. `frontend/src/wording544.test.ts` and `backend/tests/test_wording_544.py` fail if "IPOs" comes back. The same task named the fund section "Mutual funds" (top bar, rail, phone chips, footer, page names such as "Mutual fund compare" and "Mutual Fund Score screener").

## Check the provider's field list from a browser (no SSH)

1. Open `https://<site>/api/results/status` and find `ipoFields`.
2. `seenKeys` is every field name the provider's IPO rows carried at the last `refresh-calendars` run; `sample` is one full row (the one with most fields, long text cut); `rowCount`, `windowFrom`, `windowTo` and `at` say what was asked and when.
3. Send us a screenshot of the `ipoFields` block. If it is `null`, `refresh-calendars` has not run since this release (or the provider call failed: see `lastRun.calendars.error` and `lastSkipped`).

## What is stored and shown

* `ipos.raw` (jsonb, migration 073): the provider's own row, trimmed (fields over 1,500 characters dropped, secret-looking keys dropped, about 6 KB cap). Not served by the API; kept so later features need no new provider call.
* `ipos.details` (jsonb): the facts we know how to read by tolerant alias (key spelling and case ignored): issue type, exchange, registrar, lead managers, subscription (overall, QIB, NII, retail, employees, shareholders), allotment / refund / credit dates, face value, issue price, fresh issue and offer for sale, promoter holding before and after, objects of the issue, DRHP / RHP / prospectus links (https only), minimum investment if the provider sends one.
* Existing columns now also read more aliases: sector, lot size (market lot), listing price.
* The page shows only what is present. Nothing is estimated: listing-day change is arithmetic on the issue price (or the top of the band when no issue price is sent) and the listing price; minimum investment is one lot times the upper price. GMP comes from InvestorGain (the latest on each open, upcoming or closed card; the record of listed issues in "What GMP said vs what actually listed").

## Adding a field

Send the `ipoFields` screenshot; we add the key to the alias list in `details_of` and to the drawer. Rows already stored can be re-read from `raw` without a provider call.

## The page (task #307, developer file 17 v2, 22 Nov 2026)

Order: one KPI strip (Open now · Upcoming · Closed, listing soon · Listed in the last 30 days · Avg listing vs issue, 30 days) → toolbar (search, Status and
Board with counts, All IPOs since 2020) → Open now → Upcoming → Closed, listing soon → Next seven weeks → What GMP said vs what actually listed (closed until
opened) → Listed → the as-of line.

* Cards: the same fields in the same order for every issue (Opens · Closes · Lists · Price band · Lot size · Minimum investment · Issue size · Times
  subscribed · Latest GMP, or Listed vs issue price); a missing value is a grey "—". Names in capitals are shown in title case (`lib/ipoCalendar.ts`).
* Listed: the last 30 days as a table, by listing date, newest first (same day: by opening date). A search or Status = Listed lists every listed match, 25 at
  a time. "See all … in All IPOs" links to `/ipo/all`.
* GMP section (`components/ipo/GmpRecord.tsx`): views By GMP range (default), Every issue and Table; filters Board, Listed (year), Issue size, Subscription,
  each with its count. Categories against the GMP: within 5 points, listed higher, listed lower, and "Opened at the +90% cap" for an SME issue that listed at
  +90% (±0.6) with a GMP above 85%. Worked out in the browser from `/api/ipos/gmp-record?board=all`. "How close GMP came ↓" on a card opens the section on its
  range and board. Colours: `--gv-*` in `styles/ipo-calendar.css` (not the gain and loss colours).
* Tests: `pages/Ipo.test.tsx`, `lib/ipoCalendar.test.ts`.

## Where the IPO pages come from, and the fault of 17 to 26 Dec 2026 (task #931)

* Two tables. `ipos` (FinEdge, job `calendars`) feeds the calendar. `ipo_gmp` (InvestorGain, job `ipo-gmp`, id = InvestorGain's) feeds `/ipo/<id>`, the year lists and the sitemap:
  an issue without a row there has no page.
* From 17 Dec, 09:57 IST, InvestorGain's `/gmp/<slug>/<id>/` page came without its data. Each such page counted as "skipped" and the job ended "ok", so for nine days no issue got a page and
  25 issues stayed "closed". Now each issue is read from `/ipo/<slug>/<id>/` (same id: no address moves). InvestorGain's subscription page is unchanged.
* What a page no longer gives never blanks what we hold (`ipogmp.keep`), and the GMP log only grows. The IPO page has one GMP row a day, not every reading.
* A run that reads 3 pages or more and stores none **fails**; one where more than half give nothing ends **partial** (Job health says why). An announced
  issue with no price yet, or a withdrawn one, is counted apart (`noPrice`) and never makes a run partial or failed.
* Issue size: the calendar shows the whole issue from the IPO record first. FinEdge's figure leaves out the anchor (and market maker) portion: Carlsberg India 2,570.96 against 3,672.80 crore.
  Conceptia Technologies was settled from its offer document: 26,01,600 shares, at Rs 81 = 21.07 crore (FinEdge: 15.11).
* A GMP is shown with its own date: always on the IPO report before listing, on the calendar once it is more than two days old. It is never in the text sent to crawlers.
* Times subscribed on the calendar: once bidding has closed, the IPO record's figure wins when it is a real one (FinEdge stops at an early figure: Carlsberg India 1.68 against 64.75; 28 of 195
  issues were off on 27 Dec 2026). While bidding is open the higher of the two is shown, since the count only grows. Categories follow the overall figure they belong to.
* InvestorGain sends 0 for "no figure": after the close it is stored as blank; while bidding is open a 0 is a real 0.
* An issue InvestorGain does not show as listed (Sobo Films Holdings) is marked listed by `ipo-prices` when the exchange's own file for its planned listing day has its code (NSE symbol, BSE code or
  ISIN, never the name) with an opening price. Looked for from the day after, once a day, for 30 days. Not in the file: nothing is claimed.
  First listings only: follow-on offers, InvITs and REITs are left out, and so is a code that is in the files of the three trading days before, or a symbol we held prices for. The report names the exchange beside the listing day.

## Read DRHP: the offer document inside FinLit (task #927)

* **The button** (`components/ipo/ReadDrhp.tsx`) is one component, used wherever an IPO is shown: the IPO cards, the details panel, Compare, the Listed table, All IPO (table and phone cards), the year
  lists, the IPO report, "What GMP said", the anchor lock-in table, Markets today and the dashboard. It asks one small list (`GET /api/ipo-docs`, letters per IPO) once a page. It names the document as what
  it is: Read DRHP, Read UDRHP, Read draft prospectus, Read RHP, Read prospectus. None held: "DRHP not available yet" in grey; a confidential filing: "DRHP not public yet".
* **The reader** is `/ipo/<id>/drhp` (`?doc=rhp` for another of the issue's documents): the site's header, one bar, the PDF. Out of search results. Back returns to the same place, filters and rows
  (`lib/backState.ts`: a page's own choices are kept with `useBackState`).
* **Links only.** The PDF is streamed from its source through `GET /api/ipo-docs/<doc_id>/file` and never kept. The browser sends a document's number, never an address. https only, approved sites only
  (`rules.SOURCES`, `rules.LEAD_MANAGERS`, the company's own site as its IPO record gives it), asked again at every redirect; private addresses refused (netguard); 200 MB at most.
* **A wrong company's document is worse than no button.** The job opens each link and reads its first pages: the company's exact name must stand there. Else the link waits on the review list
  (`GET /api/ipo-docs/coverage`, `review`); an administrator answers with `POST /api/ipo-docs/<doc_id>/decide` (`{"yes": true}` or `{"yes": false}`). Type and date shown are the document's own.
* **Sites that refuse our server** (NSE, BSE) are marked blocked and not worked around; SEBI's, the company's or the lead manager's copy is used instead. SEBI's lists are read one page each (the newest 25
  filings): SEBI refuses automated requests for older pages.
* **Speed.** The job notes which 64 KB parts hold page one, so the browser asks for them at once. Our copy of PDF.js leaves out one step (reading the last page before the first: 2 to 3 seconds more);
  the build stops if a new version of PDF.js moves it (`vite.config.ts`).
* A new lead manager's site: add its domain and name to `rules.LEAD_MANAGERS`, after seeing it in an IPO record. Tests: `test_ipo_docs_927.py`, `test_ipo_docs_store_927.py`, `pages/IpoDocument.test.tsx`.

**One PDF is read at a time (2 Jan 2027).** The reader (PDFium) may not be used from two threads: reading four sites' files at once ended the whole `ipo-docs` job with SIGSEGV. Every call into it is under one lock (`ipodocs/remote.py` `_PDFIUM`), and no site is asked while it is held: a missing part is fetched, then the page is read again. A file that still ends the job waits 6 hours and is called broken after the fourth time (`job.py` `OPENING_SQL`), so it cannot stop every next run.
