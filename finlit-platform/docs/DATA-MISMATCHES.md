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
| Likely unit slip | One period about 100 times (40 to 250 times), or about one hundredth (1/250 to 1/40, since 22 Dec 2026: point 3b), the periods beside it on revenue and expenses and on two thirds of the money lines, its neighbours steady (within 5 times of each other), AND either isolated (back at the old size after it) or, for the newest or oldest period, its EPS x shares disagreeing with its profit by the same factor (a slip multiplies crore lines, not EPS; a merger moves both) | Every figure of that period blank, `withheld` entry with the reason "Figures about 100 times the quarters beside it; being checked" |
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

### 3b. IMPAL (India Motor Parts & Accessories): a unit slip the other way, now withheld (22 Dec 2026, found by A3-odd-2)

- FinLit stores (standalone, generated 20 Dec 2026 22:29 UTC, read from the batch route on 21 Dec 2026): Apr-Jun 2026 revenue 2.34 Cr, net
  profit 0.22 Cr, EPS 0.17, between Jan-Mar 2026 (210.72 Cr, 33.46 Cr, EPS 26.81) and Jul-Sep 2026 (221.70 Cr, 27.67 Cr, EPS 22.17): every
  line of that quarter, EPS included, about 1/100 of its neighbours. IMPAL's own results filing of 30 Jul 2026 reports a full quarter (A3-odd-2).
  It distorted the Trading - Auto Components quarter sums, QoQ growth, IMPAL's four-quarter profit and P/E.
- Cause, as far as FinLit's side shows: the period was stored about 100 times too small on every line, the provider's column taken at another
  scale. The raw answer sits on the server only, so the exact scale it carried is not confirmed here. No factor is guessed or multiplied back.
- Done: rule 1 now also recognises a period about ONE HUNDREDTH of its neighbours (1/250 to 1/40), by exactly the same tests as the 100-times
  slip (steady neighbours, revenue, expenses and two thirds of the money lines in the band, isolated or, at an edge, EPS contradicting it). The
  period is served blank with the reason "Figures about one hundredth of the quarters beside it; being checked". Tests:
  `backend/tests/test_data_faults_slip_down.py` (IMPAL's and Sheela Foam's served tables, copied exactly).
- Others with the same fault: every stored report was read through the batch route on 21 Dec 2026 (3,088 of the 5,866 listed companies have
  one) and judged by the new rule. It finds two periods: IMPAL Apr-Jun 2026 and Sheela Foam (SFL, consolidated) FY19 (revenue 21.41 Cr between
  2,004.45 and 2,173.63 Cr, EPS 0.14 between 13.70 and 19.83). One more, 523054's Oct-Dec 2025 quarter, was already withheld by the 100-times rule.

### 3c. Near copies: an earlier period with one line patched (22 Dec 2026, found by A3-odd's depth pass)

- Read: every stored report through the batch route, 22 Dec 2026 00:50-01:20 UTC (3,088 consolidated, 480 standalone). Welspun Enterprises
  (WELENT) FY23 balance sheet = FY22 on 15 of 16 lines (two 0.01 apart); only receivables differ (137.68 against 1,779.41 Cr). The exact-copy
  rule of task #907 needs every line equal, so it missed it.
- Done (`backend/finlit/normalize/duplicates.py` near_copies): a later period whose lines all equal an earlier period's within 0.01, except at
  most one, with at least 10 lines of 1 Cr or more equal, is blanked with "Nearly the same figures as FY22 (15 of 16 lines equal); being checked".
  Without the 1 Cr floor the rule found 15 periods in 12 companies, 12 of them dormant micro companies whose lines of a few lakh repeat by
  themselves (Alna Trading, Galada Finance, Krishna Filament). With it: 3, all real: WELENT FY23 balance sheet, Patel Engineering (PATELENG) FY19
  profit and loss (= FY18: revenue 2,274.55 Cr both years, 11 of 11 lines within 0.01), Ekansh Concepts (531364) FY25 balance sheet (13 of 14
  lines; investments 27.05 against 29.25 Cr with total assets unchanged at 112.97 Cr, which cannot balance). Tests: `test_near_copy_periods.py`.
- DHANUKA's FY26 = FY25 (revenue 2,035.15 Cr, profit 296.96 Cr) is an exact copy, already served blank by #907 ("Same figures as FY25").

