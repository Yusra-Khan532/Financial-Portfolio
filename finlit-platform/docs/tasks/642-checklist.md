# Task #642: Global Desk Part 17, sector heat from world events and the analog explorer

Part 17 of docs/WORLD.md: "see at a glance which Indian sectors today's world drivers touch, and what history shows". Decisions D93-D96
(D89-D92 left free for another part). No migration and no job. Tests: `backend/tests/test_world_sector_heat.py` (15, new),
`frontend/src/pages/WorldSectors.test.tsx` (11, new), plus the existing suites named below.

Shots are in `docs/tasks/642-shots/`: this branch's production build (`vite build`, `vite preview`) with every `/api/` call answered from
fixture files made by the real computation (`sector_heat.compute()` over the driver library's 116 seeded rules, with made-up stories, moves,
14a figures and Sector Pulse breadth; analog and event figures made up in 14b's shapes). A Gold member for the page, a Free member for the lock.
Every view was checked for sideways page scroll (0 px in all 20) and console errors (none besides the 404s of feeds the fixture does not answer);
each file is under 200 KB.

| # | Requirement (words of the brief) | Status | Evidence |
|---|---|---|---|
| 1 | "`/world/sectors`: a grid of the sectors ... against the active drivers" | Done | `pages/WorldSectors.tsx`, route in `App.tsx`; heat-desktop-light.jpg, heat-desktop-dark.jpg |
| 2 | "the 35 FinLit sectors used by 14a/14b, or Part 9's channel sectors; record which and why" | Done | D93: NSE's 22 (Part 9's channel sectors), because Part 9's rules, Part 6's sector filter and Sector Pulse's Sectors view all speak NSE sectors; 14a's betas read through a data-driven crosswalk; the explorer stays on 14b's 35 |
| 3 | "over 24 h / 7 d (a toggle)" | Done | `?window=7d` in the address and the route; test "keeps the 7-day window in the address and reads it"; `test_one_driver_in_both_windows...`; heat-7d-table-*.jpg |
| 4 | "Intensity from importance-weighted stories (Part 10's matches) plus the factor-move size (14a)" | Done | D94; `sector_heat.compute()`; the snapshot test checks 0.60 x 0.9 x 1 x 1.5 = 0.81 -> coverage 38.9, factor 30, intensity 69, and the clear-link, half-weight cell (38) |
| 5 | "Ordered by the taxonomy, never by expected gain" | Done | rows in NSE code order under macro sectors, columns in the library's order: `test_rows_follow_nse_and_columns_the_library_never_a_figure` (a hotter driver stays second); explorer rows by sector_master (`order`), vitest "taxonomy's order" |
| 6 | "Each cell shows the mechanism (Part 9's channel line) on hover/tap and the stories behind it" | Done | tooltip on hover and focus, a panel on the first tap (touch); vitest "shows the channel and the stories on hover or focus"; heat-tip-desktop-*.jpg (hover), heat-tip-phone-*.jpg (tap panel) |
| 7 | "Clicking a cell opens the desk filtered to that driver and sector (extend Part 6's filters by URL query if needed)" | Done | D95: `tagged=` and `reach=` on `/world` and `/api/world/stories`/`counts`; cell link `/world?tagged=crude-oil&reach=IN0301&hours=24`; the route test checks the desk lists exactly the cell's story (and both at 72 h, none for another sector); vitest checks the click lands there |
| 8 | "Sector Pulse breadth is shown alongside each sector row ... a dash with the reason when missing" | Done | `breadth_of`/`breadth_board` read the live release's Sectors board (stocks above their 20-day average); reasons: not loaded, no group, too few stocks, no figure; `test_sector_pulse_breadth...`; vitest checks the value, its link and a reason; each dash shows a few words of its reason under it ("Only 5 stocks", "No Pulse group", "No figure today", "Not loaded yet"; `note` from `breadth_of`), with the full reason on hover and for a screen reader; the table view lists every reason. The explorer's other blanks (sample dates, share positive, episode size, sign test, placebo share) also show their reason |
| 9 | "Analog explorer on the same page: pick one of 14b's eight triggers and see a sector table: N, median, IQR, share positive, at t+1 / t+5 / t+20 against the Nifty 500, the sample period and the method" | Done | the Analog explorer tab: trigger select, 1/5/20 sessions, N, median, middle half (IQR), above the Nifty 500 (k of N, share), sample, method; analogs-*.jpg |
| 10 | "'N too small' rows keep N and say so" | Done | "N too small: 7 of 8 needed" with N in its column (analogs-phone-dark.jpg); vitest checks N 5 kept |
| 11 | "Also show the event studies 14b computes if straightforward" | Done | Event studies section (kind, window, N, mean, median, positive share, sign test p, placebo share, or N too small); events-desktop-light.jpg, events-phone-dark.jpg |
| 12 | "GDELT coverage history (Part 5) beside a trigger's episodes" | Done | `/api/world/analogs?trigger=` adds `coverage` (`coverage_beside`, `world_coverage_daily`); "News coverage beside each episode" with articles a day, or "GDELT coverage is held from ...; this episode is earlier." |
| 13 | "chokepoint analogs where the data exists; if not feasible now, list it as open" | Open | 14b has no chokepoint trigger; the page says so and WORLD.md lists it as open |
| 14 | "`/api/world/sector-heat?window=24h|7d` with Redis caching (follow how other world routes cache and invalidate)" | Done | `sector_heat_api.py`: 5 minutes under the tag job's and clusterer's generations, the 14a snapshot and the hour; the route test proves an increment of `world:impact:gen` retires the copy |
| 15 | "reuse 14b's `/api/world/analogs` (extend only if the explorer needs a field)" | Done | extended with `order` and `coverage` only (cache key v2) |
| 16 | "No new migration unless truly needed" | Done | none used |
| 17 | "If a job is needed, add it to the registry and docs/JOBS.md; otherwise compute on request with caching" | Done | no job; computed on request with caching (D96) |
| 18 | "Gating: the same as the other Global Desk routes (the world_desk switch, 403 desk_closed while off)" | Done | `desk_gate` first; route test: visitor, Free and Gold all get `desk_closed` while off, an administrator 200 with no-store; the page shows the closed card (vitest) |
| 19 | "Plan: Gold and Platinum, matching Sector Pulse and Rotation (backend and frontend the same way; free users see the locked state)" | Done | `plan_gate` like `sector_api._locked`; route test: visitor and Free 403 `plan_required`, Gold and Platinum 200; page: `SectorLocked` with its own points, no reading asked for (vitest); locked-free-*.jpg |
| 20 | "labelled 'exposure map, not a forecast'" | Done | the label chip, the route's `label`, the caption; every heat shot |
| 21 | "no 'most impacted', 'best placed', rankings by expected gain, or causal words; describe, never advise; run Part 0's advice-word checker over the copy" | Done | `test_every_line_finlit_writes_describes_never_advises_and_never_ranks`: `wording.problems` plus a ranking list and a causal list over every backend line and the page's strings |
| 22 | "The disclaimer as the other world pages show it" | Done | the Global Desk disclaimer under the map; 14b's under the analogs and the events |
| 23 | "A legend that explains intensity is coverage plus factor-move size, not direction" | Done | five steps plus 0 and "No channel rule", and four lines (coverage up to 70, move up to 30, no direction, blank = no rule) |
| 24 | "the heat grid is a chart. Follow the dataviz rules: one sequential hue light to dark ... validated in light and dark" | Done | one blue hue, five ordinal steps per theme; `validate_palette.js --ordinal`: light on #FCFAF5 all pass (step 1 2.31:1), dark on #121317 all pass (2.65:1) |
| 25 | "values in text tokens, a legend, a table view or accessible text" | Done | the number in each cell in `--text` on `--s1`; the legend; Map/Table toggle; each cell's aria-label; the caption |
| 26 | "a hover tooltip with hit targets larger than the cell" | Done | the link fills the whole 84 x 44 cell; the shaded mark is inset 5 x 6 px |
| 27 | "works at phone width 390 (horizontal scroll inside the grid only, or a stacked layout)" | Done | the grid scrolls in its own box with the sector column fixed; 0 px page scroll at 390 (an absolutely placed screen-reader line had widened the page; the scrolling box is now its containing block); heat-phone-*.jpg |
| 28 | "`tests/test_ask_614.py` requires every App.tsx route in site_pages ... Add a `world_sectors` Page" | Done | `ask/site_pages.py` `world_sectors` reading `/api/world/sector-heat`, `/api/world/analogs` (and `?trigger={id}`), `/api/world/events`; ID_FOR in test_ask_614 |
| 29 | "That changes TOOLS_SHA256 in tests/test_ask_sectors.py" | Done | new hash 265efc5a… with the comment chain |
| 30 | "SEO: follow what /world did in finlit/seo.py" | Done | "world/sectors" in PRIVATE; `test_the_page_is_private...` |
| 31 | "CodeQL: never write `"host" in some_string`" | Done | none in the new code or tests |
| 32 | "Tests: snapshot tests for the heat computation and the API, including empty data, one driver, the 7 d window, the plan gate and desk_closed" | Done | `tests/fixtures/world/sector_heat_642.json` (24h, 7d, empty); the route tests |
| 33 | "Frontend: tsc, vitest (tests for the grid, the explorer and the locked state), lint, vite build" | Done | see Tests below |
| 34 | "Screenshots: the grid and the analog explorer in 4 views ... plus the locked state for a free plan" | Done | `642-shots/`: heat-, heat-tip-, analogs- in desktop/phone x light/dark; events-, heat-7d-table-; locked-free- in all 4 |
| 35 | Coordinator: "a short one-line header description (about 90 characters at most) as its own SECTORS_HEAD constant, keep any longer text elsewhere on the page, and check it in the phone screenshots" | Done | `SECTORS_HEAD` (78 characters) in `pages/WorldSectors.tsx`, PageHeader description; the longer line is the document description only (review: three near-identical lines were stacked at the top; the paragraph under the header was removed and the heat-map intro now opens "How much each driver is in the news ..."; a vitest checks no other line opens like the header); vitest checks the length; heat-phone-*.jpg and analogs-phone-*.jpg show it whole on two lines. No other world page's PageHeader line was touched |
| 36 | "record mine as D93-D96 ... set row 17's State to **Done** (task #642)" | Done | docs/WORLD.md; the "Part 17: what is in place" section; MAINTAINER-MAP row |

