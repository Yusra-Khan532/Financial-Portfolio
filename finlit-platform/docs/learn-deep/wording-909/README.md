# Wording PR: internal names out of the deep reports (task #909)

The coordinator's rules of 27 Dec 2026. Every changed sentence is in `changes.jsonl`, one line per sentence:
`{doc, where, old, new}`. There are 6,353 pairs across 268 reports. `where` is the section key and field, or `aspects.<id>.reason|evidence`. Text is plain, with tags removed.
In each report the method's "Not covered here" line and its aspect's reason change together, so most such sentences appear twice.

## What changed

| Before | After |
|---|---|
| the team's (dated) pack / the pack / (team's pack, date) / the team's figures | where every figure in the sentence is on that FinLit page as served: "FinLit's <level> page", linked on its first mention. Otherwise "FinLit's figures of <date>" (no link), or "FinLit's notes of <date>" when the sentence has no figure. A date always goes with it. |
| the fact file / the fact builder / FinLit's file(s) | "the data behind this report", "this report's data of <date>", "FinLit holds …", "FinLit's data …" |
| "…: from aggregate.x / results_top / docs/learn-deep/…, which FinLit's data for this report does not hold yet; the fact builder adds it when FinLit holds it." | "…: FinLit doesn't hold this yet." |
| FinLit's KPI registry does not cover X yet (UPGRADE-PLAN layer L1a) / the Industry KPI registry is not built | "FinLit does not yet hold the operating measures for X". Checked live (below). |
| (task #763 …), the filings work of task #763, (plan A5) | removed, or "FinLit's reading of company filings" |
| were not stored (on FinLit / in FinLit's copies) when this report was built / the fact file was built | "were missing from FinLit's data when this report was written" |
| From the company's results call; the registry has not read it | "From the company's results call; FinLit has not found it in a filing yet" |
| …, so FinLit's data shows no trend for it | "…, so no trend is shown for it" |
| FinLit holds no RBI / FBIL rupee or interest-rate series | "This report was written without the RBI policy rate and the rupee's reference rate, both on FinLit's India economy page" (linked outside the method and the aspects) |
| FinLit holds no copper / aluminium / crude price series | names those prices as on FinLit's India economy page; other commodities stay as written |
| FinLit holds only N … (no date) | "When this report was written, FinLit held only N …" |

## Checks behind it (27 Dec 2026)

- **Page figures.** Since task #890 step e, a deep doc's Quick view is built from the deep report itself. So the team's own page text for that doc is not served anywhere. The independent part of the served page is its live blocks: At a glance, What changed and Sources, built from FinLit's data.
  - Each page sentence with figures was checked against those blocks, as served on `/api/learn/doc?path=…&view=quick`. 80 docs were read, one request every 16 s.
  - Results: 51 found, 363 not found, 700 with no figure. These count the method's lines and the aspect reasons separately.
  - No page shows a different figure for the same item. Three possible cases were checked and are not conflicts:
    - Bajaj Finserv and Bajaj Holdings: ₹4,751 Cr is the two holding companies' shareholders' profit, 2,758 + 1,993. The page shows Finserv's consolidated profit, ₹5,952 Cr, which includes minority interests.
    - Oracle Financial Services: ₹1,716 Cr is products revenue. The page shows total revenue, ₹1,907 Cr.
- **India economy page.** `/api/macro` was read on 27 Dec 2026. It carries:
  - the RBI repo rate, 6.00% (in force);
  - the FBIL reference rates of 24 Dec 2026;
  - Brent crude, daily (U.S. EIA);
  - copper, aluminium and US natural gas, monthly (World Bank);
  - CPI and WPI.
- **KPI registry (rule 12).** `/api/kpi-registry/industry/<name>` was read for the 88 registry industries the reports name, one request every 16 s.
  - 1 industry serves enough quarters for the chart: General Insurance. No report says FinLit lacks its measures.
  - 15 hold a few values. Their 70 sentences are dated: "FinLit did not yet hold … when this report was written".
  - 1,264 sentences stay as written. Nothing is held yet, so they are still true. 4 more name an industry the registry places in no table, and stay too.
  - 6 sentences on Gas Transmission/Marketing could not be checked: the route returns 404 for a name with a "/".
- **Only N held.** Sentences with no date are dated. One was checked against storage instead: Lalithaa Jewellery Mart still has only Jun and Sep 2026 quarters (`/api/batch/stocks/financials`, 27 Dec 2026), so its present tense stays.
- **Figures kept.** In every pair, the figures are unchanged (numbers outside dates and internal tags) and every date is kept. Dates are only added. No link is lost. The only links added are to `/macro` and to the reports' own pages.

## Guards

- `scripts/deep_report_audit.py` `internal_words`: a report fails if its text names an internal source outside a quotation.
- `tests/test_learn_wording_909.py`: no report holds one; the audit rule catches each; every pair keeps its figures and dates; the generator writes none for members.
- `finlit/learn/autowrite/sections.py`: the strings members read use the same words.
