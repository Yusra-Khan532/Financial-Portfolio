# Reported EPS beside the provider's EPS (task #896)

For #896, 21 Dec 2026. The task, word for word: "Seen 20 Dec (M5 Q5): FinLit's bonus-adjusted FY21 base EPS was Rs 36.33, not half of the EPS
Reliance reported for FY21, giving 10.4% instead of a 9-10% CAGR. Verify which basis the stored annual EPS is on (reported, restated,
rights-adjusted), fix it at the source, and state the basis wherever an EPS series is used."

## 1. What basis the stored annual EPS is on

- FinLit's annual EPS (`GET /api/stocks/{sym}/financials`, `yearly.pl.rows.eps`) is the data provider's own figure. `finlit/normalize/statements.py`
  keeps it as sent, checking only its sign against the profit (`eps_checked`). FinLit has never computed or re-based it.
- The provider's basis differs by company, so it is never given one label:
  - Reliance: profit ÷ EPS gives about 1,352 crore shares in every year from FY20 to FY26. FY20 and FY21 are restated onto a later share count,
    not each year's weighted average (Reliance made a 1:15 rights issue in May 2020 and a 1:1 bonus in Oct 2024).
  - HDFC Bank, Infosys and ITC: profit ÷ EPS gives a different share count in each year.
- The company's own figure, from Reliance's Annual Report 2021-22, 10-Year Financial Highlights, Consolidated
  (https://www.ril.com/ar2021-22/10-year-financial-highlights.html): EPS FY2020-21 Rs 76.4 (FY2019-20 63.1, FY2021-22 92.0).
  - After the 1:1 bonus of Oct 2024 that is Rs 38.20. FinLit stored Rs 36.33.
  - On the company's own basis the FY21 to FY26 growth is (59.69 / 38.20)^(1/5) - 1 = 9.3% a year. On the provider's figures it is
    (59.69 / 36.33)^(1/5) - 1 = 10.4%.

## 2. The fix: the reported EPS is kept beside the provider's EPS

The EPS each company printed in its own results filing or annual report is kept beside the provider's figure. Each has its source and basis.
Neither ever overwrites the other.

| Part | Where |
|---|---|
| Reader (rules, no model) | `backend/finlit/repeps/reader.py`, reader version `reported-eps-1` |
| Adjustment, provider's basis, the served block | `backend/finlit/repeps/adjust.py` |
| Store, job, section refresh | `backend/finlit/repeps/service.py` |
| Tables | `reported_eps`, `reported_eps_reads` (migration `327_reported_eps.sql`) |
| Job | `reported-eps` (docs/JOBS.md) |
| Served | `epsReported` and `epsBasis` in the stored financials section |
| FinLit AI | runtime data and notes in the `get_financials` result (`finlit/mcp/tools.py`); the growth check (`finlit/ask/growth.py`) |
| Tests | `backend/tests/test_reported_eps_896.py` |

### What is read

The reader reads only text FinLit already keeps: `document_pages` rows of kind `Results filing` and `Annual report`. It makes no new outside
request. Page by page it looks for:

- **An EPS block:** a line naming earnings per (equity) share, then its Basic and Diluted lines, or one "Basic and diluted" line. Each line needs
  one figure per column.
  - A block for continuing operations only, or discontinued operations only, is left alone.
  - A single EPS line that says neither basic nor diluted (a multi-year highlights table) is kept as basic, and the value says so in `checked`.
- **The columns of the table**, in one of two shapes:
  - SEBI's results shape: the quarter, the quarter before and the same quarter a year ago; then the half year or nine months (skipped); then
    the year. A fourth-quarter filing also has the year before.
  - Two or more year columns, as an annual report prints them: 31 March 2021 and 31 March 2020, or 2020-21 and 2019-20.
- **The basis:** consolidated or standalone, taken from the page's head (or the head of the page before).
  - A filing that never says "consolidated" is standalone.
  - A page that does not say, in a filing that has consolidated results elsewhere, is not read.

Yearly and quarterly values are both stored. The route serves yearly values. `role` is `current` for the filing's own period and `comparative`
for an earlier period printed beside it.

### When a value is kept (the checks)

A value is kept only when it checks out against its own page. The checks are tried in this order:

1. **Weighted shares.** The page states the weighted average number of shares and the profit, and profit ÷ weighted shares gives the EPS. The
   match must be within the EPS's rounding, in any unit: the two may differ only by a power of ten.
2. **Share capital.** The page states the paid-up equity share capital and the face value. Profit ÷ EPS must give a share count within 80% to
   110% of capital ÷ face value.
   - The weighted count is usually a little under the year-end count, because of shares issued in the year and shares held in trusts.
   - The profit used is the owners' share when the page gives it. Other comprehensive income and total comprehensive income are never used.
3. **The table itself.** Profit ÷ EPS gives the same share count, within 5%, in three or more columns of the table.

A value that fails is "not read". Its reason is counted in `reported_eps_reads.not_read`, for example "no profit line in the same table to
check it against" or "profit ÷ EPS is not within 80% to 110% of the share count from capital ÷ face value".

- Diluted EPS above basic EPS (for a profit) is dropped. The basic value is kept.
- Two different EPS figures for the same period and basis in one document: neither is kept.

### The store

- **`reported_eps`:** one row per value. It holds symbol, fiscal year, period kind and period, period end, basis, basic and diluted EPS,
  source link, kind, title, filed date, page, quote, role, `checked` (which check, with its figures), reader, read time and `superseded_at`.
  - A row is never updated in place. When a document is read again, a changed value adds a new row and the old row gets `superseded_at`.
  - A trigger refuses every other update.
- **`reported_eps_reads`:** one row per document read, with its status (`ok`, `none` or `failed`), the count of values kept, and the count of
  values not read, by reason.

### The adjustment for later bonuses and splits

For growth comparisons, each reported EPS is also shown adjusted, with each step named, for example "÷2 for the 1:1 bonus, ex-date 28 Oct 2024".

- **Which actions apply:** a filing already reflects every bonus and split made before it was approved (Ind AS 33 restates the periods it shows).
  So only the bonuses and splits that FinLit's stored corporate actions date after the filing are applied. The stored actions are the events
  section, `normalize/events.corporate_actions`.
- **The factor** comes from the stored ratio only:
  - a split: its larger side over its smaller;
  - a bonus a:b: b shares become a+b.
- **When the adjusted figure is left blank,** the reason is given instead:
  - a ratio that is not stored, or that can be read two ways (a 1:2 bonus could mean 1.5 or 3);
  - a filing whose date is not known;
  - a report built without its corporate actions (the first paint): "not shown yet", never "no later bonus".
- **A later rights issue** is named and not applied: its adjustment depends on the issue price, which FinLit does not store.
- The date used is the action's ex-date. The events section uses the record date when the provider sends no ex-date.

### The provider's basis (`epsBasis.provider`)

The basis is stated only where FinLit can show it. The note works out profit ÷ EPS for each year of the provider's table:

- **`later_share_count`:** the count is the same, within 1%, for three or more years up to the latest, and FinLit's corporate actions include a bonus, split, rights
  issue or buyback dated inside those years. The note says: "The provider's figure; profit ÷ EPS gives a share count of about X crore in every
  year from FYa to FYb, a later share count, not each year's weighted average (FinLit's corporate actions include ... in that span)."
