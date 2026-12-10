# Task #641: Global Desk Part 11, India pre-open brief and evening wrap

Task words, as given with the task (10 Dec 2026): Part 11 of docs/WORLD.md, "India pre-open brief and evening wrap". An India pre-open brief built
automatically from FinLit's own data before the 09:00 pre-open, and an evening wrap at 20:30 IST; members see `/world/brief` and a Dashboard card.
The brief: overnight US moves and India's funds and ADRs (Part 26's overnight gauge), Asia, Brent, USD/INR (FBIL, `usdinr_fbil`) and the US
10-year, prior-day FPI flows, the top 3-5 stories with their "how it reaches India" lines, today's calendar with its India angles, GIFT Nifty only as
a market-implied level (the proxy otherwise), Fed odds and shipping where stored. The evening wrap: India's day from FinLit's own data, what the
world did, tomorrow's calendar. A light job `world-brief` at 07:50 and 20:30 IST; table `world_briefs` (migration 208). Built from a template,
every number from SQL with its as-of and source, labelled "Automated brief". Optional AI prose through Part 23's router, the template the floor;
`brief_done()` after the morning edition. Weekends and holidays handled and recorded as a decision; every blank shows its reason. API
`/api/world/brief` (latest, or `?date=&edition=`) behind `world_desk`: every signed-in member gets the headline version, Gold and Platinum the full
edition. Frontend: a lazy route, a link from the Global Desk, the Dashboard card. No opening calls, no forecasts; `wording.problems` over FinLit's
text and the AI's. Decisions D89-D92; row 11 Done. Docs: JOBS.md, the registry, MAINTAINER-MAP. Repo checks: `ask/site_pages.py` with the new
TOOLS_SHA256, `world/brief` in seo PRIVATE. Never `"host" in some_string`; never a browser-spoofing User-Agent.

The coordinator's added point (10 Dec 2026): "the page header description must not be cut by the 2-line clamp on the phone (390 px) ... Give
/world/brief a short one-line header description (about 90 characters at most) as its own `BRIEF_HEAD` constant, keep any longer text elsewhere on
the page, and check it in the phone screenshots. Do not edit WorldCalendar, WorldDrivers, WorldGauges, WorldSources, WorldMarkets or WorldDesk
PageHeader lines."

