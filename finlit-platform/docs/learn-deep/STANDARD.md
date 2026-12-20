# FinLit Learn: the deep sector report standard (task #754, 18 Dec 2026)

Why: the owner's brief of 18 Dec 2026. FinLit AI should answer from deep, well-structured documents that a reader can open and study, the way a long-form sector report reads. The team's pack v44 Full reports have the figures (10-11 tables each) but little explanation: growth drivers 30-55 words, risks 19-41, outlook 51-79 (measured from `finlit/learn/data/docs.jsonl.xz`, 18 Dec 2026). A deep report keeps the figures and adds the analysis around them.

A deep report replaces an industry's Full report (`?view=full`) in place: same address, same page, same access rules. Its file is `backend/finlit/learn/data/deep/<doc_id>.json`, in the pack's own shape (`finlit/learn/pack.py`). The Quick view stays the pack's.

## How a report is made
1. **Facts:** `python scripts/deep_report_facts.py <doc_id>` writes `docs/learn-deep/facts/<doc_id>.json`. It holds FinLit's own data for the industry (every company's size, valuation, ratios and returns; the last five quarters and five years of the largest 25, with other income and total income; sums, medians, shares and growth rates already worked out), plus the text of the doc's current Quick view and Full report. That text is the team's analyst-written pack v44, with dated official figures and company statements. Since task #766 it also holds `measures` (what each results line means for this industry, in the words the report uses), `aggregate.split` (the industry by NSE's basic industry, the classification the nightly figures and the sub-industry docs use, with a "Not classified" row, adding up to the total), each company's P/E on the report's basis (`pe_ttm`, with `pe_stored_differs` naming where the screener's stored P/E differs by more than 2%), and `aggregate.overlap` where a company is inside another's results. `--prices-from <old facts>` refreshes the results and measures while keeping the prices of the day a report was written.
2. **Writing:** the report is written from that file only. **A number may appear only if it is in the fact file**, as a value, a display text or inside the pack text. Nothing comes from memory, another website or a guess. A useful number that is missing is added to the fact builder first.
3. **Live figures (task #764, plan A5):** `python scripts/deep_report_live.py backend/finlit/learn/data/deep/<doc_id>.json --write --report out.txt` (add `--fresh` after changing a marked report's words or fact file) marks every figure that moves with share prices (see "Live figures" below). Read `out.txt`: it lists the figures it did not mark and the ranking sentences it kept as written; mark by hand any it missed (the converter is careful, not complete).
4. **Audit:** `python scripts/deep_report_audit.py backend/finlit/learn/data/deep/<doc_id>.json` must print PASS. It runs:
   - the site's own pre-publish checks on every section;
   - the depth rules below;
   - the number check: every figure is traced to the fact file;
   - the live figure check: every mark can be filled, and filled with the fact file's figures it reads exactly as written.
5. **Review:** the team reads the pilot reports before the roll-out.

## Levels: macro sector, sector, industry, sub-industry (task #776, plan A3)
The 227 docs A3 makes deep are every Learn doc with a Full report: 12 macro sectors, 22 sectors, 57 industries and 136 sub-industries (NSE's basic industries). The order they are written in, and which A3 session writes each, is `A3-RANKING.md` (made by `scripts/deep_report_rank.py`).
- **Which companies:** one rule, `finlit/learn/groups.py`, read by the fact builder, the nightly live figures and the ranking: the companies FinLit's classification table (`company_classification`, NSE Indices July 2023) places in the doc's group (macro sector, sector, industry, or industry and basic industry). A sub-industry report never reads its parent industry's figures. The fact file's `group` names the level; call the group by its word ("the sub-industry", "the macro sector").
- **The split** (`aggregate.split`) is by the first level down that holds two or more labels: a macro sector by sector (Financial Services, a single sector, by industry), a sector by industry, an industry by sub-industry; a sub-industry has none. Its rows add up to the total, "Not classified" included.
- **Banks beside other companies** (Financial Services): each result item marked `lender` is a bank, whose revenue is its interest earned and whose operating margin is over total income; the quarter's sums add each company's own first line (`measures` says so) and the method says what a bank's revenue is (the audit checks it).
- **KPIs from filings** are per industry (task #763): industry and sub-industry reports carry the ones of their companies; macro sector and sector reports point to their industries' reports.
- **Twins:** a macro sector and a sector, or a sector and an industry, can hold the same companies (Financial Services, Healthcare, Energy and Oil, Gas & Consumable Fuels, Information Technology, Telecommunication, FMCG, Power, Services, Realty, Construction). The wider report leads with the economy-wide picture and splits by the levels below; the narrower one goes into its businesses' operating detail. Neither copies the other's text.

## Sections (in this order; `key` · title · access · least words of prose, tables not counted)
| # | key | Title | Access | Prose | What it holds |
|---|---|---|---|---|---|
| 1 | key | Key highlights | free | - | 6-8 bullets, each one fact with its number and period |
| 2 | overview | The industry today | free | 300 | What the industry does, its shape (how many companies, combined value, how concentrated), the operating environment; a table: indicator · latest · date · what it means |
| 3 | demand | Demand and market size | paid | 300 | Where demand comes from, by segment, with the dated official figures; a table |
| 4 | money | How companies here make money | paid | 300 | The business model and its economics, with a worked example: one large company's latest quarter from revenue to operating profit to net profit, figures from the fact file |
| 5 | quarter | The latest quarter in numbers | paid | 300 | The quarter's sums and growth (year on year and on the quarter before), how many grew and fell, what explains the spread; a table |
| 6 | peer | Scale and peers | paid | 150 | The peer table (largest 15-20 companies: value, P/E, P/B, ROE, ROCE, operating margin, sales growth, 1 year) and what it shows |
| 7 | profit | Profitability and margins | paid | 250 | Five quarters of operating margin and profit for the leaders; who widened or narrowed and why, as reported; a table |
| 8 | bs | Balance sheet and quality | paid | 250 | Industry-specific: deposits, loans and bad loans for banks; debt, ROCE and cash conversion for others; a table |
| 9 | drivers | Growth drivers | paid | 400 | 4 sub-headings (`<h3>`), each 80-130 words with its evidence |
| 10 | policy | Policy and regulation | paid | 200 | The dated rules and measures that matter; a table: measure · date · who it affects |
| 11 | val | Valuation in context | paid | 200 | Medians and ranges, how the leaders compare with their own growth and returns. Describe only: never "cheap", "expensive", "attractive" or "undervalued" |
| 12 | risk | Risks and who is most exposed | paid | 300 | 5 sub-headings, each 60-90 words: the risk, why it matters, which companies are most exposed per the data |
| 13 | watch | What to watch next | paid | 150 | The numbers and dates that will show where the industry is heading; a table: indicator · why · when. Never a forecast |
| 14 | cos | Company snapshots | paid | 1000 | The 12-15 largest companies, each an `<h3>` and 70-110 words: what it does, its latest quarter, its ratios, what stands out; ends with a link to its company report |
| 15 | faq | Questions people ask | free | - | 6-8 questions in `<details><summary>`, each answered in 2-4 sentences with a figure |
| 16 | gloss | The terms used here | free | - | `<dl>` of 8-12 terms |
| 17 | meth | Method and sources | free | - | What the figures cover, their dates, FinLit data, and the official sources with links (official hosts only, `finlit/learn/checks.py` OFFICIAL) |

Whole report: at least 5,000 words of prose (about 5,500-7,000 is the aim) and at least 8 tables.

## Writing rules
- **Lead:** every section has `lead`, a one-line answer of at most 45 words that states a fact with a number. It does not describe the section ("This section shows…" fails the check).
- **Describe, never advise.** No buy / sell / hold / accumulate / avoid / target / "best" / multibagger / top pick, and no rating words. `finlit/learn/checks.py` CALLS holds every pattern. Write "trades at 40.9 times earnings, above the industry median of 27.9", never "looks expensive".
- **Every figure has its period:** "Jul-Sep 2026", "FY26", "as of 11 Dec 2026". A quarter label in the fact file names the quarter's last month (Sep 2026 = Jul-Sep 2026).
- **Every median and count names its group.** The fact file's medians and rose/fell counts cover the companies worth ₹100 Cr or more (`aggregate.scope`, `companies_100cr_plus`), each median over those with the figure (`with_pe`, `with_return_1y`): write "across the 84 companies worth ₹100 Cr or more with a profit", never "across the industry".
- **Never guess a cause.** When two figures disagree and the data does not say why, say they disagree; never offer a likely reason.
- **Indian style:** ₹ crore with Indian grouping (₹3,59,361 Cr), percentages to one decimal, multiples as 40.9×.
- **Plain English:** short sentences; explain each term the first time it is used.
- **Never names, quotes or imitates another research site.** The text is FinLit's own.
- **HTML only from the site's allowed tags** (`finlit/learn/sanitize.py`): p, h3, h4, ul, ol, li, b, em, small, table, thead, tbody, tr, th, td, caption, details, summary, dl, dt, dd, a, span, div, br.
  - Tables: `<div class="kd-tw"><table class="kd-t">`, number cells `class="kd-r"`, a rise `<span class="kd-up">`, a fall `<span class="kd-dn">`.
  - Company links: `<a class="kd-lk2" href="/stocks/SYMBOL">Name</a>`.
- **File shape:**
  - top level: `{doc_id, path, title, level: "industry", view: "full", eb: "Industry · Deep report", sub, as_of, reviewed: null, facts, type: "full", questions: [3 questions], sections: [...]}`;
  - each section: `{no, key, title, short, access, layer: "quarterly", lead, body_html, blocks: [], lenses: [], words}`;
  - `words` is the section's prose word count.
  - `lenses` tags each section for the Full report's "Read as" row (the readers: new, long, active, analyst, fund; "all" on the highlights). The pilot uses one fixed map, written by `scripts/deep_report_lenses.py`:
    key all, long, active, analyst, fund, new · overview new, long, analyst, fund · demand long, analyst, fund · money new, long, analyst · quarter active, analyst, fund, long · peer analyst, fund, long · profit long, analyst, new · bs fund, long, analyst · drivers long, analyst, fund · policy long, analyst, active · val long, fund, analyst · risk long, fund, analyst, active · watch active, fund, long · cos long, fund, analyst, active · faq new, all, long · gloss new, analyst · meth analyst.
- The page adds the disclaimer itself: "Information only, not investment advice."

## Bases and sums (task #766, the team's comparison of 18 Dec 2026)
Every mistake the team found came from a figure whose basis the fact file did not name, or a sum nobody checked. Each now has its source fixed and an audit rule (`scripts/deep_report_audit.py`, "Bases and sums") that fails the report if it comes back:
- **Name each measure with the fact file's `measures` words.** A bank's "revenue" is its **interest earned**; fees, commissions and treasury income are in **other income**; **total income** is both (HDFC Bank, Jul–Sep 2026: interest earned ₹95,132 Cr, total income ₹1,29,359 Cr). Never "revenue (interest plus other income)". A bank's operating profit is before provisions and tax and includes other income, so its operating margin is over total income. The method says what revenue is.
- **Net profit is "attributable to shareholders"** (consolidated, after minority interests; the basis EPS is quoted on). Say so in the method and at the report's first profit figure. A company's own release may give another figure (standalone, or before minorities); quote it only with its basis.
- **One P/E basis:** the market value over the last four quarters' profit attributable to shareholders, from continuing operations where a quarter had a material discontinued gain or loss (task #770) (`pe_ttm`, marked `c:SYMBOL:pe_ttm:1`; the median `a:median_pe_ttm:1` over `with_pe_ttm` companies). The method names it. The screener's stored P/E (`pe`) can be the data provider's own, of its own date (task #770), so a deep report never quotes it or marks it. The median counts only companies with four quarters of results in FinLit's stored data: name the count.
- **A split adds up.** Splitting the industry (private, public, other banks) uses `aggregate.split`, all its rows, "Not classified" included; a table's count column and a paragraph's "N listed" figures add up to the total.
- **Nothing counted twice.** Where `aggregate.overlap` names a company inside another's results (Grasim Industries holds UltraTech Cement), every sum, share, top-5/top-10 and quarter total leaves it out (the nightly figures do the same, from the one list `finlit/learn/measures.py`); the method names it. The `_with_overlap` figures are never quoted as the industry's.
- **One date.** The page's date is the date of the figures it shows (the night's, else the written date); every "(prices of …)" and date mark is the fact file's date.
- **Charts and length (decided in task #766):** no charts yet (a chart is its own feature, with its own data and accessibility checks; proposed as its own task); length stays 5,500–7,000 words of prose (the pilot reports run 7,000–7,200 words of prose, 8,600–9,300 with tables), because the page already offers "Answers only · 2 min" and the Quick view for a short read.

### Deeper than the comparison's list (task #766, the owner's addition of 18 Dec 2026)
The team listed ten things another site's reports carry that FinLit's did not. FinLit never copies or extracts another site's text or figures; each item is a rule filled only from FinLit's own data, official data and the companies' filings, or it waits for that data. Status as of task #766:
| # | What | Rule | Status |
|---|---|---|---|
| 1, 6 | Per-company KPIs and operating figures (banks: CASA, GNPA, NNPA, PCR, CAR, credit cost; cement: volume, EBITDA per tonne; IT: constant-currency growth, deal wins, headcount; pharma: US/India, R&D; autos: volumes, EV share) | the fact builder copies `company_kpis` (task #763: each value with its document, page and quote) into `kpis`; where the fact file holds KPIs for an industry, the report carries a KPI table, each figure with its period and source document | **waits for #763** (PR #1732 open; its route needs a sign-in). The fact builder already asks for it and records `kpis.status` when it cannot read it; the audit warns when a fact file has KPIs and the report has no KPI table |
| 2 | Adjusted profit beside reported | only where a filing states the one-off (amount, quote, document, page); FinLit never works out an "adjusted" figure itself | rule in force; the pilot reports name one-offs only from the pack's dated company statements |
| 3 | Management commentary and guidance | quoted from a transcript or presentation with document, date and page, as "the company said"; never FinLit's forecast | rule in force; filled once A2/#763 keeps the passages with their page |
| 4 | A section on the industry's defining issue | one extra industry-specific section (`<h3>` sub-headings inside "Growth drivers" or "Risks", or its own section after "Policy"), chosen from filings and official data, with its evidence | rule in force for A3; the pilot's drivers and risks already carry each industry's main issue |
| 5, 8 | A regulation's estimated impact; cost sensitivity | only as history: "when X moved by Y in <period>, margins moved by Z", from FinLit's results data; never an estimate of what will happen | rule in force; nothing forecast in the pilot |
| 7 | More mid-size and new companies profiled | at least 15 company snapshots (all companies when fewer), and every company worth ₹10,000 Cr or more not profiled gets a line in a "the next largest" table (value, P/E, latest revenue growth, link) | rule for A3; the audit warns until then (measured on the pilot: Banks 6, Pharma 26 and IT 1 such companies without a line; Autos has 14 snapshots) |
| 9 | Segment outlook for the coming year | not as a forecast; allowed only as a table of what each company's management said about the next year, quoted and dated | rule for A3 (needs the commentary of item 3) |
| 10 | A contents panel down the side on desktop; share buttons | a page feature, not report text: proposed as its own task (the section bar already lists every section) | left to its own task |

After a deploy, `python scripts/deep_report_live_check.py` reads each deep report live as a visitor and compares its sections with its file (a held section is named); an administrator sees the held sections and the check results that hold them in `GET /api/admin/learn/held`.

## Live figures (task #764, plan A5, 18 Dec 2026)
The figures that move with share prices are not fixed text: each is marked, and every night FinLit fills it from its own stored scores (`finlit/learn/figures.py`, kept in the table `doc_figures`). The page, the crawler page and FinLit AI all read the same filled figures, and the stored text (`doc_section`) changes only when the words change, so a price move never makes a new section version.
- **What is marked:** a company's market value (₹ Cr), share of the industry's value, P/E (`pe_ttm`, task #766), P/B, dividend yield, 1-year, 3-month and 6-month returns and distance from its 52-week high; the industry's companies counted, total value, top-5 and top-10 shares, the medians of P/E, P/B, dividend yield and 1-year return, and how many rose or fell over the year; the date those figures are of; and a word that follows a figure's sign ("rose"/"fell").
- **What is not marked:** results (revenue, profit, margins, growth), balance sheets, official data and policy figures. They change when results or official data change, which is a rewrite of the words.
- **Marks:** `<span class="lv" data-lv="c:HDFCBANK:pe_ttm:1">16.8</span>` (a company: symbol, field, format), `<span class="lv" data-lv="a:median_pe_ttm:1">9.4</span>` (the industry), `<span class="lv" data-lv="w:c:HDFCBANK:return_1y:rose/fell">fell</span>` (a word), `<span class="lv" data-lv="d">17 Dec 2026</span>` (the date). Format: the decimals, then `g` for Indian grouping (13,48,510), `s` for a written sign (+9.4 / −10.8), `l` for lakh crore. The text inside is the figure as written; a figure the night does not hold keeps it, and its tooltip says "As written on <date>".
- **Ranking sentences stay as written, with their date:** a sentence whose meaning depends on the order of the figures ("the highest", "runs from … to …", "the largest by value is …", "below book") would be wrong the day the order changed, so its figures are not marked and it says the day they are of: "(prices of 17 Dec 2026)". The converter does this; check its list.
- **Counts must agree with the sentence:** a mark on "24 of 40 rose" is only placed when the count is the fact file's own `rose_1y` / `with_return_1y`.


## Study aids on the page (task #795, FinLit AI plan D12, 18 Dec 2026)
Every Learn doc page adds three aids, read from the doc itself in the browser (`frontend/src/learn/analyst.ts`, `Analyst.tsx`): "The terms in this
report" (from section 16's `<dl>`), "Explain this table" on every table and "Check what you read" (questions from the doc's tables and terms).
What this asks of a report: section 16 defines 8-12 terms as a `<dl>` (`<dt>` the term, with its short form in brackets where the text uses one:
"Net interest margin (NIM)", so a column headed "NIM %" is explained by it); a table's first column names the rows (company, group, quarter) and
each other column holds one measure in one unit; a total, median or "All ..." row is in bold or starts with All, Total, Median, Industry or
Overall, so it is never taken for the highest or lowest row; every table has a `<caption>`.
