# Task #588: Global Desk Part 7, World markets screen

Task words, as given with the task (7 Dec 2026): Part 7 of docs/WORLD.md, "World markets screen". Build GET /api/world/markets (public, one cached
answer, every tile with value, change, source, delay, as-of, class and a one-line India angle; `wording.problems` on every line; a dash with its
reason when missing, never a guess). Tiles: indices, US futures, FX, rates (US 2Y/10Y, India 10Y), commodities, crypto, GIFT Nifty (D3), US VIX, plus
compact FinLit gauges. Page /world/markets, linked from Markets today ("All world markets"), classified in seo.py. Any chart file listed in the
ChartZoomCoverage test. The job in the registry with SLA, memory weight, limit and LIMIT_POLICY, plus a JOBS.md row. Register rows and topic names
for any new source. The shared FinLit User-Agent on every request. Keep Markets today's World markets section working. Port by hand, never merge:
lab-global-em, the lab-global-nonus GIFT Nifty functions, lab-global-flow if useful. One migration only if needed (now 199: 194 to 197 were taken on
main while this was open). Decisions D57-D60 only.

The spec: the design report's Part 7 ("One cross-asset screen ... with an India 'why it matters' line on every tile"; Indian ADRs beside their NSE
price with the implied premium or discount; currencies; rates with India 10Y; commodities; volatility; "the existing globe is coloured by proxy
move or session status"; "Every tile shows source, delay and as-of"; "DXY labelled as the Fed broad dollar index when that is the source";
"Tile-to-register tests; weekend and US-holiday states") and the zero-budget report's Part 7 lines, which win where they differ ("Tiles: from Yahoo
and official series, plus a Live strip of TradingView widgets (Part 25)"; "New tiles: GIFT Nifty, India 10Y, US VIX and the computed gauges (Part
26)"; "Lab port: both halves of lab-global-em"; "A tile whose sources all fail shows its last value greyed, with its age"; GIFT Nifty's stale-data
rule: "if the feed is more than 15 minutes old, the tile flips to 'Overnight India proxies' and lists each instrument's move. No 'set to open
higher' wording").

