# Figure sources: one contract for every figure in a report (task #890, step c)

UPGRADE-PLAN.md layer L4: every figure in a report links to the filing page it came from, where the facts hold the document and page; where they
don't, the source and date show as text. Three sessions make figures, so all three use one shape and one helper, `backend/finlit/learn/sources.py`
(owner: A14). Agreed with the coordinator on 20 Dec 2026.

## The src shape
Every figure the fact builder emits can carry a `src`:

```json
{"doc": "HDFC Bank, results for Jul–Sep 2026",
 "url": "https://www.bseindia.com/xml-data/corpfiling/AttachLive/<file>.pdf",
 "page": 5,
 "date": "2026-10-18",
 "kind": "results"}
```

| Field | Meaning | Rule |
|---|---|---|
| `doc` | the document in plain words: who and what | required, at most 160 characters |
| `url` | where the document is | https only; never another research or market site (`NOT_A_SOURCE`); no fragment (the page goes in `page`) |
| `page` | the page that holds the figure | a whole number from 1, or null when not known; dropped when there is no url |
| `date` | the document's own date (filed, released, published) | an ISO day |
| `kind` | `results`, `presentation`, `annual_report`, `call`, `official`, `rating`, `filing` or `finlit` | defaults to `filing` with a url, `finlit` without |

`sources.check(src)` returns the cleaned src, or None when it would mislead. The figure is then written unmarked, never with a wrong source.

## Who does what
- **Fact builder (A13, #887 and #888):** `scripts/deep_report_facts.py` and `learn/nightfacts.py` add `src` to each figure they can trace. Company
  results take the company's results filing from FinLit's own filing feed (the exchange PDF and its date), with `page` once the page is known. The
  KPI registry rows take their filing, presentation or call with its page. Official series take their release (`kind: official`). The unlisted
  facts already hold `link` and `page` (docs/learn-deep/unlisted) and map straight to `url` and `page`.
- **Writers (A3-auto #862 and the session-written reports):** wrap the figure with `sources.mark(figure_html, src)`. It gives
  `<a class="fsrc" href="<url>#page=N" title="<label>">figure</a>`, or `<span class="fsrc" title="<label>">figure</span>` without a url. A live mark
  (`<span class="lv" ...>`) may sit inside; the nightly fill keeps working (tested). The report sanitizer keeps the mark as it is; links open in a
  new tab with `rel="noopener noreferrer"`.
- **Page (A14):** `frontend/src/learn/FigureSources.tsx` numbers each marked figure in a section, and lists its sources under the section as text:
  label, date, page, and a link where there is one. That covers phones (no hover) and screen readers.

- **Filing marks when a deep report is served (A14, 22 Dec 2026, `backend/finlit/learn/sourcemarks.py`):** a statement figure the report wrote
  without a mark gets one when its sentence names exactly one company of the report's group, exactly one period and the figure right after a
  statement word (revenue, profit, margin, EBITDA ...), and FinLit stores that company's results filing for that exact period. The mark links
  the exchange's own file (FinLit's kept copy `/filing/<id>/1` only when the filing history found the file gone, HTTP 404 or 410), and its label
  is "<company>: check in the company's results for <period>, filed <date>" (no page: the figure's page is not known). The figure's text is never
  changed; a figure already inside a mark or a live figure is left alone. The rules that keep a mark off another's figure (a group's total,
  another company's possessive, the far end of a comparison or a range, a half-year, four quarters added up, a forecast) are in the module and
  its tests (`tests/test_learn_890_sourcemarks.py`). Marks are added to the served text only (nothing is written to the report files), so a
  filing that arrives later shows its mark with no rebuild; the work on the text is cached by the sections' own text, and the filings are read
  in one query per report view. Any error serves the report unmarked (fail-open) and is counted at `GET /api/admin/learn/source-marks`.
  Tables too (22 Dec 2026): in a table whose rows are companies (each row's first cell links `/stocks/<SYMBOL>`) and whose period is named by
  its caption or a column's header, the first statement figure of each row and period gets the same mark; never a column of another measure
  (P/E, ROE, market value, return ...) or about a year earlier, a footnoted cell (another source), a blank, or a half-year column. Measured on
  the 210 reports: 835 of 2,706 sections with a mark (579 from sentences alone), about 4,000 marks.
  A3-auto's new reports are served through the same path and get the same marks; a writer's own `sources.mark` comes first (a marked figure is
  never marked again).
  Brands (23 Dec 2026, `sourcemarks.ALIASES`): a company the reports name by its brand (IndiGo, L&T, SBI, DMart, Sun Pharma, Nykaa, Paytm,
  MedPlus, HCLTech, Royal Enfield, Naukri, KFintech) is named by it, matched as a whole word in its own case. Each brand is in the table with
  the company's own words that use it, from a filing FinLit stores or the company's website, with the link and the date. A brand names its one
  company only: never another company's first word or first two words (SBI is State Bank, not SBI Life; Sun Pharma is not Sun Pharma Advanced
  Research), and a capitalised word after it that is not the company's own still names the other company (SBI Life, L&T Finance). Left out: a
  brand two listed companies use (Airtel), one that is another listed company's first word (Zee), and one with no such source found yet.
  `tests/test_learn_890_brand_aliases.py` checks the sources and that no brand is another company's symbol or name or a word the reports write
  in lower case. Measured on the 255 reports: 16,340 to 16,349 figures that can take a mark, 1,309 to 1,318 sections; the airline report goes
  from none to 6; 4 Sun Pharma figures that named Sun Pharma Advanced Research now name Sun Pharma.
  Company snapshots (23 Dec 2026, train 24): a snapshot writes "In Jul–Sep 2026 its revenue was ₹38,280 Cr" under an <h3> naming the
  company, not the name again. Such a sentence takes the heading's company when the heading names exactly one company of the group (its
  /stocks/ link or its name), no other company is named between the heading and the sentence, and the sentence says "its" or "It" and names no
  company, industry, sector, group or peers; the next <h2> or <h3> ends the snapshot. Two rules now hold for every sentence: growth a year
  over several years ("grew 15.7% a year over five years") and a figure the sentence says differs from the company's own ("as the company
  reported it") take no mark, and a period that opens the next clause ("…a ₹339 Cr charge, and in Apr–Jun 2026 it booked…") is not the
  figure's. Measured on the 268 reports: 16,873 to 18,064 figures that can take a mark (1,198 from snapshots, in 219 reports), 1,400 to 1,564
  sections; 8 lost, of which 4 were wrong (a five- or four-year growth rate read as FY26 twice, a period from the next clause twice).
  Each figure beside its own period (24 Dec 2026, after #2469): a sentence that names several periods ("revenue stepped up from ₹1,023 Cr
  in Oct–Dec 2025 to ₹1,456 Cr in Jan–Mar 2026") gives each figure written right before "in" or "for" and its period that period's filing
  mark, under the same company, statement-word, group, possessive and approximation rules; "from", "against" and "than" do not make it
  another period's, since its period is beside it. A figure away from its period (a comparison's "19.8% more than in Apr–Jun 2026") never
  takes one. Measured on the 268 reports: 18,319 to 22,815 figures that can take a mark (4,532 new, in 260 reports), 1,571 to 1,902 sections;
  none lost (36 marks moved to an earlier figure of the same company and period in their section).

## The label
`sources.label(src)`: "HDFC Bank, results for Jul–Sep 2026, 18 Oct 2026, page 5". It names the document and never says what to do.

## Measured
UPGRADE-PLAN target: "Figures with a source link: every figure in reports and answers." The audit (#872) can count `class="fsrc"` marks against the
figures in a section. That count is the measure of this row.
