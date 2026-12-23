# Industry facts for the new aspects (task #888, UPGRADE-PLAN.md L1, A13)

The per-industry blocks the fact builder (`backend/scripts/deep_report_facts.py`) adds to each fact file. Each comes from what FinLit already
stores, through a public read-only route in `backend/finlit/industry_facts.py`. Every route takes `level` (macro_sector, sector, industry or
basic_industry) and `name` (NSE's name at that level). A company with no figure is listed with its reason and never counted as 0. When the
route cannot answer, the block records why, so the report says so. Every block describes what the filings show; none of them is a
recommendation.

| Block | Route | From |
|---|---|---|
| `ownership` | `/api/industry-facts/ownership` | the stored shareholding patterns and ownership structure (promoters, FII, DII, retail, pledge) |
| `fpi_flows` | `/api/flows/sectors` | NSDL's fortnightly FPI report, by sector only (said as the sector's figure) |
| `insider` | `/api/industry-facts/insider` | insider (Form C) and SAST (Regulation 29) filings read by task #820 |
| `esg` | `/api/industry-facts/esg` | the BRSR in each annual report (`docs/finlit-ai/ESG-BRSR.md`) |
| `guidance` | `/api/industry-facts/guidance` | the management promise tracker (D3, task #839: `ask/promises.py`, table `promise_claims`) |

## Guidance against what followed (step e, 23 Dec 2026)

The plan's words are "guidance given in filings and calls vs the results that followed (from D3's promise tracker)". The tracker already
reads each checked call article's guidance and margin points by rules, as a measure, a range and a period. It sets each against the company's
reported quarters, and rebuilds every night. This block reads its claims and reads nothing afresh. No model is asked.

`GET /api/industry-facts/guidance?level=industry&name=<NSE name>[&days=400]` gives, over the calls filed in the last `days` (30 to 800):

- **Counts:** `byVerdict` counts the industry's claims by verdict:
  - in line: inside the range, or within 1 point of a single figure;
  - above or below: outside the range, with the reported figure;
  - not reported yet: the period's quarters are not all out. The quarters so far are shown, never extrapolated;
  - not measured: a statement FinLit's quarterly figures cannot check.

  `checked` is the number set against a reported figure. `byMeasure` gives the counts per measure: revenue growth year on year, the
  operating (EBITDA) margin, net profit growth.
- **Rows:** `rows` lists the newest claims first, at most 60 (`rowsShown`); the counts cover every claim. Each row has the company, the
  call's date, the page, the point in management's words, its checked quote, the range, the period, the verdict, the figure reported and its
  quarters, and the link to the transcript.
- **Companies without a claim:** `without` lists each one, with the reason: no guidance point with a figure in a checked call article of the
  period.
- **Dates:** `checkedAt` is when the tracker last rebuilt these companies' claims.

**Words:** the block only describes. A claim is "in line with", "above" or "below" what management said, never kept, missed, broken or beaten,
and nothing judges the company. A test checks the words.

The fact file's `guidance` block is the route's answer, with its `status` and `source`. `deep_report_facts.py --refresh guidance` adds it to
an existing fact file without changing anything else.
