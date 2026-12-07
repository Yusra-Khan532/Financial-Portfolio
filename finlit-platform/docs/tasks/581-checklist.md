# Task #581: Global Desk Part 26, FinLit-computed gauges

Task words, as given with the task (7 Dec 2026): Part 26 of docs/WORLD.md, "FinLit-computed gauges". Build `backend/finlit/world/gauges.py`: pure,
versioned formulas saved with their inputs in a new table (migration 191), so any day can be worked out again by hand; gold tests with at least
three hand-worked dates per formula. Gauges, in order of value: the overnight India signal; the dollar gauge (H.10 plus the rate gaps with the ECB,
BoE and BoJ); the India import-weighted commodity basket (Pink Sheet monthly, India's import weights); shipping-lane stress (PortWatch against 2025
averages, plus Drewry WCI and GDELT where available); the India VIX stand-in (realised volatility of the Nifty 50, stated as realised, not implied);
the Indian ADR premium against the NSE close, in rupees. Policy path and India activity pulse: build them if their inputs are reachable free,
otherwise list them as open with the reason. Reuse series.py, quotes.py, `world_quotes_daily`, the register and the adapters. Never invent or fill a
value: a missing input shows a dash with the reason. Every gauge carries "Computed by FinLit from <sources>", its as-of date and a link to its
method. Job `world-gauges` (SLA, memory weight, limit, LIMIT_POLICY note, JOBS.md row); hourly where the inputs allow, the monthly basket nightly.
API: GET /api/world/gauges (public, cached like /api/global-markets) and GET /api/world/gauges/{id} (inputs and history). A public page
/world/gauges titled "FinLit gauges", one tile per gauge (label, value, as-of, sources, a short "how it is computed" with the latest day's inputs),
linked from the Sources page's side column and from the Markets menu if that is one line next to "Global Desk sources"; styles/world.css (`wd-`);
the tile a reusable component (Part 7 reuses it). The spec (zero-budget report, Part 26): tiles labelled "Computed by FinLit from [sources]", with a
methodology link; each gauge stores its formula version and inputs; intraday where the inputs allow, nightly otherwise; gold tests per formula;
plan Free; "Each gauge reproduces by hand from its stored inputs for three dates". Decisions D45-D48 only.

Shots are in `docs/tasks/581-shots/`: this branch on a local database (`finlit_test_581`, Redis db 12, API 8581, Vite preview 5181), filled by a
real `world-gauges` run against the live sources on 7 Dec 2026 (Yahoo, ECB, Bank of England, Bank of Japan, PortWatch, Drewry, World Bank) and a
real `world-markets` run (EFFR, H.10). The local copy has no FinLit price store, so the Nifty 50 closes and the five NSE closes the ADR premium and
realised volatility read were loaded from Yahoo into `flows_index` and `daily_candles` for the demo only; on the server FinLit's own jobs fill them.
Every view was checked for sideways scroll and console errors (none; `shots581.mjs` reports each). Each file is under 200 KB.

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | "`backend/finlit/world/gauges.py`: pure, versioned formulas" | Done | `FORMULAS` (id, version, label, unit, cadence, staleness, sources, method, `work`); each `work_*` is a pure function of its inputs (`Calc`: value or reason, the rows, the sum written out, the lines beside it) |
| 2 | "saved with their inputs in a new table (migration 191), so any day can be worked out again by hand" | Done | `migrations/191_world_gauges.sql`: `world_gauges` (gauge, date, version, value, inputs JSON, sources, computed_at), key (gauge, date, version); `GET /api/world/gauges/{id}?date=` works a stored day out again; the page's history picker shows it (open-*.jpg) |
| 3 | "Gold tests: at least three hand-worked dates per formula" / "Each gauge reproduces by hand from its stored inputs for three dates" | Done | `tests/test_world_gauges.py`: overnight +1.40, −0.80, +0.71; ADR +1.46, +1.68, −2.00; dollar 1.75, 1.30, 2.28; basket 100, 110, 154.16, 102.30; shipping 0.0, 10.0, 35.0; volatility 16.29, 32.57, 0.00; each worked by hand in the test's comments, plus a blank day each with its reason |
| 4 | Overnight India signal ("INDA, EPI, SMIN and five ADRs, weighted by Nifty sector shares and corrected for the rupee") | Done | `work_overnight` (D45): US open to close in rupees, groups weighted by the Nifty 50 factsheet of 30 Nov 2026, SMIN beside the figure; live: +0.39% for 4 Dec 2026 (gauges-*.jpg, open-*.jpg) |
| 5 | Dollar gauge ("H.10 plus the rate gaps with the ECB, BoE and BoJ") | Done | `work_dollar` (D48): EFFR minus the ECB deposit rate, BoE Bank Rate and BoJ call rate, averaged; H.10 and its one-month change beside it; live: +1.30 points for 4 Dec 2026 |
| 6 | India import-weighted commodity basket ("Pink Sheet monthly, India's import weights") | Done | `work_basket` (D46): nine goods, 2025 Comtrade weights by HS code, 2025 = 100; live: 128.24 for Nov 2026. The weights are the 2025 figures read from UN Comtrade's public preview and fixed in the formula, so `lab-global-trade` was not ported for them |
| 7 | Shipping-lane stress ("PortWatch against 2025 averages, plus Drewry WCI and GDELT where available") | Done | `work_shipping` (D47): four lanes, 7-day average against 2025; the WCI ($4,308 on 3 Dec 2026) beside it; GDELT says it joins with Part 5; live: 30.3% for 29 Nov 2026 |
| 8 | India VIX stand-in ("realised volatility of the Nifty 50, stated as realised, not implied") | Done | `work_vol`: 20 log returns, sample sd × √252; the label "India VIX stand-in: Nifty 50 realised volatility" and the line "Realised: how much the Nifty 50 moved, not India VIX, which is implied by option prices." |
| 9 | Indian ADR premium ("against the NSE close, in rupees") | Done | `work_adr_premium`: ADR × rupee ÷ shares per ADR against the NSE close, ratios checked on 4 Dec 2026; live: +3.48% |
| 10 | "Policy path and India activity pulse: build them if their inputs are reachable free, otherwise list them as open with the reason" | Open, listed with the reason | `PLANNED` in gauges.py; shown under "Coming" on the page and in `/api/world/gauges` (`planned`): no reader yet for the Atlanta Fed tracker, FOMC projections, T-bill paths, RBI auctions, GST, power demand or vehicle sales; Part 8 brings them |
| 11 | "Reuse series.py, quotes.py, `world_quotes_daily`, the register and the adapters" | Done | the readers use the adapters' paced `Http`; the User-Agent is `series.UA`; EFFR and H.10 are read from `world_quotes_daily` (filled by `world-markets`); the new prices go into `world_quotes_daily` under their source (class `stock` added); register rows and topics in item 12 |
| 12 | "add register rows and topic names for new sources; topics.py must name every group" | Done | in use now: `boj-api`, `finlit-overnight-proxy`, `imf-portwatch`, `drewry-wci`; new: `ecb-policy-rates`, `boe-bank-rate` (`rates-world-policy`), `nse-indices-factsheet`, `un-comtrade-preview` (`reference-weights`); `register.validate` passes; `test_world_topics.py` passes |
| 13 | "Never invent or fill a value: a missing input shows a dash with the reason" | Done | every `work_*` returns no value and a reason when an input is missing; `stale()` blanks a too-old figure; the page shows "—" and "Why it is blank" (test "a blank gauge shows a dash and the reason, never a figure"; backend blanks in each gold test) |
| 14 | "Every gauge carries 'Computed by FinLit from <sources>', its as-of date and a link to its method" | Done | `credit`, `asOf`, `methodUrl` (`/world/gauges#<id>`, which opens that gauge's method) in every tile, full or compact (WorldGauges.test.tsx) |
| 15 | "Job `world-gauges` in jobs/registry.py (SLA, memory weight, limit, LIMIT_POLICY note) plus a JOBS.md row; hourly where the inputs allow, the monthly basket nightly" | Done | `Job("world-gauges", ..., max_runtime_min=8, weight_mb=150, interval_min=60, sla=Sla("hours", 3))`, LIMIT_POLICY entry, JOBS.md row; the Pink Sheet is read at most every 20 hours; measured 9.4 s and 131 MB on the local copy; `test_jobs*` pass |
| 16 | "GET /api/world/gauges (public, cached like /api/global-markets)" | Done | `gauges_api.py`: a minute in the process, 5 minutes in Redis, `Cache-Control: public, max-age=300`, cleared by the job; route test |
| 17 | "GET /api/world/gauges/{id} (inputs and history)" | Done | history (date, version, value) and one day's inputs with the sum; 404 for an unknown gauge, 400 for a bad date (route tests) |
| 18 | "A public page /world/gauges titled 'FinLit gauges', one tile per gauge (label, value, as-of, sources, a short 'how it is computed' with the latest day's inputs)" | Done | `pages/WorldGauges.tsx`; gauges-*.jpg, tiles-*.jpg (desktop 1280 and phone 390, light and dark) |
| 19 | "Link it from the WorldSources.tsx side column" | Done | the "FinLit gauges" box in the side column (sources-link-desktop.jpg, sources-link-phone.jpg) |
| 20 | "and from the Markets menu if that is a one-line addition next to 'Global Desk sources'" | Done | one line in `lib/nav.ts` after Global Desk sources (icon gauge, New for 14 days); the menu tests that count pages were updated (nav.test, nav43, menusJson553, pagesTab499) |
| 21 | "Use styles/world.css (`wd-` classes) and the WorldSources.tsx page patterns" | Done | `wd-g-*` classes; the page uses PageHeader, `wd-grid`, `wd-main`, `wd-side`, `wd-box`, `wd-disc` as the Sources page does; test checks every new class starts with `wd-`, no px font sizes and no px radii |
| 22 | "Keep the tile a reusable component (Part 7 will reuse it)" | Done | `components/world/GaugeTile.tsx` with `compact` and `level` (test "GaugeTile compact") |
| 23 | Plan: Free (D4) | Done | the routes need no sign-in; the page header is marked free |
| 24 | Wording: describe, never advise; "Computed by FinLit" label (D5) | Done | `test_every_line_finlit_writes_describes_and_never_advises` runs `finlit.wording.problems` over every label, line, method and reason; the frontend test checks the page and tile source |
| 25 | Screenshots: desktop 1280 and phone 390, light and dark, at most 200 KB, no sideways scroll, no console errors | Done | `docs/tasks/581-shots/` (14 files, largest 162 KB); `shots581.mjs` reports `sideways: false` and no errors in all four views, before and after opening a tile |

## Tests

- Backend: `tests/test_world_gauges.py` 17 passed; every `tests/test_world_*.py`, `test_jobs*`, `test_worker_commands_static`, `test_seo*` and
  `test_wording_544`: 656 passed; `test_etf -k migration_numbering` passed after merging origin/main (#1316 included).
- bandit `-ll -r finlit`: no Medium or High findings.
- Frontend: `WorldGauges.test.tsx` 10 passed; the full vitest run over src: 874 files, 7741 tests passed (the chart inventory in
  `ChartZoomCoverage.test.tsx` names the tile's small history line with its reason); `tsc -b` clean; lint 0 errors and 53 warnings, none in the new or changed files; `vite build` passes.

## Upgrades (beyond the brief)

- Any stored day can be picked on the page and worked out again with that day's inputs (the brief asked for the latest day's inputs).
- A history line per gauge (hover shows the day and figure; a click picks that day), with the low, high and count written out for readers who do
  not use the line.
- `/world/gauges#<id>` opens that gauge's method, so the method link on a compact tile elsewhere lands on the right place.
- The change from the figure before is written in the gauge's own terms (points for a % gauge) with an arrow and a word, in the text colour, since
  a rise is not good or bad for a stress or volatility reading.
- A crawler page entry (`seo.py`) so the page has its own title and description.

## Open

- Policy path and India activity pulse (no reader yet for their inputs; Part 8).
- GIFT Nifty beside the overnight signal (D3's source is not read yet).
- Yahoo's rupee rate barely moves in US hours, so the rupee correction in the overnight signal is small; a better intraday rupee source would sharpen it.
- GDELT shipping coverage beside the shipping gauge waits for Part 5's store.
- Tiles on the world markets screen (Part 7), lines in the brief (Part 11), factors in Part 14.
