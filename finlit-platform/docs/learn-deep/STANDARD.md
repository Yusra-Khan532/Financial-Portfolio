# FinLit Learn: the deep sector report standard (task #754, 18 Dec 2026)

Why: the owner's brief of 18 Dec 2026. FinLit AI should answer from deep, well-structured documents that a reader can open and study, the way a long-form sector report reads. The team's pack v44 Full reports have the figures (10-11 tables each) but little explanation: growth drivers 30-55 words, risks 19-41, outlook 51-79 (measured from `finlit/learn/data/docs.jsonl.xz`, 18 Dec 2026). A deep report keeps the figures and adds the analysis around them.

A deep report replaces an industry's Full report (`?view=full`) in place: same address, same page, same access rules. Its file is `backend/finlit/learn/data/deep/<doc_id>.json`, in the pack's own shape (`finlit/learn/pack.py`). The Quick view stays the pack's.

## How a report is made
1. **Facts:** `python scripts/deep_report_facts.py <doc_id>` writes `docs/learn-deep/facts/<doc_id>.json`. It holds FinLit's own data for the industry (every company's size, valuation, ratios and returns; the last five quarters and five years of the largest 25; sums, medians, shares and growth rates already worked out), plus the text of the doc's current Quick view and Full report. That text is the team's analyst-written pack v44, with dated official figures and company statements.
2. **Writing:** the report is written from that file only. **A number may appear only if it is in the fact file**, as a value, a display text or inside the pack text. Nothing comes from memory, another website or a guess. A useful number that is missing is added to the fact builder first.
3. **Audit:** `python scripts/deep_report_audit.py backend/finlit/learn/data/deep/<doc_id>.json` must print PASS. It runs:
   - the site's own pre-publish checks on every section;
   - the depth rules below;
   - the number check: every figure is traced to the fact file.
4. **Review:** the team reads the pilot reports before the roll-out.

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