Shots are in `docs/tasks/588-shots/`: this branch on a local database (`finlit_shots_588`, Redis db 11, API 8588, Vite preview 5188), filled by real
`world-screen`, `world-markets` and `world-gauges` runs against the live sources (Yahoo Finance, NSE IX, Cboe, CCIL, Coinbase, the World Bank, the
Federal Reserve). The local copy has no FinLit price store, so the Nifty 50 closes and the five NSE closes behind the GIFT Nifty gap and the ADR table
were loaded from Yahoo's daily bars into `flows_index` and `daily_candles` for the demo only; on the server FinLit's own jobs fill them. Every view
was checked for sideways scroll and console errors by `shots588.mjs` (none on /world/markets; the only console lines were 503s from Markets today's
other feeds, which the local copy does not run). Each file is under 200 KB.

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | "GET /api/world/markets: public, one cached answer" | Done | `world/screen_api.py`: a minute in the process, 5 minutes in Redis, `Cache-Control: public, max-age=60`, cleared by the job (`forget()`); no sign-in (`test_the_public_route_answers_every_tile_or_a_dash_and_why`, which also checks the second call comes from the cache) |
| 2 | "every tile with value, change, source, delay, as-of, class and a one-line India angle" | Done | `screen.serve()`: value, d1 (percentage points for a yield, 24 h for crypto, a month for a monthly price), w1, m1, the month's line, source, delay, asOf with its kind, state, `class` (index, future, fund, ADR, currency, rate, commodity, crypto, volatility index) and `india` on every tile, blank or not (D57, D58); top-*.jpg, rates-*.jpg, crypto-*.jpg |
| 3 | "wording.problems on every line" | Done | `test_every_line_finlit_writes_describes_and_never_advises` runs `finlit.wording.problems` over every label, India line, instrument note, tab line, proxy line, EM line and the disclaimer; GIFT Nifty's line calls its price "a market-implied level for the Nifty, not a forecast of its open" (no "set to open higher") |
| 4 | "a dash with its reason when missing, never a guess" | Done | `serve()` returns no value and the first reason: paused, no key, the last read failed and why, too old with its date and limit, or nothing stored yet naming the job (`test_a_tile_without_a_figure_shows_a_dash_and_the_reason_never_a_guess`); the page prints "Why it is blank:" |
| 5 | Zero-budget: "A tile whose sources all fail shows its last value greyed, with its age" | Done | `serve()` adds `last` (value, day, source, age in days) to a blank tile whose newest figure is too old; the tile shows it greyed with "Last figure: 20 Nov 2026, CCIL; 17 days old, so not shown as current." and "Why it is not current:" (backend and page tests); it is never used as the value |
| 6 | Tiles: indices | Done | S&P 500, Nasdaq, Dow, Russell 2000, FTSE 100 (through its tracker fund, labelled), DAX, CAC 40, Euro Stoxx 50, Nikkei 225, Hang Seng, Shanghai, KOSPI, Taiwan, ASX 200, Straits Times (top-*.jpg) |
| 7 | Tiles: US futures | Done | S&P 500, Nasdaq 100 and Dow E-mini front months (Yahoo ES=F, NQ=F, YM=F), class "future" |
| 8 | Tiles: FX | Done | the rupee (Yahoo, then FBIL, then FRED), the ICE dollar index and the Fed's broad dollar index as two tiles each named for what it is ("DXY labelled as the Fed broad dollar index when that is the source": D57), euro, pound, yen, yuan |
| 9 | Tiles: rates (US 2Y/10Y, India 10Y) | Done | US 2-year and 10-year (H.15, Treasury, Yahoo), Fed funds, India 10-year from CCIL's tenor-wise yields (the central government bond of the 9-10 year bucket), ECB, Bank of England and Bank of Japan rates; a yield moves in points (rates-*.jpg) |
| 10 | Tiles: commodities | Done | Brent, WTI, natural gas, gold, silver, copper futures (with the EIA and the keyed spot prices behind Brent, WTI and gold) and the Pink Sheet's monthly palm oil, soybean oil, coal, urea and DAP (change from the month and the year before) |
| 11 | Tiles: crypto | Done | bitcoin and ether from Coinbase's 24-hour stats, week and month from Yahoo's daily closes ("week and month from Yahoo Finance"; crypto-*.jpg) |
| 12 | Tiles: GIFT Nifty (D3) | Done | NSE IX's market watch (contract, last trade, session line), then its daily bhavcopy settlement; the gap to the Nifty 50's last close with the cost-of-carry caveat (top-*.jpg) |
| 13 | GIFT Nifty's 15-minute rule, "Overnight India proxies" | Done | `gift_block()`: a last trade more than 15 minutes old, a settlement only or no figure shows FinLit's overnight India signal (compact gauge) and INDA, EPI, SMIN and the five ADRs with each move (`test_gift_nifty_older_than_15_minutes_shows_the_overnight_india_proxies`, page test) |
| 14 | Tiles: US VIX | Done | Yahoo ^VIX, Cboe's daily history CSV behind it (class "volatility index") |
| 15 | "plus compact FinLit gauges" | Done | the "FinLit gauges" tab: Part 26's `GaugeTile` in its compact form, "Computed by FinLit ...", each linking its method (gauges-*.jpg) |
| 16 | Indian ADRs "beside their NSE price, with implied premium or discount" | Done | the Funds and ADRs tab: INFY, WIT, HDB, IBN, RDY tiles and a table of each ADR in rupees per Indian share beside its NSE close with the premium, from the ADR premium gauge's stored inputs (funds-*.jpg; `test_each_adr_beside_its_nse_close_in_rupees`) |
| 17 | Lab port: "both halves of lab-global-em" | Done | ported by hand: the country list, `latest_two` and the World Bank indicators (`worldbank-wdi`, new register row) and each country's Yahoo index symbol; the Emerging markets tab shows India beside sixteen economies (em-*.jpg) |
| 18 | Port the lab-global-nonus GIFT Nifty functions | Done | `gift_cue` and `parse_nseix` ported by hand into `world/screen_feeds.py` (NSE IX market watch, status, daily reports, bhavcopy) |
| 19 | "lab-global-flow if useful" | Not ported, with the reason | its `global_flow.py` (and lab-global-nonus's `world_flow.py`) are company-by-company flow boards for the Trading Lab, not the cross-asset screen (WORLD.md, Part 7) |
| 20 | Zero-budget: "plus a Live strip of TradingView widgets (Part 25)" | Done | above the tabs through Part 25's one wrapper (`LiveWidget slot="strip"`): loaded only when seen or tapped, the site's theme, FinLit's own figures with the reason when it cannot load (page test "the Live strip sits above the tiles") |
| 21 | Design report: "The existing globe is coloured by proxy move or session status" | Done | the side column's "Where the markets are": the dashboard's `Globe` (each market where it is, coloured by its last day's move, open or closed now; India marked), from Markets today's tracker (page test, top-desktop-*.jpg) |
| 22 | Page /world/markets | Done | `pages/WorldMarkets.tsx` (route in App.tsx, the Markets menu with New for 14 days; tabs kept in the address, arrow keys move between them) |
| 23 | "linked from Markets today ('All world markets')" | Done | the World markets section's head: "All world markets" beside "Sources" (markets-today-link-desktop.jpg, markets-today-link-phone.jpg; page test reads MarketsToday.tsx) |
| 24 | "classified in seo.py" | Done | `world/markets` public and indexed with its title and description (`tests/test_seo.py` passes) |
| 25 | "Any chart file listed in the ChartZoomCoverage test" | Done | `components/world/MarketTile.tsx` (its month line, no axis: the moves are written beside it) is in the inventory with its reason; the globe is the dashboard's component, already covered |
| 26 | "The job in the registry with SLA, memory weight, limit and LIMIT_POLICY, plus a JOBS.md row" | Done | `Job("world-screen", refresh-world-screen --max-minutes 2)`: every 5 minutes, SLA 1 hour, 70 MB, limit 5 minutes, priority 26, LIMIT_POLICY note; JOBS.md row (`test_the_world_screen_job_is_declared`, `test_jobs*`) |
| 27 | "Register rows and topic names for any new source" | Done | `cboe-vix-csv`, `ccil-yields`, `coinbase-ticker`, `nseix-live`, `nseix-bhavcopy` now in use (Part 7); new `worldbank-wdi` (group `em-economies`, named in `topics.py`) (`test_every_tile_reads_register_rows_named_by_topic_and_links_a_real_driver`) |
| 28 | "Shared FinLit UA on every request" | Done | every reader goes through the adapters' paced `Http`, which sends FinLit's User-Agent (`adapters/http.UA`); NSE IX, whose firewall drops a User-Agent with a web address, gets the same name without the scheme (`series.UA_PLAIN`); the job test checks the User-Agent of every request |
| 29 | "Keep Markets today's World markets section working" | Done | the section is unchanged apart from the two links in its head; the Markets today tests pass (markets-today-link-*.jpg) |
| 30 | "Migration only if needed" | Done | migration 207 (renumbered from 199, which another task took on main; `world_quotes_live`, one row per symbol and source, overwritten); closes stay in `world_quotes_daily` under its seven classes, so no stored class changed (`test_etf -k migration_numbering` passes) |
| 31 | "Decisions D57-D60 only" | Done | D57 tiles and sources, D58 the India line, D59 freshness, open or closed and the 15-minute rule, D60 who sees it and how it is served |
| 32 | Weekend and US-holiday states (design report's proof of done) | Done | `test_a_market_shut_inside_its_hours_reads_closed_and_its_last_day_is_a_close` (a holiday inside regular hours reads Closed; a session's price becomes a close only once it is over) |
| 33 | Plan: Free | Done | public route and page, header marked free, indexed (D60) |
| 34 | Screenshots: desktop 1280 and phone 390, light and dark, at most 200 KB each, no sideways scroll, no console errors | Done | `docs/tasks/588-shots/` (see the list below) |

## Tests

- Backend: `tests/test_world_screen.py` 19 passed; every `tests/test_world_*.py`, `test_jobs*`, `tests/test_seo.py` and
  `test_worker_commands_static`: 861 passed, 1 skipped; `test_etf -k migration_numbering` passed after merging origin/main.
- bandit `-ll -r finlit`: no Medium or High findings.
- Frontend: `WorldMarkets.test.tsx` 13 passed; vitest over `src/components` (with `ChartZoomCoverage.test.tsx`), `src/pages`, `src/lib` and
  `src/styles`: 639 files, 5830 tests passed; `tsc -b` clean; lint 0 errors, no warnings in the new or changed files; `vite build` passes.

## Shots

- `crypto-desktop-dark.jpg` (29 KB): the Crypto tab (Coinbase, 24 h, week and month from Yahoo's closes)
- `crypto-desktop-light.jpg` (30 KB): the Crypto tab (Coinbase, 24 h, week and month from Yahoo's closes)
- `crypto-phone-dark.jpg` (29 KB): the Crypto tab (Coinbase, 24 h, week and month from Yahoo's closes)
- `crypto-phone-light.jpg` (30 KB): the Crypto tab (Coinbase, 24 h, week and month from Yahoo's closes)
- `em-desktop-dark.jpg` (52 KB): the Emerging markets tab (India beside sixteen economies)
- `em-desktop-light.jpg` (55 KB): the Emerging markets tab (India beside sixteen economies)
- `em-phone-dark.jpg` (33 KB): the Emerging markets tab (India beside sixteen economies)
- `em-phone-light.jpg` (34 KB): the Emerging markets tab (India beside sixteen economies)
- `funds-desktop-dark.jpg` (170 KB): the Funds and ADRs tab and, below it, the ADR table's place
- `funds-desktop-light.jpg` (172 KB): the Funds and ADRs tab and, below it, the ADR table's place
- `funds-phone-dark.jpg` (99 KB): the Funds and ADRs tab and, below it, the ADR table's place
- `funds-phone-light.jpg` (101 KB): the Funds and ADRs tab and, below it, the ADR table's place
- `gauges-desktop-dark.jpg` (65 KB): the FinLit gauges tab (compact gauge tiles)
- `gauges-desktop-light.jpg` (66 KB): the FinLit gauges tab (compact gauge tiles)
- `gauges-phone-dark.jpg` (66 KB): the FinLit gauges tab (compact gauge tiles)
- `gauges-phone-light.jpg` (66 KB): the FinLit gauges tab (compact gauge tiles)
- `markets-today-link-desktop.jpg` (104 KB): Markets today's World markets section with "All world markets"
- `markets-today-link-phone.jpg` (39 KB): Markets today's World markets section with "All world markets"
- `rates-desktop-dark.jpg` (85 KB): the Rates tab (US, India's 10-year from CCIL, the central banks; the ECB rate's dash with its reason)
- `rates-desktop-light.jpg` (86 KB): the Rates tab (US, India's 10-year from CCIL, the central banks; the ECB rate's dash with its reason)
- `rates-phone-dark.jpg` (83 KB): the Rates tab (US, India's 10-year from CCIL, the central banks; the ECB rate's dash with its reason)
- `rates-phone-light.jpg` (84 KB): the Rates tab (US, India's 10-year from CCIL, the central banks; the ECB rate's dash with its reason)
- `top-desktop-dark.jpg` (121 KB): the page top: the count line, GIFT Nifty, the Live strip, the tabs, the side column with the globe
- `top-desktop-light.jpg` (123 KB): the page top: the count line, GIFT Nifty, the Live strip, the tabs, the side column with the globe
- `top-phone-dark.jpg` (49 KB): the page top: the count line, GIFT Nifty, the Live strip, the tabs, the side column with the globe
- `top-phone-light.jpg` (49 KB): the page top: the count line, GIFT Nifty, the Live strip, the tabs, the side column with the globe

On 10 Dec 2026 Yahoo Finance answered HTTP 429 to the machine that took the shots, so the local copy's Yahoo tiles show the closes stored on 7 Dec, each with its day, and the Nifty 50 and NSE closes stop at 4 Dec: the GIFT Nifty box therefore shows "No gap to the Nifty 50" with its reason, and the ADR table gives the ADR premium gauge's reason (more than 5 days old) instead of rows. Both are the rules working; the rows themselves are proven by `test_each_adr_beside_its_nse_close_in_rupees` and the page test. GIFT Nifty (NSE IX), bitcoin and ether (Coinbase), the US VIX close (Cboe) and India's 10-year (CCIL) were read live for the shots.

