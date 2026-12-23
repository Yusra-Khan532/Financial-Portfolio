# What each FinEdge series does after 26 Dec 2026 (task #923)

FinEdge access ends on 26 Dec 2026 at 23:59 IST (`jobs/registry.py` `FINEDGE_ENDS`). This page lists every series the site and FinLit AI take
from FinEdge, and for each one:
- (a) where it is shown;
- (b) what freezes or goes blank;
- (c) FinLit's own replacement: built, in a PR, or none;
- (d) whether it keeps serving, honestly labelled, or breaks.

The breakers are listed at the end as pre-launch bugs.

Read from the code on main, 22 Dec 2026. Paths are relative to `backend/finlit/`. Nothing on the server was read: the live dataset modes
(Redis `dataplatform:modes`) and the extent of the stored copy are **not measured here**.

## How a FinEdge call falls back today

- Every FinEdge path belongs to a dataset (`dataplatform.py` path table). The default mode is `finedge` unless the owner switched it in
  Console > Data source.
- The safety net acts only when FinEdge **refuses the key**: HTTP 401, 402, 403 or 410 (`PLAN_ENDED`, `dataplatform.py:94`), confirmed by a
  second request to another path (`confirm_refused`, `dataplatform.py:~398`). After that, every dataset on `finedge` or `shadow` goes to the
  FinLit Data Platform, then to the stored copy (`finedge_raw`, `finedge.py _fallback`).
- The platform's statements are themselves a copy of FinEdge (`X-FDP-Source: finedge-copy`). So for statements, ratios and shareholding
  both fallbacks are frozen copies: **no new period arrives from either**.
- The capture of the stored copy was not finished on 21 Dec: 156,540 requests were left (`jobs/registry.py:~1058`).
- A report is rebuilt only when its core parts load: `CORE_PARTS = profile, quote, pl_annual, bs_annual, daily_quotes, ratios_pr`
  (`worker.py:51`).
  - A core part that fails with anything but a 404 keeps the last good report and retries (`worker.py:87-89`).
  - `daily_quotes` is covered by FinLit's exchange candles (`candles.py`).

## Series by series