- **`same_count`:** the count is flat, but FinLit holds no such action. The note says the share count may simply not have changed.
- **`year_specific`:** the count differs year to year. The note says so, and says FinLit can't tell from this alone whether earlier years were
  adjusted.
- **`unknown`:** fewer than two years have both profit and EPS.

## 3. What the route serves

`GET /api/stocks/{sym}/financials` (and the same stored bytes through `/api/batch/stocks/financials` and `/api/batch/stocks/{sym}/sections`) adds
two fields. Every existing field is unchanged.

- **`epsReported`:**
  - `basisAsked`: the report's statement.
  - `years`: one per fiscal year. The report's basis comes first, then a reading from that year's own filing, then the newest filing.
  - `missing`: each year of the provider's table that has no reported value, with its reason. For example, "FinLit holds no results filing or
    annual report from after FY19 (it keeps filings for about 400 days), so the company's own figure for this year is not held", or "held but
    not read for EPS yet", or "read, but no EPS for this year checked out (reason)".
    Since 27 Dec 2026 (for #899): when no document's text is held for the year but FinLit lists a results filing from the months after it (the
    Documents page's rule, `finlit/filing_listed.py`), the reason is "FinLit hasn't read the results filing of 15 Oct 2026 yet, so the company's own
    figure for this year is not held yet", and the entry also carries that filing's `link` and `filed` date. "Holds no results filing" is said only
    when FinLit lists none either. The filing named is the year's own results (filed within 90 days of the year's end, the earliest there), else the newest within 480 days that also prints the year's column. The same helper (`listed_results`, `filing_for_period`, `not_read_text`; a quarter uses `QUARTER_OWN_DAYS`, 60) is for every reader that says so.
  - `note`.
