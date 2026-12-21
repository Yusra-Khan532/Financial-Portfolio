# Ownership insights (company page, the Ownership section)

The Ownership section (`/stocks/SYMBOL`, anchor `#ownership`, nav entry unchanged, open to every visitor like before) is drawn from two stored things:

| Part of the page | Read from |
|---|---|
| Year chips, "Owners today", "Who bought and who sold", the four line charts, "Show the numbers", CSV | the stored shareholding, `GET /api/stocks/SYM/ownership` (every quarter the provider reports, so the year selector keeps every year) |
| "What changed, in short" (cards, Show more, quiet text), "Also from the filing", "Largest institutional holders", the share-count rule | `GET /api/stocks/SYM/ownership-insights`: the output of `finlit_technicals.ownership.analyse()` |

The page NEVER calls the premium fundamentals endpoint (40 s or more for a company it has not cached).

## Package

`backend/finlit_technicals/ownership.py` is the team's `finlit_technicals` 2.3.2 module, taken alone (pure Python, standard library only). The rest of the 2.3.2 package differs from the vendored 2.0.1 in files FinLit patched (`nse.py`, `fetch.py`, `sectors.py`, `universe.py`, `batch.py`, see `FINLIT_PATCHES.md`), so it was not replaced: the sector pages are untouched. Also added: `tests/test_ownership.py` and `tests/fixtures/ownership.json` (11 tests, run by `tests/run_tests.py`, 70 in all), and the `ownership` command hook in `__main__.py`. Version string stays 2.0.1.

## Data flow

1. Ingest stores the `ownership` section (quarterly series per group).
2. Job `ownership-insights` (`python -m finlit.worker refresh-ownership`, light lane, priority 47, SLA 36 h, always on, `finlit/ownership_insights.py`):
   * pass 1, database only: every company with a stored shareholding gets a row in `ownership_insights` (migration 090); a row whose `as_of` differs from the newest stored filing is built again from the stored shareholding and the kept premium part;
   * pass 2, the slow call: `GET {SITE_API_URL}/api/stocks/admin/fundamentals?query=SYM` with the gateway token (as `finlit/premium.py` and Prism do), 3 at a time (`--concurrency`), 120 a run (`--limit`), nothing new started after 20 minutes (`--max-minutes`). Companies a visitor opened without a premium part (Redis `ownership:wanted`) go first, then companies with none, then those with a newer filing than the kept figures, then those older than 25 days. A failed call is tried again after 6 hours. Resumable: the next run continues with what is missing.
   * `ownership.pack_from_site(ownership_json, premium_json)` builds the pack; only its `structure` and `holders` are kept (`extra`), so a row can be rebuilt with no call.
3. `GET /api/stocks/SYM/ownership-insights` reads the row. If the stored shareholding has a newer filing than the row, or there is no row, it builds one at once from the stored shareholding (pure, cheap), saves a missing row and queues the company in `ownership:wanted`. A page is never empty and never waits for the provider.
4. Data-freshness dataset `ownership`: the last completed run of the job (under 40 h fresh, 96 h stale).

## Blanks and their reasons

The response carries `premium: {state: ok|missing, reason, has: {structure, holders}}`. When `missing`, the section still shows everything drawn from the shareholding and "Also from the filing" shows the reason instead of numbers:

* not yet fetched ("fetched overnight, appear after the next run"), 
* the provider connection is not set up on this server (no `SITE_API_URL` or `CMS_JWT_SECRET`),
* the provider has no figures for this company,
* the provider did not answer the last time (HTTP status or error kind named; retried automatically).

Per field: shareholders, pledge, share count, lock-in come from `ownershipStructure`; named holders from `shareholdingDetails`; each shows its own "not in the data" reason if only that field is empty. Cards: when no rule fires the page shows `quiet_text`.

## Page rules kept from the handover

Group colours are the five fixed hexes; everything else uses the design tokens. Tone is icon plus word. Bought/Sold only when the share count for the two filings is known and moved less than 0.5%; otherwise Up/Down with a note; a missing count says so. Every chart label is page text (no text inside an SVG). Line charts: own y-scale, at least 4 pts tall, 8% padding, ticks every 1, 2, 5 or 10 (first step with at most four), hollow start dot, filled end dot, Government not charted (the note gives its share). No buy, sell or hold calls. Code: `frontend/src/stock/own/`, `frontend/src/lib/ownView.ts`.

## Across an index (task #561)

`GET /api/ownership/screen` (`backend/finlit/holdings_screen.py`) screens an index's members by the quarter-on-quarter change in promoter, FII/FPI,
DII, public and government holdings (the stored `ownership` section) and in promoter pledge and lock-in (`ownership_insights.extra.structure`), for
FinLit AI's `screen_shareholding` tool. It reads only what is stored here; see docs/ASK-AI.md "Shareholding screen".

## Mutual funds apart from DII (task #892, 20 Dec 2026)

Seen 20 Dec 2026: a member asked FinLit AI for mutual-fund holding changes and it answered with DII as a stand-in, because FinLit stored domestic
institutions only as a total: the data provider's shareholding payload has no mutual fund category (`finedge_capture.py`, `shareholdings:pattern`:
Indian, Foreign, InstitutionsForeign, InstitutionsDomestic, NonInstitutions, Goverments, SharesHeldByNonPromoterNonPublicShareholders). The figure
now comes from the companies' own filings.