### 3d. Balance-sheet years in the wrong unit (rule 4, 22 Dec 2026)

- Read as in 3c. 52 balance-sheet years of 24 companies are scaled up together, every line of the year (so nothing inside the year disagrees):
  Everest Organics (524790) FY19-FY21 total assets 1.07 to 1.35 crore crore against 178-240 Cr since; Lotus Chocolate (LOTUSCHO) FY19-FY22 21-27
  lakh Cr against 15-276 Cr; Tamilnadu Telecommunication (TNTELE) FY20-FY24 about 18,000 Cr between 20.63 and 16.71 Cr; also 506543, 512297,
  512485, 513502, 519574, 524400, 524624, 530795, 531015, 531260, 531300, 531444, 531841, 539760, 539788, 540269, 542599, 542931, AJOONI,
  BLUECHIP, UNIVAFOODS. They made receivable days of millions (531444: receivables 3,62,802 Cr on revenue of 0.03 Cr).
- Done (`backend/finlit/normalize/sanity.py` rule 4): the latest year and the years within 5 times its total assets are the anchor (at least
  two, so the latest year is never itself judged); a year 300 times above it or more is withheld ("Balance sheet about 900 times the years
  beside it; being checked") unless its revenue grew with it. A year far below is never judged: a shell that later grew has real tiny years
  (507946: 0.02 Cr, then 109 Cr). Elitecon (latest 1,963 Cr after 250.94 and 4 Cr) is not judged: its latest year has no partner year.
  Applied where reports are built (snapshot), served (store.get_section) and read for fact files. Tests: `test_de_days_bs_checks.py`.

### 3e. Days figures over ten years (22 Dec 2026)

- Nk Industries (NKIND): receivables 1,620.56 Cr against revenue of 12.45 Cr, 47,512 days; Globus Constructors (526025): 86,688 days on FY24
  revenue of 0.04 Cr. After rule 4, 466 company-years of 175 companies are over 3,650 days, 345 of them on revenue under 1 Cr.
- Done (`backend/finlit/snapshot.py` _days_bound): debtor, inventory and payable days and the cash conversion cycle over 3,650 days are not
  shown, with the reason, in the latest figure and in each year of their history. The fact files' own receivable and inventory days are worked
  out by PR #2084 (task #862, another session's), reported to the coordinator with the same suggestion.

### 3f. Debt / equity against the company's own balance sheet (22 Dec 2026, the coordinator's decision of 01:20 UTC)

- Tega Industries (TEGA): debt / equity 3.59 beside a March 2026 balance sheet with cash 1,163.89 Cr against borrowings 317.61 Cr (own 0.09).
  The provider's figure is its trailing one ("TTM"), on the latest balance sheet it holds; its TTM interest cover is 1.12 and ROE -2.23, which
  fits a large debt-funded purchase after March 2026. So it is NOT replaced: 66 companies differ from their latest year's own figure by more
  than 0.5 and 2 times, and for many the provider's later figure is the true one today.
- Done (`backend/finlit/snapshot.py` _de_checks): the provider's figure stays with a note naming both periods and both figures; a provider
  figure below zero (its equity below zero: NDTV -19.27 against own 1.45 on equity of 128.26 Cr) is not shown, with the reason and the March
  figure; underwriting insurers (our taxonomy's Insurance industry: CANHLIFE, GICRE, GODIGIT, HDFCLIFE, ICICIGI, ICICILIFE, LICI, MFSL, NIACL,
  NIVABUPA, SBILIFE, STARHEALTH) show none, with the reason. Excluded: MEDIASSIST, in the same industry but a third-party administrator of
  health claims, not an underwriter; its debt / equity is shown as for any company (snapshot.NOT_UNDERWRITERS).
- Stored reports pick all of 3d-3f up when they are next rebuilt (rule 4 also at once on every read of a financials section); nothing is
  rebuilt early (no version change).

### 3h. One place for every fault (22 Dec 2026)

`backend/finlit/normalize/faults.py` faults_of(financials, ratios) lists every fault class above for one stored report, through the same
functions that serve each one blank or noted (copy, near_copy, unit_slip, negative_revenue, no_sales, total_only, stale_quarters, unit_slip_bs, missing_year,
days_over_bound, de_not_shown, de_two_periods; since 23 Dec also de_vs_statements and borrowings_negative), so the deep-report audit imports the rules rather than a copy of a list. The lists of the read
of 22 Dec 2026 (00:50-01:20 UTC, every stored report) are kept as read in `docs/data-faults/2026-12-22-lists.json`. COCKERILL in its
one_missing_year list is a changed year end (March 2023, then December 2024), not a missing year.

### 3i. Debt / equity against the statements, and the latest year in the wrong unit (23 Dec 2026, found by A3-odd-2)

- Read live on 23 Dec 2026 06:25-06:44 UTC: the screener universe (the served debt / equity) and every stored report (3,771) through the batch
  route. The lists are kept as read in `docs/data-faults/2026-12-23-de-lists.json` (key `de_vs_statements`: [symbol, stored D/E, own D/E,
  year], read by A3-odd-2's stored_faults check "own_de").
- **Navneet Education (NAVNETEDUL)**: FY26 stored at about one hundredth of FY25, the balance sheet (share capital 0.44 against 44.24 Cr, total
  assets 25.66 against 2,353.87) and the profit and loss (revenue 17.21 against 1,785.72), while its quarters are in crore. Rule 4 never judges
  the latest year, and rule 1 needs EPS for an edge year, which Navneet lacks. Three more the other way, about 100 times: East Coast Steel
  (520081: capital 539.65 against 5.40, revenue 1,681.87 against 15.52, for a company worth 9 Cr), Hittco Tools (531661: balance sheet only)
  and Team24 Consumer (500458: balance sheet only). Done (`sanity.py` rule 4b): the latest year is withheld when its share capital, total
  assets and equity are each 40 to 250 times the year before's (or 1/250 to 1/40), all the same way; the same year's profit and loss is withheld
  too when its revenue is in the same band. Exactly these 4 years are caught across the stored reports. Applied where reports are built and on
  every read of a financials section.
- **NDTV**: its note was right. The provider's figure (-19.27) is on its latest balance sheet (after March 2026), and NDTV's own quarters since
  March lost 144.91 Cr against March equity of 128.26 Cr. The note now says so. Of the 10 stored reports with a provider debt / equity below zero
  beside positive March equity, 7 are explained this way. For Ajwa Fun World (526628), which made money, and Cadsys, with no quarter held since
  March, the note no longer says the provider's equity is below zero: "the results since do not explain a fall below zero".
- **Borrowings below zero** as the provider sends them (Krishanveer Forge 513369: -1.14, -3.42, -1.81 Cr; also 524210, 544437, SPEB): no
  debt / equity is shown, with the reason; faults_of lists `borrowings_negative`.
- **No borrowings line**: the note no longer prints "borrowings Rs 0.00 Cr" for a year with no borrowings line (unknown is not zero; 11
  companies, `own_de_unknown_no_borrowings_row`).
- **The provider's figure against the latest year's own** (MPS 0.00 against 40.25 / 596.33 = 0.07; Kokuyo Camlin 0.00 against 0.08; Repro
  India 0.02 against 0.47): 314 companies, 0.05 or more apart and more than twice the other (or one of them 0). The provider's latest is its
  trailing figure on its latest balance sheet, which FinLit does not store, so it is not replaced: 50 equal an earlier year's own figure
  exactly (`de_equals_earlier_year`: a stale ratio, e.g. 500360 0.34 = its FY25), 34 are a provider 0.00 beside borrowings, and the rest are
  most likely the later balance sheet (Repro's Jun 2026 quarter carries a 128.56 Cr one-off). Our ingest keeps a missing figure missing
  (`normalize/common.py` to_number), so the zeros are the provider's. faults_of lists `de_vs_statements` with both figures; the member-facing
  note stays the 3f one (over 0.5 and 2 times).
- Tests: `test_de_faults_899.py`. Stored reports pick up the debt / equity notes on their next rebuild; rule 4b applies at once on read.

### 3j. Other income shown as Revenue (rule 2b, task #940, 27 Dec 2026)

- What was wrong: `statements._revenue` fell back to total income for every company whose results state revenue from operations as zero (the
  fallback was meant for insurers), so its Revenue was its other income. STCINDIA FY26: its results filing states revenue from operations 0.00 and
  other income 9,622.81 lakh; FinLit showed Revenue 96.22 Cr, and "up" or "down" from it. Read over all 5,135 stored reports on 27 Dec 2026: 558
  companies, 1,177 yearly and 2,007 quarterly figures; 174 in the latest year, 161 in the latest quarter. This is also point 1 (a) above.
- Now: 0 when the results state zero; blank, "the filing states no revenue from operations", when they state none (one company, Infomedia). Total
  and other income are not touched. Insurers and banks keep their own lines. Every margin, price to sales and revenue growth rate from or to such
  a period is blank with "not meaningful without revenue from operations", and the page, its server text, the PDF and FinLit AI say that the
  company had no revenue from operations and what its total income was.
- A year or quarter whose income was nil as well was blank; its stated zero is now shown as 0 too (478 yearly and 1,271 quarterly figures).
- A report stored before is corrected on every read from its own lines (`sanity.no_sales_columns`: the operating profit was always worked out from
  the stated revenue, so it proves the zero). Its ratios and key figures are worked out when it is built: `python -m finlit.worker queue-no-sales
  --go` puts only the reports concerned on the low queue, once (docs/JOBS.md).
- Left alone: figures of 0.01 Cr, where rounding alone can make the three lines equal (the next build settles them from the raw rows).

### 3k. The second source's total income shown as Revenue (rule 2c, task #944, 27 Dec 2026)

- What was wrong: Upstox's income statement names its total income "revenue". `upstox.income_rows` stored it as revenue from operations. Read over
  all 5,135 stored reports: 980 companies with 2,110 years, 188 with 346 quarters; 204 in the latest year. Lenskart FY25: 7,009.28 Cr, of which
  356.76 is other income.
- Now, when a report is built: a YEAR takes its revenue, other income and expenses from the `full_statement` of the same answer, if its lines add up
  and its total is the summary's (`upstox.full_income`; against our own statements on 49 years of 12 companies, from the source's public pages:
  revenue 49 of 49 equal). The live answer had not been seen: `python -m finlit.worker second-income-proof` looks at it once. A QUARTER takes the
  company's own results filing when total income and net profit are both equal (`resultsread/store.same_quarter`).
- Otherwise, and for every report stored before: the figure is the period's total income, in its own row, and the revenue is blank, "the second
  source gives total income only; revenue from operations is not known". Never "no revenue". No growth between the two kinds.
- For insurers the two are one line, so their years stay.

### 3l. A bank's exceptional items were blank (task #941, 27 Dec 2026)

- What was wrong: the provider names them `exceptionalItems` on a bank's row; `statements.py` read only `exceptionalItemsBeforeTax`. So the line was
  blank for every bank, and its other lines did not reach its profit before tax. Read over the 39 banks with a report on the live site on 27 Dec
  2026: 40 periods (22 years, 18 quarters) of 14 banks do not add up by more than 1 crore (`docs/data-faults/2026-12-27-bank-exceptional.csv`).
- The sign: banks print the line in two ways. Kotak's results for April to June 2024 print a gain of 3,803.40 crore and "7-8+9" (it is added); State
  Bank's print the pension cost of 7,100 crore of October to December 2023 as a plain figure too. So `statements.bank_exceptional` takes the size
  from the provider and the sign from the bank's own lines: the one that makes total income less expenses and provisions reach the profit before tax,
  to a crore, with or without the share of associates. When neither does, or both do (a very small figure), the line stays blank, the table names
  the period and the reason (`notFilled`), and the profit check, the one-off table and FinLit AI's answer say it where they said "No exceptional items".
- Of the 22 years, 19 equal a published exceptional item to the last figure: 16 read in the bank's own report or filing, 2 in the press (Indian Bank FY26, Kotak FY26), 1
  probable, seen only in a search result (J&K Bank FY22). HDFC Bank's three
  do not: the gap of FY24 is its minority interest of 1,384.46 crore, which the provider seems to take off the profit before tax. Such a gap stays, and the line
  stays blank.
- A company that is no bank is unchanged: the second name is read only on a row in the banks' format, and only when the first name is absent.
- The readers use the row once each: the profit without one-offs (`outlook/model.adjust_profit`, `lib/dupontDeep.ts`, `lib/profitReality.ts`), the walk
  from revenue to net profit (`stock/plBridge.ts`, where the gap stood as "Other items"), the one-off flags and FinLit AI's answer on other income. None
  had worked the figure out for itself, so nothing is taken out twice. Operating profit never held it.
- A stored report is right once it is built again: `python -m finlit.worker bank-exceptional` names every changed figure first, `--go` queues the banks.

| Year | Gap in profit before tax | Published | Row after (blank before) | Source |
|---|---|---|---|---|
| AUBANK FY24 | -76.80 | 76.80 (cost) | -76.80 | annual report 2023-24, pages 131 and 321 |
| AXISBANK FY23 | -12,489.82 | 12,489.82 (cost) | -12,489.82 | annual report 2022-23, pages 111, 243 and 345 (total exceptional items) |
| BANKINDIA FY26 | -518.80 | 518.80 (cost) | -518.80 | NSE filing of 29 Jul 2025, consolidated, quarter to Jun 2025: -5,188,000,000 rupees |
| CANBK FY22 | -1,354.90 | 1,354.90 (cost) | -1,354.90 | BSE filing of May 2022, consolidated, line 9 (7-8-9) |
| CENTRALBK FY22 | -544.52 | 544.52 (cost) | -544.52 | BSE filing of May 2022, line E: 54,452 lakh |
| CENTRALBK FY26 | 84.85 | 84.85 (gain) | 84.85 | NSE filing of 30 Apr 2026, consolidated: 8,485 lakh |
| FINOPB FY26 | -4.39 | 4.39 (cost) | -4.39 | NSE filing of 29 Apr 2026: 439 lakh (7-8-9) |
| HDFCBANK FY24 | -1,384.46 | none found | blank | not exceptional: 1,384.46 is the year's minority interest (results filed with the SEC, 20 Apr 2024) |
| HDFCBANK FY25 | -2,647.92 | none found | blank | no published exceptional item found; probably the minority interest as in FY24, not confirmed |
| HDFCBANK FY26 | -3,193.49 | none found | blank | no published exceptional item found; probably the minority interest as in FY24, not confirmed |
| IDFCFIRSTB FY19 | -2,599.35 | 2,599.35 (cost) | -2,599.35 | results filing of 10 May 2019, consolidated, page 10: 2,59,934.67 lakh |
| INDIANB FY26 | -766.59 | 766.59 (cost) | -766.59 | Business Standard, 24 Jul 2025, consolidated |
| J&KBANK FY22 | -270.00 | 270.00 (cost) | -270.00 | the year's column of the bank's results of Oct 2022, seen in a web search only (probable, not opened) |
| KOTAKBANK FY25 | 3,803.40 | 3,803.40 (gain) | 3,803.40 | the bank's results table for Jun 2024, consolidated, line 9 (7-8+9) |
| KOTAKBANK FY26 | 367.79 | 367.79 (gain) | 367.79 | press on the FY26 results (Whalesbook) |
| SBIN FY19 | 466.48 | 466.48 (gain) | 466.48 | annual report, consolidated accounts 2019-20, previous year |
| SBIN FY20 | 5,781.56 | 5,781.56 (gain) | 5,781.56 | annual report, consolidated accounts 2019-20 |
| SBIN FY21 | 1,367.27 | 1,367.27 (gain) | 1,367.27 | annual report, consolidated accounts 2020-21 |
| SBIN FY22 | -7,418.39 | 7,418.39 (cost) | -7,418.39 | annual report, consolidated accounts 2021-22 |
| SBIN FY24 | -7,100.00 | 7,100.00 (cost) | -7,100.00 | annual report, consolidated accounts 2023-24 |
| SBIN FY26 | 3,026.57 | 3,026.57 (gain) | 3,026.57 | NSE filing of 8 May 2026, consolidated: 3,02,657 lakh |
| UNIONBANK FY20 | -2,509.98 | 2,509.98 (cost) | -2,509.98 | the bank's notes to accounts, Mar 2020 |

The provider's own figures are not in this table: they are on the server only, and the command lists them.

### 3g. Recorded, not changed here

- NMDC: the provider holds no FY25 row (FY24, then FY26); the stored report was built on 13 Dec 2026, before the unbroken-run rule (#1841), and
  on its next rebuild shows FY26 alone. A refill of FY25 needs the provider.
- Kirloskar Oil Engines (KIRLOSENG): receivables 5,311.91 Cr in FY24, 695.86 Cr in FY25, while revenue grew; most likely the lending
  subsidiary's loan book (Arka Fincap) counted as receivables until FY24 and not after. Not a unit slip; recorded for the data team.
- Sandur Manganese (SANDUMA): FY19 then FY23-FY26; the unbroken-run rule (#1841, 20 Dec 2026) covers it; the stored report (19 Dec) is older
  and is rebuilt on its next refresh.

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
