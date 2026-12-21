# Data mismatches: what FinLit stores against what the company says

For #789 (the data-faults points found by another session on 21 Dec 2026). Each point names what FinLit stores and serves, what the company's own
filing or site says (or that it could not be reached, and why), and what was done. Read on 21 Dec 2026. Nothing was deleted; raw and stored rows
are untouched.

## How it was checked

- FinLit: the batch route only, `/api/batch/stocks/financials?symbols=NDLVENTURE,504346,DHANI,513496,535719,INDIFRA` (one call, 200), and the
  search index (one call, 200) for the symbols and the stored classification. Company descriptions are in the summary section, which no batch route
  serves; they were not read (single-company routes are not used: our sessions share one outgoing address).
- Company sites: robots.txt first, FinLit's agent (`finlit.earnings.transcripts.USER_AGENT`), one request at a time, 15 s apart.
- Not contacted: the NSE archive (its robots.txt refuses FinLit), BSE (it answered 403 earlier), acuite.in, India Ratings, pib.gov.in. Where the
  filing sits only there, the point says so and leans on FinLit's own stored data and on press reports of the filing (named, and marked as such).

## Store faults (points 1 to 3): the guard

`backend/finlit/normalize/sanity.py` (its docstring holds the full rules). Applied where the profit and loss tables are built
(`statements.profit_and_loss`) and where a stored financials section is read (`store.get_section`), so the company page, the screener's inputs,
FinLit AI (`get_financials`) and every rebuild agree. Tests: `backend/tests/test_data_faults_789.py`.

| Rule | Shape | What is served |
|---|---|---|
| Likely unit slip | One period about 100 times (40 to 250 times) the periods beside it on revenue and expenses and on two thirds of the money lines, its neighbours steady (within 5 times of each other), AND either isolated (back at the old size after it) or, for the newest or oldest period, its EPS x shares disagreeing with its profit by the same factor (a slip multiplies crore lines, not EPS; a merger moves both) | Every figure of that period blank, `withheld` entry with the reason "Figures about 100 times the quarters beside it; being checked" |
| Negative revenue | Revenue below zero, yearly or quarterly | Revenue, total income and operating profit SHOWN as reported, with the note "negative revenue as reported by the company" on the period (the table's `flagged` list, `dataQuality.flaggedFigures`). Every ratio built on it is blank with the reason "not meaningful with negative revenue": each margin over it (operating, net, pre-tax, EBIT, EBITDA, gross, asset turnover and the other ratios over sales) and each revenue growth rate whose current value or base it is (YoY, QoQ, CAGR). Decided by the coordinator on the PR, 21 Dec 2026 (it replaced a first version that blanked the revenue itself) |
| Stale newest quarter | The newest stored quarter ends 9 months or more before the latest quarter end whose results were due (45 days after a quarter, 60 after January to March) | Nothing blanked: `stale` on the quarterly table (read time, so it follows the date) and `dataQuality.staleQuarters` in the summary, with the date; the company page's quarter section and FinLit AI's notes say it is not the current quarter |

Where the negative-revenue rule reaches (each returns blank for that period only; a positive revenue is never touched): `screener/compute.py`
(q_opm, q_npm, q_sales_yoy, q_sales_qoq through a wrapper of `quarter_block`, and the yearly margins, sales growth and CAGR, turnover and every
other ratio over sales), `analytics/derived.py` (opm, npm, sales growth), the report's ratio view (`sanity.blank_ratio_view`: latest and history,
reasons in `notMeaningful` and `blanks`), `results.py` (the results page's revenue growth, margins, margin change and gap, with `revenueNote` and
`ratiosWhy` on the row), `advanced/derive.py` (reason code `neg_revenue` for the negative year; a growth from a negative earlier year keeps `base_le0`, "the earlier year was zero or negative"), the company page's latest-quarter card, Financials tiles and Trends
(`frontend/src/stock/sanityNotes789.ts` `revenueForRatios`), and FinLit AI's `get_financials` and `get_ratios` notes. The TTM revenue sum and
the "quarters / years with sales up" counts are sums and counts of reported figures and are left as they were.

No factor is ever guessed and nothing is "corrected". A false positive costs a blank with its reason, never a wrong figure; the rules are built so
a lasting jump (an acquisition, a merger), a single big order (revenue alone), a small or sparse company and a company whose quarters already swing
are left alone (the tests use real stored tables for each).

