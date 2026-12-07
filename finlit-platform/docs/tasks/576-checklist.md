# Task #576: Global Desk Part 1, the world data store and a clean public world-markets tracker

Task words, as given with the task (7 Dec 2026): Part 1 of docs/WORLD.md, "World data store and clean-up of the public tracker". One store for
world prices, rates and FX that feeds every screen; the official fetchers move from `lab/global_cues.py` into a shared `world/series.py`; a new table
`world_quotes_daily` (migration 183); a light job `world-markets`; `global_markets.py` reads the store; freshness datasets; on the Dashboard and
Markets today every world row shows its source, its delay and an as-of time; a missing row shows a dash and its reason; tests that every public row
maps to a register row, and the no-key dash.

Review of 7 Dec 2026 (coordinator), word for word where quoted: "Keep every row that is shown live today, with its value. That covers the index
levels, world gold and the FTSE 100 tracker row. Keep the FRED, Twelve Data, EODHD and Yahoo fetch paths that feed them, and store their values in
`world_quotes_daily` under their own register source." "A dash with its reason appears only when the data really is missing: no key set, the fetch
failed, or the data is stale beyond its limit." "Restore `ftseTracker.test.tsx`." The register describes the sources; decisions start at D30
(Part 23 holds D26 to D29).

Shots are in `docs/tasks/576-shots/`. Before: the live site's /markets (World markets section) on 7 Dec 2026, and the Dashboard's Global markets card
from this branch's base code with the live site's own `/api/global-markets` answer (the live Dashboard needs a sign-in). After: this branch on a
local database (`finlit_test_576`, Redis db 12, API 8576, Vite 5176), signed in as a local free member. A real `world-markets` run stored the official
series (Fed H.15 and H.10, New York Fed, EIA); FRED does not answer from this sandbox and no market-data key is set here, so the index, gold, FTSE 100
fund and rupee closes in the after shots are the live site's own closes of 7 Dec 2026 (its `/api/global-markets` 1-month lines), loaded into
`world_quotes_daily` under the source that gave each on the live site (FRED, EODHD, FBIL).

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | "One store for world prices, rates and FX that feeds every screen" | Done | `world_quotes_daily` (migration 183) filled by `backend/finlit/world/markets.py`; `/api/global-markets` reads only the store and the register; the Dashboard card, Markets today's tiles and the Live strip's fallback tiles all read that one answer (`frontend/src/lib/worldRows.ts`) |
| 2 | "Move the official fetchers from `lab/global_cues.py` into a shared `world/series.py` that both the Lab and the public pages use" | Done | `world/series.py` (fetchers, parsers, deadline clock, `collect`, `refresh`, unchanged in behaviour); `lab/global_cues.py` and `world/adapters/us_rates.py` import them; test_the_lab_and_the_adapters_read_the_one_set_of_fetchers; `tests/test_lab_global.py` passes |
| 3 | "Keep the `macro_points` `glob.*` keys" | Done | `series.SERIES` keeps every `glob.*` key; the same test asserts the set; the Lab's Global cues tests pass |
| 4 | "New table `world_quotes_daily` (symbol, date, close, prev, source, class) in migration 183" | Done | `backend/finlit/migrations/183_world_quotes.sql`: the six columns plus `fetched_at`; key (symbol, date, source); class index, fund, commodity, fx or rate; index (symbol, date DESC). No other table changed. `test_etf.py -k migration_numbering` passes after merging main (183 is unique; 184 is main's) |
| 5 | "A light job `world-markets`, declared in `jobs/registry.py` with an SLA, memory weight and time limit, plus a JOBS.md row" | Done | `Job("world-markets", ("refresh-world-markets", "--max-minutes", "2"), priority=21, max_runtime_min=5, weight_mb=60, interval_min=60, sla=Sla("hours", 3))`, its LIMIT_POLICY line (3 minutes of room); `worker.py` command; docs/JOBS.md row; test_the_world_markets_job_is_declared. Hourly, as the old tracker's 1-hour cache was |
| 6 | "`global_markets.py` reads the store" | Done | `collect` reads `world_quotes_daily`, the register and the job's reasons; the FRED, Twelve Data and EODHD fetches moved into `world/quotes.py`, run by the job; test_the_job_fills_the_store_with_every_row_and_the_page_shows_them |
| 7 | "Add the new datasets to `freshness.py`" | Done | `world_indices` (S&P 500), `world_rates` (US 10-year) and `world_crude` (Brent), owned by `world-markets`; test_freshness_judges_the_store |
| 8 | "every row shows its source, its delay ("Delayed 15 min" or "End of day") and an as-of time" (Dashboard) | Done | Each row's line "source · delay · as of date": "FRED · End of day · as of 4 Dec" (US indices, Nikkei), "EODHD · End of day · as of 4 Dec" (Europe, Hong Kong, Shanghai, the FTSE 100 fund), "EODHD · End of day · as of 6 Dec" (gold), "FBIL · Daily reference rate, 13:30 IST · as of 4 Dec"; vitest "every row with a figure, index levels and gold included, names its source, delay and as-of date"; shots `after-dashboard-*`, `after-dashboard-expanded-*`, `after-dashboard-expanded-rows-*` |
| 9 | Same, on Markets today ("and wherever it appears") | Done | World markets tiles: each tile's small line is the same "source · delay · as of date"; the Live strip's fallback tiles too; vitest "Markets today's World markets tiles …", "the Live strip's fallback tiles …"; shots `after-markets-*` (all 17 rows opened) |
| 10 | "Keep every row that is shown live today, with its value" (index levels, world gold, the FTSE 100 tracker row) | Done | All 13 rows of the live answer keep their figures (S&P 500, Nasdaq, Dow, FTSE 100, DAX, CAC 40, Nikkei 225, Hang Seng, Shanghai, gold, Brent, rupee, US 10-year), plus WTI, the dollar index, the euro and the US 2-year; `test_every_public_row_maps_to_a_register_row`; shots |
| 11 | "Keep the FRED, Twelve Data, EODHD and Yahoo fetch paths that feed them, and store their values under their own register source" | Done | `world/quotes.py`: FRED (SP500, NASDAQCOM, DJIA, NIKKEI225, DEXINUS), Twelve Data (indices, XAU/USD), EODHD (index codes, XAUUSD, ISF and VUKE), stored as `fred-csv`, `twelvedata-free`, `eodhd-free`; test_the_market_feeds_parse_as_before, test_the_job_fills_the_store_with_every_row_and_the_page_shows_them (against a fake network). Yahoo fed no public tracker row before this change (the old `global_markets.py` had no Yahoo path); the Lab's Yahoo path is unchanged |
| 12 | "Each row still shows source · delay · as-of: "Delayed 15 min" or "End of day", as the source actually gives it" | Done | The delay comes from the register row of the source that gave the newest close (`markets.DELAY`, `DELAY_OF`); every row's sources give daily closes, so each says "End of day" (H.10's "End of day, published weekly"; FBIL's "Daily reference rate, 13:30 IST") |
| 13 | "A dash with its reason appears only when the data really is missing: no key set, the fetch failed, or the data is stale beyond its limit" | Done | `markets.pick`: no key ("Not connected yet: this series needs a market-data key on the server (EODHD or Twelve Data)."), the fetch's own reason, a paused source, or a close older than its limit (10 days; weekly 21, monthly 50, EIA 16); test_the_no_key_dash, test_pick_follows_the_chain_the_console_switch_the_newest_day_and_the_age_limit, test_the_job_asks_only_for_series_not_fetched_lately_and_a_silent_source_leaves_it_partial; vitest "a row whose data is missing has a dash and its reason" |
| 14 | "Restore `ftseTracker.test.tsx`" | Done | `frontend/src/components/dashboard/ftseTracker.test.tsx` as on main, passing; the "via ISF fund" label, the price in pence and the note are back (shot `after-dashboard-expanded-rows-*`) |
| 15 | Test: every public row maps to a register row and carries its source, delay and as_of | Done | `test_every_public_row_maps_to_a_register_row` |
| 16 | Test: "the no-key dash" | Done | `test_the_no_key_dash` (with and without the key) |
| 17 | Wording: "describe, never advise"; "say 'source', 'delay' and 'as of'" | Done | test_the_words_describe_and_never_advise (`finlit.wording.problems` over every reason and label); vitest "wording" over the three screens |
| 18 | "Background jobs never stop or weaken." | Done | No job changed except the new one; `global-cues` keeps its schedule, limit and fetches (it imports them); `world-markets` only adds work |
| 19 | WORLD.md, MAINTAINER-MAP.md and JOBS.md | Done | WORLD.md: Part 1 row Done, decisions D30 to D32, "Part 1: what is in place"; MAINTAINER-MAP.md Global Desk line; JOBS.md `world-markets` row |
| 20 | TASK-PROMPT: before and after shots, 1280 and 390, light and dark, at most 200 KB each | Done | `576-shots/` below; every file is under 200 KB |

## Shots (`docs/tasks/576-shots/`)

- `before-markets-{desktop,phone}-{light,dark}.png`: the live /markets World markets section, 7 Dec 2026: figures, but no row named its source,
  delay or date.
- `before-dashboard-{desktop,phone}-{light,dark}.png`: the Dashboard card before this change (the live answer): no source or delay on any row.
- `after-markets-*`: all 17 World markets tiles opened: every index level, the FTSE 100 fund in pence, gold, crude, the rupee, the dollar, the euro
  and the yields, each with "source · delay · as of date".
- `after-dashboard-*`: the card as first seen (the default US region): S&P 500 7,405.98, Nasdaq Composite 24,186.78 and Dow Jones 50,760.79, each
  "FRED · End of day · as of <date>".
- `after-dashboard-expanded-*`: the expanded card: the globe, the continent tiles and the first rows.
- `after-dashboard-expanded-rows-*`: Europe (the FTSE 100 "via ISF fund" with its note), Asia and the commodities (gold $3,793.52, "EODHD · End of
  day · as of 6 Dec"), each row with its source, delay and date.

## Upgrades (beyond the brief)

- The dollar index (broad, H.10), the euro (H.10), WTI (EIA) and the US 2-year yield (H.15) join the tracker: all from official publishers.
- The world rows share one helper (`lib/worldRows.ts`) so the three screens cannot drift apart; a dollar rate shows 4 decimals.
- The job asks a publisher only when its series was not fetched recently (3 hours official, 45 minutes market), so the Lab job and this job do not
  ask twice; EODHD's answers are kept 12 hours in Redis.
- Freshness now also watches the index levels (`world_indices`).

## Open

- A delayed intraday refresher ("Delayed 15 min") is not built: every row's source gives daily closes.
- CCIL's India 10-year stays planned (its own part).
- The euro's H.10 series stopped at 23 Nov in the publisher's file on 7 Dec; the row says "as of 23 Nov".
- Live check after the deploy: `curl https://finlitventures.com/api/global-markets` (each row with `source`, `delay`, `as_of`), and the Dashboard
  card as a signed-in member.
