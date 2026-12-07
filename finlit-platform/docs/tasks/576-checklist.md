# Task #576: Global Desk Part 1, the world data store and a clean public world-markets tracker

Task words, as given with the task (7 Dec 2026): Part 1 of docs/WORLD.md, "World data store and clean-up of the public tracker". One store for
world prices, rates and FX that feeds every screen; the official fetchers move from `lab/global_cues.py` into a shared `world/series.py`; a new table
`world_quotes_daily` (migration 183); a light job `world-markets`; `global_markets.py` reads the store; freshness datasets; on the Dashboard and
Markets today every world row shows its source, its delay and an as-of time; a row with no clean source shows a dash and its reason; tests that every
public row maps to a register row whose display is public, and the no-key dash.

Shots are in `docs/tasks/576-shots/`. Before: the live site's /markets (World markets section) on 7 Dec 2026, and the Dashboard's Global markets card
from this branch's base code with the live site's own `/api/global-markets` answer (the live Dashboard needs a sign-in). After: this branch on a
local database (`finlit_test_576`, Redis db 12, API 8576, Vite 5176) after a real `world-markets` run against the publishers, with the live site's FBIL
rupee closes loaded into the local `macro_points`, signed in as a local free member.

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | "One store for world prices, rates and FX that feeds every screen" | Done | `world_quotes_daily` (migration 183) filled by `backend/finlit/world/markets.py`; `/api/global-markets` reads only the store and the register; the Dashboard card, Markets today's tiles and the Live strip's fallback tiles all read that one answer (`frontend/src/lib/worldRows.ts`) |
| 2 | "Move the official fetchers from `lab/global_cues.py` into a shared `world/series.py` that both the Lab and the public pages use" | Done | `world/series.py` (fetchers, parsers, deadline clock, `collect`, `refresh`, unchanged in behaviour); `lab/global_cues.py` and `world/adapters/us_rates.py` import them; test_the_lab_and_the_adapters_read_the_one_set_of_fetchers (the same objects in each module); `tests/test_lab_global.py` passes unchanged except its retry pause now set on `series` |
| 3 | "Keep the `macro_points` `glob.*` keys" | Done | `series.SERIES` keeps every `glob.*` key; the same test asserts the set; the Lab's Global cues tests pass |
| 4 | "New table `world_quotes_daily` (symbol, date, close, prev, source, class) in migration 183" | Done | `backend/finlit/migrations/183_world_quotes.sql`: the six columns plus `fetched_at`; key (symbol, date, source); index (symbol, date DESC); `world_sources.display` with its check. Applied on the test database; the integration tests write and read it |
| 5 | "A light job `world-markets`, declared in `jobs/registry.py` with an SLA, memory weight and time limit, plus a JOBS.md row" | Done | `Job("world-markets", ("refresh-world-markets", "--max-minutes", "2"), priority=21, max_runtime_min=5, weight_mb=60, windows MORNING and AFTER_CLOSE, sla=Sla("hours", 30))`, its LIMIT_POLICY line ("deadline: …", 3 minutes of room); `worker.py` command; docs/JOBS.md row; test_the_world_markets_job_is_declared. A real run on the local database fetched every official series in 13.2 s; the next run asked nothing (fetched within 3 hours) and returned ok |
| 6 | "`global_markets.py` reads the store" | Done | `collect` reads `world_quotes_daily` and `world_sources`; no fetch and no key left in the file (the FRED, Twelve Data and EODHD code is gone); test_the_endpoint_answers_everyone_from_the_store (a Lab-only row in the store is never shown) |
| 7 | "Add the new datasets to `freshness.py`" | Done | `world_rates` (US 10-year) and `world_crude` (Brent), owned by `world-markets`, judged against the US close; test_freshness_judges_the_store |
| 8 | "every row shows its source, its delay ("Delayed 15 min" or "End of day") and an as-of time" (Dashboard) | Done | Each row's second line "source · delay · as of date", e.g. "Federal Reserve (H.15) · End of day · as of 3 Dec", "FBIL · Daily reference rate, 13:30 IST · as of 4 Dec"; vitest "every row with a figure names its source, delay and as-of date"; shots `after-dashboard-expanded-rows-*` (the card's commodity and currency rows), `after-dashboard-*` (the card as first seen, US region) |
| 9 | Same, on Markets today ("and wherever it appears") | Done | World markets tiles: each tile's small line is the same "source · delay · as of date", figures first; the Live strip's fallback tiles too ("End-of-day figures, not live prices."); vitest "Markets today's World markets tiles …", "the Live strip's fallback tiles …"; shots `after-markets-*` |
| 10 | "A row with no clean source shows a dash and its reason" | Done | Index levels: "FinLit has no source it can show for index levels yet; live index prices are in the Live strip on Markets today." with "Open Markets today →" on the card; gold: "… MCX gold futures in rupees are in the Commodities tab of Market events."; a source with a key not set: "Not connected yet: … needs a key on the server, which is not set."; paused: "FinLit has paused … for now."; one line per reason, not per row. vitest "a row with no source FinLit shows has a dash and its reason …"; shots |
| 11 | "Sources come from the register (`world_sources`)" | Done | Every row's source, full name, credit line and delay come from the register row (`world/markets.py` `pick`); a source switched off in the Console stops showing at the next answer (test_pick_follows_the_chain_the_console_switch_and_the_newest_day) |
| 12 | "Part 25's widgets cover live index visuals" | Done | The index rows point to the Live strip on Markets today; the strip's fallback keys are now FinLit's rows that have a public source (`register_data.py`, tv-ticker-tape) |
| 13 | "Live `/api/global-markets` rows carry `source`, `delay` and `as_of`" | Done | `global_markets.row`: `source`, `sourceId`, `sourceName`, `sourceUrl`, `attribution`, `delay`, `as_of`, `class`, or `why`; tests in `test_global_markets_294.py` and `test_world_markets.py`; live check after deploy: `curl https://finlitventures.com/api/global-markets` |
| 14 | Test: "every public row maps to a register row that allows display" | Done | `test_every_public_row_maps_to_a_register_row_that_allows_display` (every chain source is a register row; every row with a figure has a `sourceId` whose display is public, never Yahoo or a free key) |
| 15 | Test: "the no-key dash" | Done | `test_the_no_key_dash` (with and without the key) |
| 16 | Wording: "describe, never advise"; "say 'source', 'delay' and 'as of'" | Done | test_the_words_describe_and_never_advise (`finlit.wording.problems` over every reason and label, and none of the words the brief rules out); vitest "wording" over the three screens |
| 17 | "Background jobs never stop or weaken." | Done | No job changed except the new one; `global-cues` keeps its schedule, limit and fetches (it now imports them); `world-markets` only adds work and skips nothing it is due |
| 18 | WORLD.md, MAINTAINER-MAP.md and JOBS.md | Done | WORLD.md: Part 1 row Done, decisions D26 to D28, "Part 1: what is in place"; MAINTAINER-MAP.md Global Desk line; JOBS.md `world-markets` row |
| 19 | TASK-PROMPT: before and after shots, 1280 and 390, light and dark, at most 200 KB each | Done | `576-shots/` below; the largest file is 193 KB |