### 1. NDL Ventures (NDLVENTURE): NOT a unit slip; left as stored

- FinLit stores (standalone, built 19 Dec 2026): Jul-Sep 2026 revenue 1,745.14 Cr, expenses 1,629.01, finance costs 1,001.89, net profit 139.10,
  EPS 41.31 on 3.37 Cr shares, after quarters of about 1.2 to 1.5 Cr. The jump is about 1,400 times, not 100, and EPS x shares (139.2 Cr) equals
  the profit: the money lines and the per-share figure moved together.
- What the company says: not read at the source (NDL's site reset the connection; the NSE archive refuses FinLit; BSE refused earlier). Press
  reports of its results filing (multibagg.ai, Kotak Neo, read 21 Dec 2026) give standalone revenue from operations of 1,745.14 Cr and profit after
  tax of 139.10 Cr for the quarter to 30 Sep 2026, the first after Hinduja Leyland Finance merged into it (appointed date 1 Apr 2026; CCI approval
  17 Feb 2026; NCLT order reported in Nov 2026; the transferor's auditors did not express a review conclusion). FinLit's figures match those to
  the paisa crore.
- Done: nothing blanked (the guard's rule leaves it, and a test pins that). Open for the data team: (a) the earlier quarters show revenue equal to
  other income (1.41 and 1.41 ...), a mapping of the provider's rows worth a look; (b) 3.37 Cr diluted shares after a 25-for-10 share swap is
  likely out of date, so the stored EPS and market value may lag the merger; (c) the report shows standalone figures, while the consolidated
  quarter (total income about 2,364.50 Cr, profit about 200.43 Cr by the same reports) is the group's.

### 2. Rrp Semiconductor (504346): negative revenue, shown as reported with its note; its ratios blank

- FinLit stores: Jul-Sep 2025 revenue -6.82 Cr (total income -6.80, operating profit -6.93), and FY26 revenue -6.82 Cr.
- What the company says: its filing not read at the source (BSE-only company; BSE refused). Press reports of its results (Arihant Capital, Nirmal
  Bang, Trendlyne, read 21 Dec 2026) give the same -6.82 Cr (-682.14 lakh) for the quarter and for FY26: the store matches the filing; the figure
  is a negative revenue as reported, with no explanation found. BSE revoked its listing approval on 8 Apr 2025; SAT ordered the status quo on
  2 May 2025 (as reported).
- Done: revenue (-6.82 Cr), total income and operating profit are shown as reported for those periods, with the note "negative revenue as
  reported by the company"; every margin over them and every revenue growth rate from or to them is blank, "not meaningful with negative
  revenue".

### 3. Dhani Services (DHANI): stale newest quarter, now flagged

- FinLit stores (consolidated): newest quarter Apr-Jun 2025 (revenue 85.93 Cr, total income 97.04, net profit 6.16), 15 months behind the latest
  quarter with results due (Jul-Sep 2026). The search index still lists DHANI as a live company (market value 3,372 Cr).
- What the company says: not read at the source (the NSE circulars sit in the NSE archive). By the reports read on 21 Dec 2026, Dhani Services
  and Indiabulls Enterprises merged into Yaari Digital Integrated Services under an NCLT order of 29 Aug 2025, effective 14 Oct 2025; Yaari was
  renamed Indiabulls Limited (NSE symbol YAARI to IBULLSLTD, from 10 Nov 2025 by the NSE circular as reported), and Dhani's shares were to be
  delisted after allotment (162 Yaari shares for 100 partly paid Dhani shares). So there are no Dhani results after Jun 2025 to fetch; the
  Jun 2025 figures match the reports.
- Done: `stale` and `dataQuality.staleQuarters` say the newest quarter ended 30 Jun 2025 and is not the current quarter. Open for the data team:
  mark DHANI as merged (the listings-that-no-longer-trade list, docs/STORAGE.md) and point to Indiabulls Limited; the guard does not decide that.
- Also flagged by the same rule: Indifra (INDIFRA), whose only stored period is Apr-Jun 2023 (see point 6).

## Classification and descriptions (points 4 to 6): recorded here for the data team

No override mechanism exists for either. `company_classification` is written only by `store._classify` from the provider's fields and NSE's quote
page (`taxonomy.classify`); the one hand-kept table, `industry_override` (migration 078), is a database table read by the screener presets'
industry cleaning alone, with no entries in the repository. Company descriptions come from the provider's profile (`normalize/market.py`) with no
editor file. So nothing was built; each mismatch is recorded with the proposed class or text and its source.

| # | Company | FinLit stores | The company says | Proposed |
|---|---|---|---|---|
| 4 | Sizemasters Technology (513496) | Commodities > Metals & Mining > Non - Ferrous Metals (Zinc, by the point; the search index shows the industry) | Makes and trades gauges: thread, plain, multi-gauging, taper, spline, PCD and API gauges, fixtures and electronic gauging (formerly Mewat Zinc Ltd, which explains the zinc class). Its site `www.sizemasters.com` answered with a parked-domain page (robots.txt allows all; the home page only redirects to "/lander"), so the FY26 annual report (33rd AGM, 16 Sep 2026) was not reached; the business is from the company profiles that quote it (Screener, read 21 Dec 2026) | Industrials > Capital Goods > Industrial Products > Other Industrial Products (IN070205012, NSE Indices July 2023). Confirm against the FY26 annual report's "nature of business" page before applying |
| 5 | Ampvolts (535719) | Utilities > Power; description names the old software business (by the point; not re-read, see above) | Its own site, `https://ampvolts.com/` (robots.txt allows FinLit; read 21 Dec 2026): "India's Most Trusted EV Charging Solution Provider ... a leading EV charging solution provider and infrastructure partner for electric vehicles": AC chargers (residential, commercial), DC fast chargers, public and fleet charging stations. Formerly Quest Softech (India) Ltd, software and hardware consultancy; renamed Ampvolts in June 2024 (as reported) | Description: "Ampvolts sells, installs and services electric-vehicle chargers in India: AC chargers for homes and businesses, DC fast chargers, and public and fleet charging stations. It was Quest Softech (India), a software and hardware consultancy, until 2024." Source: ampvolts.com, read 21 Dec 2026. The class (Power) can stay; NSE has no EV-charging basic industry |
| 6 | Indifra (INDIFRA, NSE SME) | Energy > Oil, Gas & Consumable Fuels > Gas; description says IT services (by the point; not re-read) | Not read at the source (its annual reports sit in the NSE archive, which refuses FinLit; its own site is not known). By its IPO listing and the reports read on 21 Dec 2026: management of gas supply pipelines for gas distribution companies in Gujarat's Charotar region, infrastructure and construction work (a façade business, by its FY26 annual report as quoted), and the sale of electrical appliances since FY17; nothing found on IT services | Description: "Indifra manages gas supply pipelines for gas distribution companies in Gujarat and takes infrastructure and construction work, including façades; it also sells electrical appliances." Confirm against its FY26 annual report (NSE SME, filed 2 Sep 2026) before applying. The gas class fits the pipeline work. Its stored financials hold one period (Apr-Jun 2023): a half-yearly SME filer whose later results are missing |

## Outside requests made (21 Dec 2026, all UTC)

| Time | Status | Request |
|---|---|---|
| 13:43:04 | 200 | finlitventures.com/api/stocks/search-index |
| 13:43:20 | 200 | finlitventures.com/api/batch/stocks/financials?symbols=NDLVENTURE,504346,DHANI,513496,535719,INDIFRA |
| 13:45:34 | 200 | finlitventures.com/api/batch/stocks/NDLVENTURE/sections?names=events,financials&statement=standalone (both "missing": the report is kept under consolidated) |
| 13:45:50 | 429 | finlitventures.com/api/stocks/NDLVENTURE?statement=standalone ("busy"); no further FinLit request after it |
| 13:50:56 | none | www.ndlventures.in/robots.txt: the connection was reset; not retried |
| 13:51:44 | 200 | www.sizemasters.com/robots.txt (allows all) |
| 13:52:00 | 200 | www.sizemasters.com/ (a parked-domain redirect page) |
| 13:52:31 | 200 | www.ampvolts.com/robots.txt (allows FinLit's agent) |
| 13:52:51 | 301 | www.ampvolts.com/ (to ampvolts.com) |
| 13:53:09 | 200 | ampvolts.com/ |
| 13:47 to 13:58 | n/a | eight web searches (NDL x2, Sizemasters, Ampvolts, Indifra, Rrp, Dhani x2): press reports and listings, used only where named above |