| Series (FinEdge path) | (a) Shown | (b) After 26 Dec | (c) Own replacement | (d) Serves or breaks |
|---|---|---|---|---|
| Live quote (`/quote`) | Header price; AI `get_stock_quote`, `get_batch_quotes` | Not needed: Dhan gives it | **Built**: `refresh_quotes` (Dhan), `livequote` | Serves. Breaker B2: a rebuild can put the 26 Dec price back |
| Daily prices (`/daily-quotes`) | Charts, returns, technicals, Stress Lab, all-time highs | Not needed | **Built**: `daily_candles` (`candles.py` Dhan, `eod_bhav.py` NSE/BSE bhavcopy, `intraday.py`) | Serves |
| Quarterly P&L (`/financials` pl quarterly) | Results section; AI `get_quarter_results` | Freezes at the last quarter FinEdge gave (Sep 2026 for most) | **In PRs**: the results reader (#2156 reader, store and statements PRs queued); reported EPS from filings (`repeps`) already built | Serves the frozen copy. **No mark yet** that the Dec 2026 quarter is due and missing (results due by 14 Feb 2027 under Reg 33) |
| Annual P&L, balance sheet, cash flow (`/financials` annual) | Financials, scores, key metrics; AI `get_financials` | Freezes at FY26 | **In PRs**: the BS/CF reader and the hook that fills missing and blanked years (statements PR, queued) | Serves frozen. FY27 is not due until May 2027 |
| Ratios, growth, basic (`/ratios`, `/financial-metrics`, `/basic-financials`) | Ratios section; AI `get_ratios` | Freeze | Partial: some ratios are worked out from statements (`snapshot.py:~138`); the rest **none** | Serves frozen. `ratios_pr` is a core part: see B1 and B3 |
| Current and yearly P/E, P/B, P/S (`/daily-price-ratios`, `/annual-price-ratios`) | Valuation figures and history | The current P/E freezes and is shown "As of <date>"; FinEdge's figure wins over FinLit's own (`snapshot.py:140-144`) | Partial: FinLit's own P/E from price and EPS is used only where FinEdge sent none. Valuation history: **none** | Serves, labelled with its date. A frozen P/E against a moving price is an old figure, and it is dated |
| Shareholding (`/shareholdings/pattern`) | Ownership section; AI `get_shareholding`; index screen | Freezes at Sep 2026; Dec 2026 is due by 21 Jan 2027 (Reg 31) | **In PR #2252**: the "provider figures as of 26 Dec 2026" mark. Own source: **none** (exchange Reg 31 XBRL waits for the #2174 probe) | Serves labelled once #2252 merges. **Deadline: an own source live by about 21 Jan 2027** |
| Pledge, lock-in, share count, named holders (site `/api/stocks/admin/fundamentals`, ownership-insights pass 2) | "Also from the filing" in the ownership block | Freeze | **In PR #2252**: no call after the end; kept figures dated, a plain reason where none was kept | Serves labelled once #2252 merges |
| Segments (`/segment-revenue`) | Segments section | Freeze | None | Serves frozen (not a core part) |
| Peers (`/peers`) | Peers section | Freeze | None | Serves frozen |
| Profile (`/company-profile`) | Header, sector, description; AI `get_company_profile`; logos | Freeze (changes rarely) | Partial: name from `companies`, NSE classification (`classify-companies`) | Serves frozen. Core part: see B1 and B3 |
| Dividends, corporate actions (`/dividend`, `/corporate-actions/all`) | Events, dividend yield, price adjustment | **New actions stop** | Partial: split and bonus adjustment uses a hand-kept list (`candles.py:71-76`). Otherwise **none** (NSE refuses AWS) | Serves the old list with no mark that it stopped. A new split would leave the yield and per-share history unadjusted: **an accuracy risk** |
| Announcements (`/corp-announcements`) | Events section, "Exchange filing" feed items, filing-day, doc-history | New filings stop unless the platform's feed is its own (**not verified** here). `filing-feed-check` (task #773, PLAN.md C0) counts each day's announcements from FinEdge, the platform and FinLit's store, and gives the verdict on switching the Announcements dataset | None in this repo; the C0 gap fill from the exchanges' archives is open | Freezes silently. The results reader reads `document_pages` whatever fetched them, so **its input also depends on this** |
| Results and IPO calendars (`calendars.py`) | Results calendar; AI `get_results_calendar`, `get_ipo_calendar` | Freeze | None | Breaker B6 |
| Index valuation (`/index/...`) | Index strip, index P/E and P/B history | Index levels keep coming from Dhan in market hours; P/E and P/B freeze | Levels **built** (Dhan); P/E and P/B **none** | Serves; a 7-day Redis copy, then the stored copy |
| Symbol list (`/stock-symbols`) | Universe, search, listings | Freezes: **no new listings** | None | Serves frozen. New IPOs from 27 Dec do not appear |
| Market-wide quote (`screener/listing.py`) | Screener prices | Dhan overlay where symbols match | **Built** (Dhan overlay) | Serves |
| Premium market and commodity pages (`premium.py`, through the site backend, not FinEdgeClient) | Gold members' market and fundamentals pages | No safety net: after the 24-hour copy expires, a 5xx or 401 from upstream | MCX prices from Dhan (`commodities.py`) | **Breaks**: B5 |

## Breakers: pre-launch bugs

Each was checked in the code on main, 22 Dec 2026. None is fixed in this PR, which is docs only.

- **B1. FinEdge going dark without a refusal code never starts the safety net.**
  - The confirm request treats "no answer" as not refused (`dataplatform.py`, `second = None ... return False`). The net acts only on
    401/402/403/410.
  - If after 26 Dec FinEdge times out, refuses connections, or answers 5xx, every dataset stays on `finedge`. Every rebuild fails on its
    core parts (last good report kept, prices still patched by Dhan), and calendars, index valuation and listings fail.
  - If it answers 404 everywhere, the core parts count as "no data", not failures (`worker.py:87`). Then a rebuild may go ahead with
    empty parts. **Not verified** what such a report would show.
  - Today the only guard is the owner switching datasets to `platform` or `frozen` in Console > Data source by hand.
- **B2. A rebuild puts the 26 Dec price back.**
  - The nightly `ingest` keeps running after the end; only `ingest-day` stops (`jobs/registry.py:~697`).
  - A rebuild from the stored or platform quote sets `price = live.price` ahead of the newer candle close (`snapshot.py:98-99`, used at
    `:261`).
  - The "never older than the price held" guard exists only in `refresh_quotes` (`worker.py:509-515`). So the 26 Dec price and market cap
    come back until the next Dhan quote run.
- **B3. A company whose core part was never captured never rebuilds.**
  - If neither the platform nor the stored copy has a core part, every rebuild fails.
  - A company with no stored report never builds: its page shows the `ingest:fail` note (`worker.py:~160`). This matters for the 896
    unbuilt companies in the top 2,500, if their copies are incomplete.
- **B4. An empty platform answer is served as real.**
  - A 2xx that is not an error body is used, empty wrapper included (`dataplatform.py:~271`). Empty statements are not a critical quality
    issue (`quality.py`).
  - **Not verified** whether the platform returns empty for data it holds.
- **B5. Premium pages answer 502.**
  - `premium.py:~139` raises `provider_unavailable` (502) once the 24-hour copy has expired and the site backend fails.
  - A gold member then sees "temporarily unavailable" every day, not a dated copy.
- **B6. `refresh-calendars` fails every day** when the provider sends no rows (`calendars.py:~358`). That breaks the rule that jobs complete
  every day. The results calendar then stops moving.
- **B7. Two end dates in the code.**
  - `dataplatform.py` (header and the `PLAN_ENDED` comment) and `finedge_capture.py:~72` say FinEdge ended on 20 Dec.
  - `FINEDGE_ENDS`, `INGEST_DAY_UNTIL` and `provider_end.py` say 26 Dec, the owner's date of 21 Dec.
  - Comments only, unless a reader of `dataplatform.py` takes 20 Dec as fact.

## Deadlines that follow

| Date | What becomes due | What must be live by then |
|---|---|---|
| 26 Dec 2026, 23:59 IST | FinEdge ends | B1 guard (a dataset switch or a "dark" rule), B2, B5; the stored copy's capture finished |
| about 10 Jan 2027 | The first Oct–Dec 2026 results are filed | The results reader stored and on its schedule; filings reaching `document_pages` without FinEdge's announcements feed |
| 21 Jan 2027 | The Dec 2026 shareholding (Reg 31: 21 days) | An own shareholding source; until then #2252's mark |
| 14 Feb 2027 | The last Dec 2026 quarter results (Reg 33: 45 days) | The reader's mark for a quarter that is due and missing, for companies it cannot read |

Records: workspace task #923; `docs/finlit-ai/RESULTS-READER.md`; `docs/OWNERSHIP.md` (after #2252).
