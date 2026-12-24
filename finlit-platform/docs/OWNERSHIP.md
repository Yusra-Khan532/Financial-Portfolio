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
   A company with only one quarterly filing (a new listing) has nothing to compare: the route answers `available: false` with that reason (404), the page shows it, and the job passes the company by (`one_filing` in its result).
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

## After FinEdge's feed ends (22 Jan 2027, tasks #923 and #899)

The end is one setting, `backend/finlit/finedge_end.py` (`ENDS`; the website's copy is `FEED_LAST_DAY` in `frontend/src/lib/providerMark.ts`, and a test
compares the two): 22 Jan 2027 23:59 IST since the renewal of 23 Dec 2026 (provisional; before it 20 Dec, then 26 Dec 2026).

Both parts above come from FinEdge: the quarterly shareholding (ingest's part `shareholding`, `/shareholdings/pattern/{sym}`) and the premium
details (pass 2). FinLit keeps no shareholding filings of its own yet, so after that instant the copy held keeps serving, honestly
(`backend/finlit/provider_end.py`):

* **The quarterly series.** Reg 31(1)(b) gives a quarter's pattern 21 days after its end, so the Dec 2026 quarter is due by 21 Jan 2027, the
  first one the copy will not have. From the day after a quarter is due and missing, the ownership section is served with a `provider` block
  (`asOf` and `note` name the day the figures served were fetched, "provider figures as of 9 Jan 2027", read from the stored section's `meta.providerAsOf`
  or `meta.generatedAt`; when that day is not known, "provider figures fetched by 22 Jan 2027"; `lastQuarter`, `missingQuarters`, `text`), added when served
  (`api.py serve_hit`), the stored section left as it is. FinLit AI's `get_shareholding` puts that text first in its notes ("say this before
  any figure"), and the index screen (`/api/ownership/screen`, `screen_shareholding`) leads its notes with it when no quarter was asked for.
  Before the end, or while no quarter is due, nothing changes.
* **The premium details** (shareholders, pledge, share count, lock-in, named holders). After the end the job makes no premium call (it could
  only fail; `premium: "ended"` in its result). Figures kept from before stay, shown with the date they were fetched: the block gains `asOf`
  and `note` "provider figures as of <that date>". A company that never had them says why (`REASON_ENDED`): never a blank, never an error.
* **Deadline.** A source of FinLit's own (the exchanges' Reg 31 shareholding XBRL, over the route task #923's probe checks) must be live by
  about 21 Jan 2027 for no quarter to go missing.

## Across an index (task #561)

`GET /api/ownership/screen` (`backend/finlit/holdings_screen.py`) screens an index's members by the quarter-on-quarter change in promoter, FII/FPI,
DII, public and government holdings (the stored `ownership` section) and in promoter pledge and lock-in (`ownership_insights.extra.structure`), for
FinLit AI's `screen_shareholding` tool. It reads only what is stored here; see docs/ASK-AI.md "Shareholding screen".
A company with no stored report (pruned on 21 Dec 2026, or never built) has no stored `ownership` section; its quarterly series is then read
from the FinEdge capture's newest answered shareholding pattern (`finedge_raw`, endpoint `shareholdings:pattern`), normalised exactly as the
report's section and marked `capturedAt` (`holdings_screen.captured_shareholding`). A stored section always wins; a failed or empty answer is
never used. The industry facts (`/api/industry-facts/ownership`, task #888) share this read (23 Dec 2026: JWL and TITAGARH, Railway Wagons).
