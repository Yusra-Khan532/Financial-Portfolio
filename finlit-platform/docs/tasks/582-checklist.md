# Task #582: Global Desk Part 8, the economic calendar and world macro tiles

Task words, verbatim (the build brief for task #582, 7 Dec 2026):

> You are building Global Desk Part 8, "Economic calendar and world macro tiles" (workspace task #582, already claimed for you as in progress), in
> the repository at the root of your worktree, folder finlit-platform/.
>
> Your part's spec: "#### Part 8 — Economic calendar and world macro tiles (M)" in main_report.md (about line 602), and every Part 8 line in
> zero_budget_report.md (grep "| 8 |", "world-calendar", "consensus", "PMI", "nowcast"). The zero-budget version wins where they differ: per
> WORLD.md D6, consensus, PMI and rate odds ARE brought in now from free sources, each shown with its source, delay and as-of date.
>
> Your numbers: migration 192 ONLY. Decisions D49-D52 ONLY. Branch: claude/world-part-8 from the latest origin/main. Task number for docs/tasks/:
> 582.
>
> - On main: Part 1 (world/series.py, world/quotes.py, world/markets.py, world_quotes_daily), Part 2 (world/entities.py, the driver/event
>   taxonomy: link events to driver codes from there), Part 22 adapters/register/resolver, Part 25 widgets (a TradingView economic-calendar
>   widget, register group widget-calendar; the official release calendars are register group calendar-official; consensus and
>   consensus-india groups; pmi group). Reuse the register rows already there; add rows and topic names for any new source (world/topics.py must
>   name every group).
> - In open PRs, not yet on main (do not depend on their code; link by driver code / URL only): Part 3, Part 5, Part 9 (driver library at
>   /world/drivers/:code), Part 26. A calendar event's driver link can point at /world/drivers/<code> using Part 2's driver codes.
> - FRED needs a User-Agent with a product/version token; series.UA becomes "FinLit/1.0 (+https://finlitventures.com; market data)". Use that
>   form for any new fetch.
> - Times: store UTC, show IST; tests for US/UK/EU daylight-saving changes. Release-day polling must stay light (the server is a 2 GB box);
>   declare the job world-calendar in jobs/registry.py with SLA, memory weight, limit and LIMIT_POLICY note, plus a JOBS.md row.
> - The page /world/calendar follows the D11 rule in WORLD.md (no menu entry until Part 6; behind the world_desk switch like Parts 3 and 9 do:
>   members see a "not open yet" card, administrators see it). Use styles/world.css or a new world-calendar.css with wd- classes and the existing
>   page patterns (WorldSources.tsx, PageHeader).
> - Never invent a value: a blank actual, prior or forecast shows a dash with its reason. Every number carries its source and as-of.

Rows 1-12 are the brief; rows 13-33 the plan's Part 8 lines (main_report.md "#### Part 8" and the zero-budget report's Part 8 lines; the
zero-budget version wins where they differ). Backend tests: `backend/tests/test_world_calendar.py` (35 tests, named `test_...` below), recorded
answers in `backend/tests/fixtures/world/calendar/` (Nasdaq's JSON for 4 Dec 2026, the FOMC, ECB and Bank of Japan pages, a trimmed Cleveland
Fed file; read on 6-7 Dec 2026). Frontend (vitest): `frontend/src/pages/WorldCalendar.test.tsx` (7), `frontend/src/lib/worldCalendar.test.ts`
(6), `frontend/src/components/admin/WorldCalendarAdmin.test.tsx` (5). Shots: `docs/tasks/582-shots/` (a local build of this branch: API on port
8582, database `finlit_shots_582`, Redis db 13; the job run once against the live sources, which gave the FOMC, ECB and Bank of Japan meetings and
the Cleveland Fed nowcasts; Nasdaq did not answer this build machine, so its recorded day of 4 Dec 2026 (real figures) was written in with the
job's own writer; an administrator signed in, the `world_desk` switch off as on the live site).

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | "Economic calendar and world macro tiles" in finlit-platform/ | Done | `backend/finlit/world/calendar_data.py`, `calendar.py`, `calendar_api.py`; `frontend/src/pages/WorldCalendar.tsx`; shots `top-*`, `list-*`, `macro-*` |
| 2 | "migration 192 ONLY" | Done | `backend/finlit/migrations/192_world_calendar.sql` (`econ_events`, `econ_nowcasts`); `tests/test_etf.py -k migration_numbering` passes after merging origin/main (Part 3's 189 now on main) |
| 3 | "Decisions D49-D52 ONLY" | Done | `docs/WORLD.md` D49 (sources and merge), D50 (catalogue: importance, category, angle), D51 (forecast cell, blanks, surprise), D52 (job rhythm, tiles, PMI, odds) |
| 4 | "Reuse the register rows already there; add rows and topic names for any new source (world/topics.py must name every group)" | Done | Reused `nasdaq-econ-calendar`, `fomc-calendar`, `cleveland-fed-nowcast`, the `pmi` and `consensus-india` rows; added `ecb-mpm-calendar`, `boj-mpm-schedule`, `rbi-mpc-schedule`, `bls-schedule`, `peer-results-ir` and topic `calendar-peers`; test_register_topics_and_the_job; `tests/test_world_register.py` passes |
| 5 | "link events to driver codes from there" (Part 2's taxonomy) | Done | Every catalogue line names a Part 2 driver and event type; test_every_catalogue_line_describes_and_names_real_codes checks each code against `entity_data` |
| 6 | "do not depend on their code; link by driver code / URL only ... /world/drivers/<code>" | Done | No import from Parts 3, 5, 9 or 26; rows and tiles link `/world/drivers/<code>` (test_the_page_follows_the_desk_switch_and_shows_every_cell; WorldCalendar.test.tsx "lists the events by IST day ... the driver link") |
| 7 | "Use that form for any new fetch" (the User-Agent) | Done | `calendar.UA = "FinLit/1.0 (+https://finlitventures.com; market data)"`, set on the job's own client (`make_http`) for every request through Part 22's `Http`; test_register_topics_and_the_job asserts the string and the header |
| 8 | "store UTC, show IST; tests for US/UK/EU daylight-saving changes" | Done | `scheduled_at timestamptz` in UTC; IST on the page and in the API; test_times_through_every_summer_time_change (10 cases: US March and November, UK and EU March and October, Tokyo, India) and test_nasdaq_new_york_column_follows_new_yorks_clock |
| 9 | "Release-day polling must stay light (the server is a 2 GB box)" | Done | Probe `world-calendar`: a run only while a release is in its 35-minute window with no figure, at most every 5 minutes, one Nasdaq day (one small JSON); measured full read about 112 MB peak, 18 s; test_the_job_full_read_then_a_release_window |
| 10 | "declare the job world-calendar in jobs/registry.py with SLA, memory weight, limit and LIMIT_POLICY note, plus a JOBS.md row" | Done | `Job("world-calendar", ..., priority=25, max_runtime_min=6, weight_mb=120, windows=MORNING/AFTER_CLOSE, probe, min_gap_min=5, sla=30 h)`, LIMIT_POLICY "deadline: ..."; `refresh-world-calendar` in `worker.py`; JOBS.md row; freshness `world_calendar`; `tests/test_jobs*.py`, `test_worker_commands_static.py` pass |
| 11 | "no menu entry until Part 6; behind the world_desk switch ... members see a 'not open yet' card, administrators see it" | Done | Route `/world/calendar` in `App.tsx`, no menu row; API 403 `desk_closed` for members, open to administrators (test_the_page_follows_the_desk_switch_and_shows_every_cell); shots `closed-*` (visitor) and `top-*` (administrator, with the "Administrators only" note) |
| 12 | "Never invent a value: a blank actual, prior or forecast shows a dash with its reason. Every number carries its source and as-of." | Done | `blank_reason`, `forecast_cell` (D51); test_every_blank_has_its_reason_and_nothing_is_filled_in, test_the_forecast_cell_order; tiles carry source, delay and as-of or a reason (WorldCalendar.test.tsx "shows the policy, survey and macro tiles, each value with its source and date, each blank with its reason"); shot `list-*` |
| 13 | "An ECO-style calendar filtered to what reaches India, with an India angle on every event" | Done | Catalogue angle on every known release; an unknown one says "No India angle written for this release yet" and is importance 1 (test_an_unknown_release_is_low_with_no_angle); shot `list-*` |
| 14 | "`/world/calendar` in list and week views" | Done | List (per IST day) and week (Monday to Sunday) views; WorldCalendar.test.tsx "has a week view from Monday to Sunday and moves a week at a time"; shots `list-*`, `week-*` |
| 15 | "Filters: country (IN, US, EA, CN, JP, GB and more), importance (set by FinLit for India relevance), category" | Done | Country chips (the six in focus, then the others found, then "Other countries"), importance (high, medium and up, all), category; kept in the address; WorldCalendar.test.tsx "keeps the filters in the address"; worldCalendar.test.ts filters |
| 16 | "Each row: IST time, country, event, actual, prior ... India angle, driver link" | Done | Table columns Time (IST), Country, Event (title, category, India angle, driver link, time note), Actual (with the surprise), Forecast, Prior, Source; phones get cards with the same labels; shot `list-*` |
| 17 | "(no consensus)" (main report) | Replaced | The zero-budget version wins (D6): the consensus is shown, from Nasdaq's public JSON, with its source and as-of (D51) |
| 18 | "FOMC, RBI MPC, ECB and BoJ dates" | Done | FOMC, ECB and BoJ from their own pages once a week (test_the_official_meeting_pages); RBI MPC dates entered by editors from the RBI's press release (`rbi-mpc-schedule`), and Nasdaq's RBI row fills the decision; "Policy meetings" tile; shot `top-*` |
| 19 | "global peer results (Accenture, Nvidia, TSMC, ASML) linked to the IT/EMS read-through driver" | Done (editor-entered) | `PEERS` (Accenture, Nvidia, TSMC, ASML, Cognizant, EPAM, Micron, Microsoft) with drivers `it-peers` / `ai-capex`; dates entered in Console > World calendar from each company's investor-relations page (`peer-results-ir`); test_the_console_editor_and_the_yearly_import |
| 20 | "PMI headline with S&P Global attribution and link" | Done | "Business surveys (PMI)" tile: each PMI's latest reading, change, above or below 50, its readings line and credit (S&P Global for HSBC India, HCOB, RatingDog and US PMIs; ISM; China's NBS), from Nasdaq's actual column; shot `top-*` |
| 21 | "'Fed path odds' link to the Atlanta Fed tracker" | Done (link) | Policy tile: "Fed path odds" linking the Atlanta Fed Market Probability Tracker; the probability bars come with Part 26's gauges (open) |
| 22 | "event markers on Nifty and stock charts" | Partly | `GET /api/world/calendar/markers` and `components/world/EventMarkers.tsx` (`place()` tested in worldCalendar.test.ts); not drawn on the Nifty or stock charts yet, because those charts are public and the desk is still closed (open) |
| 23 | "world macro tiles with India angle" | Done | "World macro, read for India": US 10-year, broad dollar, Fed funds, Brent, gold, rupee from Part 1's store, each with source, delay, as-of, day and week change, driver link and angle, or a dash and Part 1's reason; shot `macro-*` |
| 24 | "Official schedules (Fed, ECB, BoJ, RBI press releases, MoSPI release calendar; BLS dates entered by editors because its site blocks scripts)" | Done | Fed, ECB, BoJ read by the job; RBI, MoSPI and BLS dates entered by editors (single or a yearly CSV list, checked then saved all or nothing); test_the_console_editor_and_the_yearly_import |
| 25 | "actuals from BLS, BEA, Treasury, ECB, e-Stat and MoSPI APIs" | Done differently | Actuals from Nasdaq's calendar (every country's release in one JSON), filled within 35 minutes of each release by the probe; a direct per-agency reader is not needed while Nasdaq answers (D49) |
| 26 | "SEC XBRL peer facts from a port of `lab-global-companies`" | Not done | Belongs with Part 13's company exposure layer; the calendar carries the peers' dates only (open) |
| 27 | "Table `econ_events` (country, code, title, scheduled_at, importance, driver, india_angle, source_url, actual, prior, unit, status)" | Done | Migration 192; values kept as printed ("56.6", "1,730K", "6.00%"), so the unit stays with the value, plus consensus, forecast cell and their sources |
| 28 | "Console page for the yearly seed" | Done | Console > World calendar: add or edit one, check and save a yearly CSV list, remove or cancel; audited; WorldCalendarAdmin.test.tsx (5); shot `console-*` |
| 29 | "light job `world-calendar` (MORNING, AFTER_CLOSE, every 30 min on release days)" / zero: "every 5 min in the 30 minutes after each scheduled release" | Done | MORNING and AFTER_CLOSE plus every 5 minutes for 35 minutes after each release (zero-budget rhythm, 5 minutes' margin) |
| 30 | "world factors (US10Y, broad dollar, EFFR, gold) added to `macro_indicator_defs` ... labelled 'Not validated'" | Not done | Adding inputs changes the Macro & Sector Outlook's scoring; left for Part 14, which measures their effect first (open) |
| 31 | "Timezone and US daylight-saving tests; schedule import tests; actual-fill tests; live check on a release day" | Done except the live check | DST tests (row 8); test_the_console_editor_and_the_yearly_import; test_the_job_full_read_then_a_release_window (the actual fills); the live check waits for the merge and the switch |
| 32 | Zero: "Consensus forecasts: Nasdaq JSON, official nowcasts and surveys, TradingView calendar widget"; "India's calendar forecasts come from surveys" | Done | Nasdaq consensus, Cleveland Fed nowcast (job, daily), survey medians entered by editors (RBI SPF, Philadelphia Fed SPF) with source and as-of; a "TradingView calendar" tab (Part 25's wrapper); WorldCalendar.test.tsx "has a TradingView tab". NY Fed Staff Nowcast not read yet (open) |
| 33 | Zero: "PMI: release pages and calendar actuals on release day; own history from launch; India activity pulse"; job `world-pmi` | Partly | Calendar actuals on release day and own history from launch (the PMI tile's line); release-page reads, the backfill and the India activity pulse are open; no separate `world-pmi` job: the probe of `world-calendar` already reads each PMI within 35 minutes |

## Checks

| Check | Result |
|---|---|
| Backend: `tests/test_world_calendar.py` | 35 passed |
| Backend: `tests/test_world_*.py`, `tests/test_jobs*.py`, `tests/test_worker_commands_static.py` (after merging origin/main) | 673 passed |
| Backend: `tests/test_etf.py -k migration_numbering` | 1 passed |
| Bandit `-ll` on `finlit/world`, `finlit/jobs`, `finlit/worker.py` | no Medium or High |
| Frontend vitest: `src/components/admin`, `src/components/world`, `src/pages/WorldCalendar.test.tsx`, `src/pages/Console*`, `src/lib`, `src/styles` | 319 files, 3070 tests passed |
| `tsc -b` | 0 errors |
| Lint | 0 errors, 53 warnings (none in files of this task) |
| Build | built |
| Screenshots: 24 (top, macro, list, week, console, closed; desktop 1280 and phone 390; light and dark) | 15-111 KB each, no sideways scroll, no console errors |

## Upgrades (beyond the brief)

- The surprise beside each actual, against the consensus or else the prior, only in the same unit (D51).
- The release-window probe: figures land within 5 minutes of a release instead of 30, at one small request per run.
- An editor's value is never replaced by a fetch, and a Nasdaq row for a meeting fills the official row (no duplicates).
- The yearly CSV list is checked in full before anything is saved (all or nothing), with each line's reasons.
- Each row's source and its state ("Where the calendar comes from") with the last good read.
- Freshness dataset `world_calendar` in the jobs status and the admin bell.
