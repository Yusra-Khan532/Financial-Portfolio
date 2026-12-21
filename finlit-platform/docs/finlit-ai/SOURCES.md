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

## The label
`sources.label(src)`: "HDFC Bank, results for Jul–Sep 2026, 18 Oct 2026, page 5". It names the document and never says what to do.

## Measured
UPGRADE-PLAN target: "Figures with a source link: every figure in reports and answers." The audit (#872) can count `class="fsrc"` marks against the
figures in a section. That count is the measure of this row.