## Shots (`docs/tasks/576-shots/`)

- `before-markets-{desktop,phone}-{light,dark}.png`: the live /markets World markets section, 7 Dec 2026: index rows and gold from FRED's index series and the free EODHD key (Trading Lab only under docs/GLOBAL-MARKETS.md),
  and no row named its source or delay.
- `before-dashboard-{desktop,phone}-{light,dark}.png`: the Dashboard card before this change (the live answer): no source or delay on any row.
- `after-markets-*`: the tiles with "source · delay · as of date"; index levels and gold as one dash line each with the reason, under the Live strip.
- `after-dashboard-*`: the card as first seen (US region): the dash rows and the reason with "Open Markets today →".
- `after-dashboard-expanded-*` and `after-dashboard-expanded-rows-*`: the expanded card: the globe, the continent tiles ("3 indices, live on Markets
  today"), and the commodity and currency rows each with source, delay and as-of date, and the sources line.

## Upgrades (beyond the brief)

- The dollar index (broad, H.10), the euro (H.10), WTI (EIA) and the US 2-year yield (H.15) join the tracker: all from official publishers.
- The public Sources page (`/world/sources`) says where each source's figures are shown ("On FinLit's public pages", "Trading Lab only").
- The world rows share one helper (`lib/worldRows.ts`) so the three screens cannot drift apart; a dollar rate shows 4 decimals.
- The job asks a publisher only when its series was not fetched in the last 3 hours, so the Lab job and this job do not ask twice.

## Open

- No public source for index levels or the world gold price yet (D27); the Live strip shows indices live. A clean source is one register row and one
  chain entry.
- A delayed intraday refresher ("Delayed 15 min") was not built: no clean source for it. Yahoo quotes are not stored.
- CCIL's India 10-year stays planned (its own part).
- The euro's H.10 series stopped at 23 Nov in the publisher's file on 7 Dec; the row says "as of 23 Nov".
- The Dashboard card keeps each member's chosen region; the default (US) now shows the dash line with the way to Markets today.