## Tests

- `backend/tests/test_world_sector_heat.py`: 15 passed.
- With the docs-reading suites, `test_ask_614.py`, `test_ask_sectors.py`, `test_seo.py`: 671 passed, 1 skipped.
- `-k "ask or world or jobs or registry or migration or seo or sector_heat"`: 2122 passed, 2 skipped, 4 errors at setup (a deadlock and a
  duplicate type while another test run shared the database); those four files run alone: 25 passed.
- Frontend: `tsc --noEmit` clean; `WorldSectors.test.tsx` 11 passed (with `WorldDesk.test.tsx`: 24); eslint clean on every changed file;
  `vite build` built.
- The UI build check (task #310): the heat ramp lives in `ui-tokens.css` as `--ui-wsh-s1..s5` (light and dark), every radius uses the
  radius tokens, the trigger select's edge is `--ui-field-line` and the h3 size is `--ui-fs-h3`; `src/styles/` tests (uiCheck, dark310,
  headings310 and the rest) pass, and the screenshots were taken again after that change.

## Upgrades beyond the brief (Step 5)

- A table view (every linked cell as text, every sector's breadth with its reason) beside the map.
- "The drivers in this window": each active driver's market move in words against its usual move, and its top stories.
- On a touch screen the first tap opens a panel with the stories' links and the desk link; the second tap follows the link.
- Each column says how far its market series moved against its usual move ("Move 2.8x usual").
- The Sector Pulse lock card takes its own points and example (`SectorLocked`), so the sector pages keep theirs.

## Open

- Chokepoint analogs: 14b has no chokepoint trigger yet.
- GDELT coverage exists from the day Part 5 started; older episodes show the reason.
- The desk holds 72 hours, so a 7-day cell's desk link shows the last 72 hours (the cell lists the older stories).
- The live check waits for the `world_desk` switch; the page then needs a Gold or Platinum member (or an administrator) to see.