- **`epsBasis`:** `provider` (the note in section 2), `providerKind`, `shareCountsCr` (profit ÷ EPS by year), `reported` and `use`.

A sample year:

```json
{"fiscalYear": "FY21", "periodEnd": "2021-03-31", "basis": "consolidated", "epsBasic": 76.4, "epsDiluted": null,
 "adjusted": {"epsBasic": 38.2, "epsDiluted": null, "factor": 2, "actions": ["÷2 for the 1:1 bonus, ex-date 28 Oct 2024"], "status": "adjusted",
              "note": "adjusted for each later bonus and split named"},
 "provider": 36.33,
 "source": {"link": "<document_pages.link>", "kind": "Annual report", "title": "Annual Report 2021-22", "filed": "2022-08-01", "page": 2},
 "quote": "Earnings per share (₹) 92.0 76.4 63.1", "checked": "profit ÷ EPS = 643.04 (in the table's unit) against share capital ÷ face value = 644.50 (0.2% apart); ...",
 "readAt": "2026-12-21T..."}
```

**How the blocks get into the section.** The blocks are added when a report is built (`worker._build_sections` calls `repeps.service.attach`;
slim score-only loads skip it). They are also added when the job reads a company's filings: `refresh_section` rewrites the stored financials
section from Postgres with `store.save_sections`, with no provider call.

- Every route therefore serves the same bytes.
- The frontend does not read the two new fields yet, and the `Financials` type is unchanged.
- If the store cannot be read during a build, the block says so (`error`) and the report is stored all the same.

## 4. FinLit AI

No tool's description or schema changed, and the system prompt did not change. The pinned hashes in `tests/test_ask_sectors.py` and
`tests/test_world_ai_649.py` are unchanged and pass.

**What the `get_financials` result now carries** (annual view):

- `epsReported` (years, missing) and `epsBasis` as data.
- Runtime notes:
  - "For EPS history and growth, use epsReported first ... Name the basis of every EPS figure you give", with the latest years written out;
  - "Work a growth rate from the adjusted reported figures of both years when both are in epsReported; otherwise from the eps row of both
    years, saying it is the provider's figure. Never mix the two";
  - "Basis of the eps row: <epsBasis.provider>".
- With no reported figures held, the note says the eps row is the provider's figure, and gives the reason.
- The note from #557 ("Per-share figures (eps) are already adjusted ...") stays. It is pinned by `tests/test_ask_557.py`, and the system prompt
  carries the same rule.

**The growth check** (`ask/growth.py`, from #557) now checks an EPS growth rate against the company's own adjusted figures when both years are in
`epsReported`. Otherwise it checks against the provider's row, as before. Its working says which figures it used.

## 5. Coverage

**Measured locally on fixtures only.** The local test database holds no real filings: 15 test rows, one of them a 6-page results filing of a test
company. Coverage of FinLit's live held text is therefore **not measured here**.

To measure it on the server once the job has run, use the read-only script `backend/scripts/reported_eps_coverage.py`.

It gives documents held, read and with values, by kind, plus companies with documents, companies with a reported EPS, company-years, and the reasons values were not read. The
job's own run record (`/api/jobs/status`, `reported-eps`) gives the same counts per run, and every reason a value was not read.

Two things limit what the job can find:

- **Older years.** `document_pages` keeps filings for about 400 days (pruned by the discovery job), so each company has its last one or two
  years' filings. One annual report's multi-year highlights page can give up to ten years, when it is held.
- **Which filings are kept.** Results filings are kept only for the companies whose filings the discovery job or FinLit AI read.

## 6. Open

- The company report page does not show `epsReported` yet (frontend). The data is served now.
- Bonus ratios that read two ways and splits sent with no ratio give a blank adjusted figure, with the reason.
- A December year-end company's annual EPS from a fourth-quarter filing is not read yet: its year columns follow SEBI's half-year shape.
- Coverage on the live held text is to be measured after the first run (section 5).
