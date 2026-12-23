# FinEdge → FinLit Data Platform: the cut-over (Part 13)

FinEdge stops on **22 Jan 2027, 23:59 IST** (renewed on 23 Dec 2026, provisional; `backend/finlit/finedge_end.py`; the dates in the steps below are those of the first plan, for 20 Dec 2026). FinLit switches to the FinLit Data Platform (`data.finlitventures.com/compat/finedge/v1`) around **13–14 Dec**, after the shadow checks. Every dataset starts on **FinEdge** (no change for visitors).

## Where it is
- **Console > Data source** (admins with the authenticator sign-in): the main switch, each dataset's switch, the ready-to-switch summary, the compare view (CSV) and the switch log with undo.
- **Compare view, Part 13R (1 Dec 2026):** every figure has a category (same within 0.5%, differs, missing on our side, only on our side, lagging; fields blank on both sides are not counted, and FinEdge's zero-fills count as missing on our side, explained) and, where known, the reason (FinEdge zero-fills; per-share figures adjusted for later bonuses, splits and rights issues; dilutedOutstandingShares from the shareholding filing; NSE results have no balance sheet before Sep 2022, so those years are the FinEdge copy; only some periods loaded so far). A grid per report section, the parts where the platform lags (newest period and age on both sides), a category filter and a Reason column. **Download PDFs** queues the `report-pdfs` job: the FinEdge report, the platform report and the comparison for both bases, then one zip (docs/JOBS.md). First run by hand: `report-pdfs --symbols RELIANCE`.
- **Row keys (1 Dec 2026):** the comparison keys a statement row by its `period_end` (then `header`) before its `year`, so the quarters of one year and the TTM and "Mar 2026" ratio rows no longer overwrite each other. Field names in `data_source_diff` change from that date (e.g. `financials[period_end=20260630,year=2026].eps`), and the shadow match rates count every quarter, so they can move once: a dataset whose hidden quarters differ shows it from that night, and its clean-night streak ("Ready to switch") can start again. That is the comparison seeing more, not the platform getting worse.
- **Code:**
  - `backend/finlit/dataplatform.py` routes each request by its dataset's mode;
  - `backend/finlit/data_source.py` holds the tables, the nightly comparison and the compare view;
  - `backend/finlit/data_source_api.py` is the admin API;
  - migration 161;
  - site-api: `FINEDGE_BASE_URL`, `FINEDGE_ROUTE` and `DATA_PLATFORM_API_KEY` in `server.py`.
- **Key:** `DATA_PLATFORM_API_KEY`, only in `/opt/finlit/.env.aws`. It is sent only in the `Authorization: Bearer` header, and FinEdge's key never goes to the platform.

## Modes (per dataset)
| Mode | What visitors get |
|---|---|
| FinEdge | FinEdge, exactly as before |
| Shadow | FinEdge. A 5% sample is also asked of the platform in the background and compared, and every night the stored FinEdge answers are compared for every company. |
| FinLit Data | The platform. Where it has nothing: FinLit's stored copy. |
| Frozen | FinLit's stored copy (the raw FinEdge capture). Where there is none: the platform. |

**Safety net:** if FinEdge refuses the key on two different requests (401 or 403; since task #773 also 402 Payment Required or 410 Gone, the ways a provider may say its plan has ended), every dataset still on FinEdge or Shadow uses the platform, then the stored copy, within a minute in every process.
- One admin alert goes out (`finedge:fallback`), and no error page is shown.
- "FinEdge answers again" in the Console, or a successful canary (since task #923: a quote that comes back with figures; an empty answer never counts), steps back.
- **FinEdge gone dark (task #923, 22 Dec 2026).** FinEdge may stop without ever refusing the key: timeouts, refused connections, 5xx, or 404 or
  empty answers on the core datasets (profile, quote, statements, ratios, daily prices). The net starts for that too.
  - The trigger: 12 bad answers in a row from those datasets in one process, spread over at least 2 minutes (`DARK_STREAK`, `DARK_MIN_S`); any
    answer with figures resets the count. Then each of three probes (TCS and INFY profiles, the RELIANCE quote) must answer badly as well, so one
    blip never flips it.
  - What the owner sees: Console > Data source shows "FinEdge stopped answering (since ...: the reason)", the alert says the same, the switch
    log gets a row from "safety net (FinEdge dark)", and the server log has "FinEdge went dark (...)".
  - It clears by itself: while dark, one process asks the three probes every 10 minutes; when all three come back with figures the flag is
    removed (Postgres first, then Redis) with a row from "safety net (FinEdge answers again)". A refused key is still cleared in the Console only.
- **Empty platform answers (task #923).** For the datasets where an empty answer means "missing" (profile, quote, statements, segments, ratios,
  metrics, daily prices, price ratios, shareholding, peers, indices, symbols), an empty platform answer goes to the stored copy first and is served
  only when the copy has nothing either. An empty list of dividends, corporate actions, announcements, calendar entries or transcripts is a real
  answer and is served as it is.
- **A rebuild never overwrites with less (task #923).** When a core part comes back as a 404 or empty and the new report would lack a price, the
  profile, the yearly P&L, the balance sheet, the quarterly P&L or the ratios that the stored report has, the stored report is kept whole. The
  run is recorded as failed with "kept the stored report: this load had no ...", the reason is noted in Redis (`ingest:kept:<symbol>:<statement>`,
  3 days) and logged. A company never stored is built as before.
- site-api moves to the platform by itself after 3 different refused requests, or at once with `FINEDGE_ROUTE=platform`.

## Order of the cut-over
1. **Now (any day):**
   - put `DATA_PLATFORM_API_KEY` in `/opt/finlit/.env.aws` and restart the app;
   - switch **Dividends** to Shadow (small, company-level) for one night;
   - next morning, check "Ready to switch" and the compare view for 2–3 companies.
2. **By 8 Dec:** every dataset in Shadow, so 4 clean nights are possible by 12–13 Dec.
3. **13 Dec, first group** (slow-changing, easy to check): profile, peers, shareholding, dividends, corporate actions, segments, symbols, calendars. Use each dataset's switch → FinLit Data.
4. **13–14 Dec, second group:** statements, ratios, metrics, price ratios, announcements, transcripts, indices, commodities.
5. **14 Dec, last:** prices and quote (the most visible).
   - After a day of checks, press the **FinLit Data platform** main switch. It moves every dataset that is ready; tick "include not-ready datasets" only on purpose.
   - A dataset's own switch to FinLit Data or Frozen asks first when that dataset is not ready ("Announcements is not ready: 0 of 4 clean nights. Switch it to FinLit Data anyway?", Cancel / Switch anyway); the API answers 409 unless `confirmNotReady: true` is sent (task #899). Shadow and FinEdge never ask.
6. **Before 20 Dec:**
   - copy the FinEdge export (`/data/exports/finedge_capture`) off the server;
   - leave `FINEDGE_API_KEY` in place: the safety net needs it to see the refusal;
   - set `FINEDGE_ROUTE=platform` for site-api once the platform has been live for a day.

## The FinEdge capture during the switch
- The capture (`finedge-capture`) copies FinEdge's own answers only, from FinEdge's own host. If `FINEDGE_BASE_URL` points anywhere else, it captures nothing and the reason shows on `/api/jobs/finedge-capture` (`lastRun.skippedHost`).
- A dataset switched to FinLit Data is no longer captured; the reason and the count of requests left show in `lastRun.skipped`. They are captured again if the dataset goes back to FinEdge.
- Every exported record has `source_host` and `fetched_at`.
- Tier 5 (daily quotes and daily price ratios, 13 Dec 2026): FinEdge serves these from 2018 only (older `from` years are refused, "invalid from year"), so the windows before 2018 are recorded as empty, beyond FinEdge's history, not as failures. Tier 5's manifest (`manifest_tier5_<stamp>.json`) is written once tier 5 has nothing left to capture; if it is not finished by 18 Dec, a partial one (`partial_manifest_tier5_<stamp>.json`, `partial: true`, counts matching what it holds) is written first, by itself, for the platform's loader. Both show on `/api/jobs/finedge-export`.

## Undo
- **One dataset:** its own button back to FinEdge, or "Undo" on its row in the switch log.
- **The main switch:** "Undo" on any row of that switch puts every dataset it moved back.
- **Everything:** the **FinEdge data** main switch (before 20 Dec only, while FinEdge still answers).
- Every switch takes effect within a minute in every process, with no deploy.

## Jobs the platform will replace later (marked only, not stopped)
`candles`, `eod-candles`, `deals`, `flows`, `macro`, `mf`, `facts` and `ipo-prices`: price files, deals, flows, macro, AMFI and IPO (`dataplatform.PLATFORM_REPLACES`).