**The switch `MF_HOLDINGS_SERVE` (off unless set; `backend/finlit/mfholdings/switch.py`).** The nightly `mf-holdings` job stores the series from
its first run whatever the switch says. While the switch is off, nothing reaches members: `GET /api/ownership/mutual-funds/{symbol}` returns no
quarters, `serving: false` and `missing` saying the figures are not yet checked against the filings; the shareholding screen does not apply a
condition on `mf` and says why; FinLit AI's `get_shareholding` says the same first and shows DII as today, under its own name. The reader has
never seen a real filing (BSE's robots.txt and a company site refused from the build container on 20 Dec 2026; NSE's archive refuses FinLit per
filing-text), so the switch is turned on (`MF_HOLDINGS_SERVE=on` in the server's `.env.aws`) only after the first quiet-gap run's figures are
compared by hand with the filings they link to. If the exchanges refuse the server too, the job records `refused` with the reason and asks again
on a later night; a refusal is never worked around.

**The first-run check, step by step (an administrator, after the first quiet-gap run):**
1. `GET /api/jobs/status`: the `mf-holdings` job ran in the quiet gap (21:30 to 23:00 IST) and ended `ok` or `partial`. A `partial` run gives its
   reason, for example an exchange refusing FinLit's reader.
2. `GET /api/admin/ownership/mutual-funds/check` (administrators, never cached; `?limit=` up to 500): `reader` is the source's state, `stored` is
   how many figures are kept, and `items` lists each figure (symbol, quarter, value as % of (A+B+C2), the filing's link, filed and read dates, and
   the checks it passed), newest read first. The route shows them whatever the switch says.
3. Open at least 10 links from different companies (both the 2022 and the older filing format, if both appear), find Table III > Institutions
   (Domestic) > Mutual Funds, and compare its % of (A+B+C2) with `value`.
4. Only when every figure checked matches its filing: set `MF_HOLDINGS_SERVE=on` in the server's `.env.aws` (in the quiet gap, one step) and
   check `GET /api/ownership/mutual-funds/<SYMBOL>` shows `serving: true` with quarters. One mismatch: keep the switch off and record the filing
   link, the stored value and the filing's value on task #892.
5. If `reader.state` is `refused`: nothing is stored, the switch stays off, and the reason is recorded on task #892. Never go round a refusal.

- **What is stored**: the Mutual Funds line of each company's quarterly shareholding pattern (SEBI LODR Regulation 31, Table III "shareholding
  pattern of the Public shareholder", (B)(1) Institutions (Domestic) > (a) Mutual Funds; before SEBI's 2022 format "(a) Mutual Funds/ UTI" under
  (B)(1) Institutions), as the % of (A+B+C2) the filing gives (column VIII). Kept in `alt_point` (migration 308, no new table): series
  `shp_mf:<SYMBOL>`, month = the first day of the quarter-end month, unit `% of shares`, family `shp_mf`, `link` the filing, `published` the
  filing date, `read_at` the day FinLit read it, `checked` the reader's checks. A revised filing adds a row and supersedes the old one. The
  alt-data pages list only their own series (`altdata/series.py`), so these rows never appear there.
- **DII is unchanged**: mutual funds stay counted inside DII (the stored `ownership` section, the company page). The mutual fund series is the
  same filing's own line, served beside DII; nothing is added to or taken out of DII.
- **The reader** (`backend/finlit/mfholdings/reader.py`, rules only): the row's first decimal is column VIII and the integers before it III to VII
  (a nil cell a filing leaves blank drops out of the text). Kept only when IV + V + VI = VII (when all five are there), the Mutual Funds % is not
  above the filing's own Sub-Total (B)(1), and VII / the Total row's shares x 100 agrees with VIII within 0.02 points (when the Total row is
  found). A pattern with no Mutual Funds line is "not shown", never 0; only a line that is there and nil is 0%. The quarter comes from the filing
  ("Quarter ending : 30-09-2026"), else its announcement's title; when they disagree, or the quarter end is after the filing date, nothing is kept.
  PDF (the first 12 pages) or the exchanges' HTML view; an XBRL file is not read yet.
- **The job** `mf-holdings` (`job.py`, docs/JOBS.md): the shareholding-pattern filings already in the feed, each fetched at most once by a
  strict fetcher (robots.txt first and obeyed; one request at a time; FinLit's agent; the first 401/403/429 or bot challenge stops the host for the
  run, no retry, no relay); once an evening in the quiet gap, 21:30 to 23:00 IST; resumable.
- **Served**: `GET /api/ownership/mutual-funds/{symbol}` (`api.py`, public, the same for everyone): each stored quarter with its link, quarter end,
  filing date and read date, the change from the quarter before when both are stored, `countedIn` (mutual funds are inside DII), and DII under its
  own label. With no figure, `missing` says why in plain words (for example the exchanges refusing FinLit's reader) and the notes say DII is not a
  mutual fund figure. The shareholding screen's `mf` holder reads the same series (applied when a company of the screen has both quarters; a
  company without them is under `noData` with the reason; with none, `notApplied` as before). FinLit AI's `get_shareholding` carries the series as
  `mutualFunds`, with notes that keep the answer to the question asked: a mutual fund question is answered with `mutualFunds`; when it is missing,
  the answer says so first and may show DII only as DII.
- **Open (20 Dec 2026)**: while building it, `https://www.bseindia.com/robots.txt` answered 403 (Akamai "Access Denied") and a company site
  (Infosys) 403; NSE's archive refuses FinLit's agent in its robots.txt (the filing-text job, 20 Dec 2026). So the reader was checked only on
  synthetic fixtures in SEBI's layout (`backend/tests/fixtures/mf_holdings_892/`). Before members are shown the figures: one live run on the
  server, its `alt_source` `shp_mf` state read, and the first figures compared by hand with the filings they link to.
- Tests: `backend/tests/test_mf_holdings_892.py`.