Shots are in `docs/tasks/641-shots/`: this branch on a local database (`finlit_shots_641`, Redis db 10, API 8641, Vite preview 5641). The stores
the brief reads (Part 7's screen and gauges, the FBIL rate, the flows, the Nifty 50 close, a day of NSE candles with sectors, the calendar, the
desk's stories and impact cards) were filled with sample rows for the demo by `seed641.py`; the editions themselves were built by the real worker
command (`python -m finlit.worker refresh-world-brief --edition evening --date 2026-12-10` and `--edition morning --date 2026-12-11`). Two members:
a Gold member (the full edition) and a Free member (the headline version). Every view was checked by `shots641.mjs` for sideways scroll, text under
12 px, console errors and whether the header line is cut: no sideways scroll and no text under 12 px on any of the 14 views, the header line never
clamped (one line on desktop, two lines of the two allowed on a 390 px phone), and the only console lines are the Dashboard's other feeds that the
local copy does not run (503 `/api/flows`, `/api/macro`, `/api/sectors`; 404 a company's financials), none from the brief. Each file is under 200 KB.

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | "An India pre-open brief, built automatically from FinLit's own data before the 09:00 pre-open" | Done | `world/brief.py` builds the morning edition from 07:50 IST (MORNING window, `not_before` 07:50), only from FinLit's tables; `test_a_weekday_morning_brief_with_gift_nifty_trading`; local run: morning 11 Dec built, 8 headline lines; brief-*-desktop-*.jpg |
| 2 | "an evening wrap at 20:30 IST" | Done | AFTER_CLOSE window, `not_before` 20:30; `test_the_evening_wrap_reads_indias_day_from_finlits_own_stores`; local run: evening 10 Dec built in 0.37 s, 7 lines; evening-gold-*.jpg |
| 3 | "Members see /world/brief and a Dashboard card" | Done | lazy route `world/brief` (`App.tsx`), `pages/WorldBrief.tsx`; card `components/dashboard/WorldBriefCard.tsx`, widget `worldbrief` (step 3, after Market today); dashboard-card-*.jpg |
| 4 | "overnight US moves and India's funds and ADRs (Part 26's overnight gauge)" | Done | parts "US close" (S&P 500, Nasdaq, Dow with the as-of; US futures) and "India in New York" (INDA, the HDFC Bank and Infosys ADRs); the overnight India signal from Part 26 is the GIFT Nifty fallback (#8) |
| 5 | "Asia" | Done | part "Asia" (Nikkei 225, Hang Seng, Shanghai, KOSPI from Part 7's screen) |
| 6 | "Brent, USD/INR (FBIL, series usdinr_fbil) and the US 10-year yield" | Done | part "Oil, rupee, yields": Brent; the rupee from `macro_points` series `usdinr_fbil` (at most 7 days old, else the FBIL row in `world_quotes_daily`, else a dash and why); the US 10-year in points |
| 7 | "prior-day FPI flows" | Done | part "FPI and DII": `flows_daily` of the prior session (at most 5 days old), the source named (NSDL, NSE's same-day report, entered by the team) |
| 8 | "GIFT Nifty only as a market-implied level, with the proxy otherwise" | Done | only while NSE IX's last trade is at most 15 minutes old: "a market-implied level, not a forecast of the open", with its gap to the Nifty 50's last close; otherwise Part 26's overnight India signal, said plainly (`test_a_weekend_brief_says_so_and_shows_the_overnight_signal_in_place_of_gift_nifty`) |
| 9 | "the top 3-5 stories with their 'how it reaches India' lines" | Done | at most 5 stories of the last 12 hours (13 for the evening) ranked by Part 6's importance, each with Part 10's impact-card lines (name, sector, level, effect, channel); brief-gold-stories-*.jpg |
| 10 | "today's calendar with its India angles" | Done | medium and high importance events of Part 8's calendar with their India angle and expected figure; the evening wrap runs to the next trading day; brief-gold-calendar-*.jpg |
| 11 | "Fed odds and shipping where stored" | Done (Fed odds not stored) | shipping-lane stress and the dollar gauge from Part 26; the Fed path odds are not stored in FinLit yet, so a dash with that reason and the Atlanta Fed's link (`FED_ODDS_WHY`); listed under "What is open" |
| 12 | Evening wrap: "India's day from FinLit's own data" | Done | the Nifty 50 close (`flows_index`), advance-decline count and each NSE sector's median move from the day's candles (at least 5 companies a sector); evening-gold-india-*.jpg |
| 13 | Evening wrap: "what the world did" | Done | Europe, Asia and the United States with the futures (part "The world today") |
| 14 | Evening wrap: "tomorrow's calendar" | Done | the calendar to the next weekday (`next_trading_day` skips Saturday and Sunday; an NSE holiday on that day shows as its own calendar row) |
| 15 | "Light job world-brief at 07:50 and 20:30 IST" | Done | `jobs/registry.py`: light, priority 24, limit 8 min (stops at 3), 170 MB (whole worker measured at 161 MB, 7.1 s; the brief 0.34 s), SLA 14 h, probe `world-brief`, LIMIT_POLICY; `test_the_world_brief_job_is_declared_light_and_after_the_sector_jobs_last_start`; no other job changed |
| 16 | "table world_briefs in migration 208" | Done, as 211 | 208 was taken on main while this was open (`208_ai_advice_refusals.sql`); the coordinator assigned 211 (10 Dec 2026), so the table is `migrations/211_world_briefs.sql` (unique day + edition, `IF NOT EXISTS`, grants to `finlit_api`; it depends on no later migration); `test_the_migration_is_211_and_grants_the_api_role`; the migration-numbering test passes |
| 17 | "Built from a template, every number from SQL with its as-of and source, labelled 'Automated brief'" | Done | template `2026-12-10.1`; each figure carries source, delay and as-of (`figure()`); the label "Automated brief" and its note on the page and the card |
| 18 | "Optional AI prose through Part 23's router, with the template as the floor" | Done | `prose()` asks the router's `brief` task with the headline lines only; every number checked against them; refused, unanswered or no provider leaves the template edition complete (`test_the_ai_summary_is_checked_and_the_template_is_its_floor`); shown as "AI-assisted · Not reviewed" |
| 19 | "call brief_done() after the morning edition" | Done | `refresh()` calls `brief_done(store, now)` after the morning edition; local run: `reserveReleased: true` |
| 20 | "Weekends and holidays are handled and recorded as a decision" | Done | D91; weekend and NSE-holiday editions are labelled, India's market is said to be closed (`test_a_weekend_brief_...`, `test_the_evening_wrap_...` with a holiday, `test_after_a_us_holiday_the_brief_says_the_us_figures_are_a_day_older`) |
| 21 | "every blank shows its reason" | Done | `test_with_every_source_absent_each_figure_is_a_dash_with_its_reason`; `test_a_store_that_cannot_be_read_makes_a_partial_run_whose_reason_is_on_the_page` |
| 22 | "API /api/world/brief (latest, or ?date=&edition=) behind the world_desk gate" | Done | `world/brief_api.py`: 403 `desk_closed` while off, administrators always, 401 for a visitor, 400 for a bad day or edition, 404 for a missing one; `test_the_route_follows_the_desk_switch_and_gives_gold_and_platinum_the_full_edition` |
| 23 | "Every signed-in member gets the headline version; Gold and Platinum get the full edition" | Done | `full_for()` (tier gold or administrator); the body, AI text and refused lines are cut on the server for the others, who get the lock line to /plans; `test_full_edition_is_for_gold_platinum_and_administrators`; brief-free-*.jpg vs brief-gold-*.jpg |
| 24 | "Frontend: a lazy route, a link from the Global Desk, and the Dashboard card" | Done | lazy `WorldBriefPage`; the link "India pre-open brief →" in the Global Desk's update bar (not the PageHeader, per the coordinator); desk-link-*.jpg; the card hidden while the desk is closed to the reader |
| 25 | "No opening calls, no forecasts; run wording.problems over FinLit's text and the AI's text" | Done | `brief.problems()` = Part 0's check plus opening calls ("set to open higher", "gap-up", "positive start") and forecasts ("will rise"); every line of FinLit's text and the AI's (`test_an_opening_call_a_forecast_or_advice_is_refused`, `test_finlits_own_lines_pass`, `test_a_refused_line_of_finlits_own_is_left_out_never_shown`) |
| 26 | "Decisions D89-D92 in the WORLD.md table; row 11 State Done (task #641)" | Done | docs/WORLD.md: D89 (the job), D90 (content, sources, wording, AI), D91 (weekends and holidays), D92 (who sees what); row 11 `**Done** (task #641)`; "Part 11: what is in place" |
| 27 | "Docs: JOBS.md, the registry (memory, limit, SLA, freshness dataset world_brief), MAINTAINER-MAP" | Done | JOBS.md row; registry entry; `jobs/freshness.py` dataset `world_brief` (14 h, 30 h late); MAINTAINER-MAP row |
| 28 | "world_brief in ask/site_pages.py plus the new TOOLS_SHA256" | Done | `ask/site_pages.py` page `world_brief`; `tests/test_ask_sectors.py` TOOLS_SHA256 updated |
| 29 | "'world/brief' in seo PRIVATE" | Done | `seo.py`; `test_the_page_is_private_and_the_ask_tool_knows_it` |
| 30 | CodeQL: never `"host" in some_string`; never a browser-spoofing User-Agent | Done | the brief makes no outside request (only the AI router, Part 23's own client); no host test on strings |
| 31 | Coordinator: a short one-line header description (about 90 characters at most) as its own `BRIEF_HEAD`, the longer text elsewhere, checked in the phone shots | Done | `BRIEF_HEAD` (83 characters) is the PageHeader description; the longer `BRIEF_LINE` is the document title's line and the footer's first paragraph; test "keeps the header to one short line"; `shots641.mjs` measured `.ph-desc`: never clamped (2 of 2 lines at 390 px); brief-*-phone-*.jpg |
| 32 | Coordinator: do not edit the other Global Desk PageHeader lines | Done | WorldCalendar, WorldDrivers, WorldGauges, WorldSources and WorldMarkets untouched; WorldDesk only gains the link in its update bar, its PageHeader unchanged |
| 33 | Screenshots in 4 views (desktop 1280 and phone 390, light and dark), each under about 200 KB | Done | 30 files in `docs/tasks/641-shots/`, largest 176 KB |
