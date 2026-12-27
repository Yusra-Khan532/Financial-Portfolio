# Stress Lab on the site (task 79)

Engine: `backend/finlit_technicals/stress.py` (v2.1.1, vendored; the 2.1.1 patch makes a level that sets any raw-material share set the whole mix, so Reliance, IOC, Titan, MRF and 15 more build). API: `backend/finlit/stress/` (`page.py` payload and plan rules, `service.py` inputs, `router.py` routes). Tests: `tests/test_stress_api.py`, `tests/test_stress_exposure_groups.py` (all 471 launch companies get valid settings; `tests/stress_launch/launch-universe-2026-11-09.csv`).

| Route | Plan | |
| --- | --- | --- |
| `GET /api/stress/{SYM}/page` | Silver, Gold | the page payload. Silver gets Today, Crude eases, 2022 and 2020 only, plus the names of the locked ones (`locked_scenarios`) |
| `POST /api/stress/{SYM}/run` | Gold | one scenario on the server (preset and/or sliders, clipped to the spec ranges; `settings` = the seven "your value" boxes) |
| `POST /api/stress/compare` | Gold | two companies, one shock |
| `GET /api/stress/{SYM}/peer` | Gold | `default_peer()`: the first covered peer with results to the same quarter |

* **Covered:** large and mid caps (market cap 10,000 Cr or more) that are not banks, NBFCs, insurers or other financial companies (the screener table and NSE's sector decide, `service.coverage_reason`), with three years of results. Others get a 404 `not_covered` whose message the page shows as it is. Rebuild `launch-universe-*.csv` on launch day.
* **Inputs** are what the site already holds: the stored report sections (summary, financials, peers), the premium statements kept in Redis, the macro table (CPI, WPI, GDP, repo, USD/INR, Brent) and `price_history_long` weekly closes. Nothing new is called except one macro step: `eia_steo` (nightly, needs `EIA_API_KEY`) stores the EIA outlook for the next four quarters; without it the "Crude eases" scenario is not offered.
* **The value move** is a percentage and never a price. `STRESS_SHOW_VALUE=0` removes it from every answer (`flags.showValue` tells the page).
* **Latest-quarter check and inventory days** (task 79): `page.latest_quarter_check()` replays the latest reported quarter against the same quarter a year earlier (crude, rupee and inflation averaged over each quarter, volume implied by the revenue reported) with the company's own settings, and sets the margin it gives beside the margin reported (Asian Paints: 17.6% before, 15.3% model, 15.6% reported). Inventory days come from the stored ratios. Either one is a blank on the page when its data is missing. The company logos come from the site's shared logo list.
* **Still to do before launch** (content, not code; START-HERE): fill the exposure table (50 company rows, the 84 industries without a row, from annual reports), run the back-test gate on those 50, set `EIA_API_KEY` on the server so "Crude eases" is offered, the FinEdge answer, the adviser's view on the value move.

## Fixes after the live check of 12 Nov 2026 (task 79, SL-1 to SL-8)

- **Rupee series (SL-1).** `finlit/macro.py` step `rbi_fx_archive` reads the RBI reference-rate archive and fills every completed month that `usdinr_m` is missing, then the daily FBIL points keep it current. The page shows `FinLit usdinr` as the source only when the numbers came from that series. Since 13 Nov 2026 (task #79, SL-9) that is the only source: the x-rates.com stop-gap file and its wording are removed, and a base window the series does not cover means the page is not built (the reader sees "being prepared"; the gap goes to the server log).
- **Stored pages (SL-2).** Job `stress` (`finlit/jobs/registry.py`, CLI `python -m finlit.worker refresh-stress`) runs after ingest and macro, builds the page payload for every launch company and stores it in `stress_pages` (migration 099). Failures and their reasons go to `stress_failures` and the log. It is resumable and never stops other jobs. `GET /api/stress/{SYM}/page` serves the stored payload; if none exists it builds live under a time limit (`LIVE_BUILD_S`), and the nightly build has its own limit per company (`PER_COMPANY_S`). Only Gold `/run` and `/compare` with custom inputs compute live.
- **Never blank, plain errors (SL-3, SL-4).** The page shows a skeleton while loading and a plain card ("Stress Lab for this company is being prepared. Please check back later.") with a link to the company report. The 503 body carries only that sentence; the reason stays in the log and `stress_failures`.
- **Quick picks (SL-5).** `GET /api/stress/quick-picks` returns the largest covered companies that have a stored page.
- **Compare (SL-7).** `/compare` has a "Stress test" tab (Gold) that opens the Gold compare view for the two companies.
- **Look (SL-8).** The page has a dark palette (`stresslab.css`, switched by `data-theme` on the host); i buttons open on hover, focus or tap and stay inside the screen; the public payload no longer carries calibration weights or the year-by-year working.
- **Still the owner's:** the EIA key (`EIA_API_KEY` in `/opt/finlit/.env.aws`) and the 50 company rows (`docs/stress/company-rows-first-50.csv`, loader `scripts/stress_company_rows.py`). Since 7 Dec 2026 (Global Desk Part 13a, task #589) these are entered in Console > Company exposure instead, each figure with its report, page and quoted sentence. The Stress Lab reads a company's accepted figures before its industry's row, and the page names their source (`docs/WORLD.md` D64). The code side of this to-do is done; what is left is entering the figures, and 13b will read them out of the reports.
- **After every deploy:** run the team's `live_check.py --only stress`; S1, S2 and S3 must pass, and S4 shows `FinLit usdinr` once the archive step has filled the months.

## How the nightly run behaves (12 Nov 2026 fix)

- A company whose report or statements are not stored yet, or whose statements the data provider answers slowly, is **waiting**, not a fault: it is recorded in `stress_failures` (kind `not_ready` or `failed`, with the reason) and tried again on the next run. These never fail the job.
- The run exits with an error only when it tried at least 10 companies and built none (the provider or the macro inputs are down); the supervisor then retries with its back-off. Every other run exits cleanly and the next run continues where this one stopped, so the job never stops after a few failed attempts.
- Three companies are built at the same time (`CONCURRENCY`), because the provider's statements are the slow part. Companies that failed in the last 6 hours go to the back of the queue, so each run first spends its time on companies not tried yet.
- Each run writes one log line, `stress run: covered N, built N, not covered N, not ready N, failed N, left N ...; reasons {...}`, and the reasons per company are in the table:
  `docker compose exec db psql -U finlit -d finlit -c "select kind, left(reason,90), count(*) from stress_failures group by 1,2 order by 3 desc"`.

## Pages are built on demand too (12 Nov 2026, evening)

The nightly `stress` job waits its turn behind the other bulk jobs, and every deploy restarts the app (which stops a running job), so on a busy day it may not reach every company. The pages no longer depend on it alone:

- **A visit builds the page.** When a company has no stored page, the visit starts a build (or joins the one already running; one build per company) and waits at most `LIVE_BUILD_S`. If that is not enough the reader gets the plain "being prepared" card, but the build is **not cancelled**: it carries on (limit `PER_COMPANY_S`) and stores the page. Before this, a slow data provider meant the build was cancelled at 8 seconds and the page stayed "being prepared" for ever.
- **The page checks again by itself** every 20 seconds for about five minutes, so it appears without a reload.
- **The start page warms the largest companies**: while fewer than six quick picks are ready, opening the start page starts background builds for the 12 largest covered companies that have no page (at most three at a time), and the quick picks look again every 30 seconds.
- Failures still go to `stress_failures` with the reason, and the nightly job still builds every company.

## Every covered company gets a page (13 Nov 2026, task 79 backend)

What still stopped pages after PR 361 and 362, and what changed:

- **The rupee base average counts months, not points (SL-1).** `/api/macro` `usdinr` holds monthly averages to Sep 2026, October's average, then the daily FBIL rate from 27 Oct 2026. The engine counted every point as a "month" and averaged them all, so a base window ending Dec 2026 passed the 10-of-12 check on two weeks of daily rates and its average leaned on those days. `stress.monthly_averages()` now gives one value a month: the monthly average when the series has one, else the average of that month's daily rates (`usdinr_d` says which points are daily) when there are at least 10. `today_scenario()` counts those months; a page is built only when `usdinr_source` is `FinLit usdinr` (since 13 Nov 2026 the stop-gap is gone, SL-9). The latest-quarter check uses the same monthly values. Asian Paints' numbers do not change (the handover's `check_payload.py` matches the company, settings, every scenario and the back-test).
- **The engine's warnings stay in the log**: `today_inputs.warnings` is no longer in the page payload.
- **The nightly queue reaches every company.** Each run started again from the largest company (only pages built *today* were skipped), so the same few dozen were rebuilt every day and the rest never got a page; and a run that stopped at its 40-minute cap exited "ok", so the job did not run again until the next night. Now the order is: no page yet, then pages whose company reported a newer quarter, then the oldest pages (recent failures last). Each run writes `stress:last_run` in Redis, and the supervisor's `stress` probe (`jobs/probes.py`, `service.has_work`) is true when the last run left companies it never reached, so the job runs again 5 minutes later (`min_gap_min=5`) until every company is built that day. Time cap, SLA and retries are unchanged.
- **A bad provider answer is not "not covered".** Statements without an income statement made `build_pack` raise `NotCovered` (deleting the stored page) while the bad answer stayed in Redis for a day. It is now `NotReady`, and the cached copies are dropped (`service.forget_premium`) so the next try asks again. A provider failure is never cached (only status 200 is stored); the job and the visit share the same Redis keys.
- **On demand (router).** A failed build of a company is not started again for `RETRY_AFTER_S` (120 s) however often the page polls; the reader gets the same plain answer (404 for not covered, else 503). A stored page older than `PAGE_MAX_AGE_H` (30 h), or behind a newer reported quarter (and over 6 h old), is served at once and rebuilt behind the reader.
- **Financial companies are out of the universe up front (SL-5).** `service.coverage_reason()` adds NSE's sector of the symbol or of its industry (Financial Services: banks, NBFCs, insurers, capital-market firms, fintech) and the site's sector or industry name to the screener's `is_bank` flag, so quick picks, warm-up, the nightly queue and peers never include an insurer, AMC or exchange, and their 404 carries the financial sentence.
- **Peer choice.** `/peer` orders the covered peers: stored page and same quarter, same quarter, stored page, any (`page.default_peer(..., stored=)`, which adds `stored` to `{symbol, same_quarter}`). A chosen peer with no page gets a background build (at most `WARM_AT_ONCE` at a time) so the page's polling finds it. `peer_details` lists each covered peer with its `base_end` and `stored`.
- **/run and /compare** no longer send the model's workings: each company's `assumptions` is dropped and `value` keeps only `move_pct` (`router._public`).
- **Today's inputs table** shows a dash and "(no reading in the base window)" for a series with no reading in the window, instead of failing the build.


## The 13 Nov 2026 fixes (task #79, SL-9 to SL-12)

- **One close, one set of inputs (SL-9).** Every page is built on the latest completed close: the newest close the nightly job stored for the large reference companies (RELIANCE, TCS, HDFCBANK, INFY, ICICIBANK), never later than the last session that is over (before 16:00 IST and until the evening refresh, the previous trading day). The share price is the company's own close on that day (`price_daily`), never a mid-session price; `as_of` and `company.price_as_of` are that close. The "Today" inputs (Brent, the FBIL rupee series, inflation, repo, GDP, the EIA outlook) are one snapshot per close, cut to points on or before it, stored in `stress_inputs` and used by every page of that close. A stored page from an older close, another model version or another rupee source is never served: it is rebuilt on the current close, from its stored statements when the company has reported nothing newer (seconds, no provider call). The nightly run rebuilds those pages first.
- **Internal notes (SL-11).** `company.notes` and `company.exposure_notes` are no longer in the payload; the build logs them. `today_inputs.warnings` was already left out.
- **Real shocks (SL-10).** The company's closes are the long weekly history, the chart's price-MAX section (read through the store) and the daily closes, put together from 1 Jan 2018 to the latest close; when the site holds nothing before 2022 they are fetched once from the provider and kept in `price_history_long`. The Nifty 50's older years are fetched a year at a time and kept (`stress:nifty:past`); the recent years come from the site's own index history.
- **Small fixes (SL-12).** The i button is never upper-cased by its label; text boxes are 16 px on phones; on a phone "Share feedback" (site-wide) is a small round icon that steps aside while the page scrolls down; Compare two says "about the same" only under half a point of EPS, otherwise names the company that takes the bigger hit.
- **The team's check (`stress_check.py`).** Its default close is the screener's `as_of`, which is a calendar date (it read 14 Nov, a Saturday, on 14 Nov). Run it with `--close <latest trading day>` (for example `--close 2026-11-13` over a weekend).

## Profit model 1.1 (26 Dec 2026)

`MODEL_VERSION` is `stress-1.1`. Checked on 222 companies and 1,576 company-years (FY19 to FY26): each year replayed from the figures reported the year before, with the settings its **earlier** years gave, against the EBITDA margin reported.

| | 1.0 | 1.1 | "no change" |
| --- | --- | --- | --- |
| Average gap, margin points | 5.0 | 3.8 | 4.1 |
| Average gap in years with a cost shock | 6.0 | 4.8 | |
| Direction right, all years | 60% | 61 to 62% | |
| Direction right, cost-shock years the margin moved 1 point or more | 59% | 68% | |
| Direction right, oil and gas companies | 43% | 65 to 68% | |
| Margin really moved, for each point the model said | 0.28 | 0.69 | |

What was wrong, and the rule now:

- **Pay was fixed.** Every fall in volume landed on profit in full. Pay and other expenses now move with volume by 80% (`var_emp`, `var_opex`).
- **General inflation was treated like a crude shock.** Companies recover nearly all of it: `infl_pass` 95%, beside `pass_through` 85% for materials, fuel and imports.
- **A refiner gained from dear crude.** Revenue and materials moved by the same percentage, so the rupee gap between them grew. A company with both `crude_rm` and `crude_rev` (`Exposure.spread`) now passes its crude-linked material cost into prices rupee for rupee. A producer (`crude_rev` alone) still gains.
- **Exporters kept the whole rupee gain.** Past margins show about half (`EXPORT_KEEP`).
- **The lockdown quarter was held for a year.** The 2020 scenario is now April 2020 to March 2021 on average. Airlines, hotels, cinemas, travel services and airports carry a `travel` share: the volume they lost that year, used in place of the economy's fall. A reader's own demand number replaces it.
- **Company settings** come from the company's own past margins, pulled to the general values unless its years clearly say otherwise (`own_settings`). The back-test no longer counts a price rise as volume as well (`implied_margin`), and FY20 is shown but not counted where the lease rule (Ind AS 116) moved rent out of operating costs (`basis_change`).

What it still cannot do: most big moves in a margin have causes outside these shocks (competition, one-off orders, product mix). In the years a margin fell by more than 5 points (middle value 7.8), the model put the fall at 1.3 (middle value). About 40 companies fit slightly worse than before (Asian Paints: average gap 2.2 points, was 1.8). It is a stress test, not a forecast.

The `travel` shares are set from the revenue these industries reported for FY21, so the lockdown scenario is fitted to that year for them, not tested on it.

Stored pages carry the model version, so every page is built again: on the next visit from the stored statements, or by the nightly `stress` job.
