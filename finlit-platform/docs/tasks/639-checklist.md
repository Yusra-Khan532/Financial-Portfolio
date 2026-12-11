# Task #639: Global Desk Part 14b, analogs and event studies

Part 14 of docs/WORLD.md (the zero-budget plan wins where the plans differ), the second half: analogs and event studies, beside Part 14a's
factor statistics (task #590). Decisions D85-D88. Migration 206 (free on main when this branch was last merged). Tests:
`backend/tests/test_world_analogs.py` (21, new), `backend/tests/test_world_offload.py` (36, two expectations updated for the third task),
`frontend/src/components/admin/OffloadAdmin.test.tsx` (6, one new). Shots in `639-shots/`.

## The brief, point by point

| # | Requirement (words of the brief) | Status | Evidence |
|---|---|---|---|
| 1 | "Read Part 14 in both plan files ... The zero-budget plan wins" | Done | the zero-budget plan's 14b (analogs: rule triggers, t+1/t+5/t+20 vs Nifty 500, N/median/IQR/hit rate, N < 8 too small; event studies: CAR [0,+1], [0,+5], [-1,+5], beta from pre-window, placebo and sign test) is what is built |
| 2 | "Use migration 206 ... decisions D85 to D88" | Done | `206_analogs_events.sql`; D85-D88 in WORLD.md; `test_etf.py -k migration_numbering` passed after the merge |
| 3 | "Do not refactor 14a's code; add beside it" | Done | 14a's code is unchanged except three additive lines: an `OffloadTask.needs_store` field (default False), the export/fallback passing `store` only to a task that asks, and `--task` on the worker's `impact-stats`; the new task registers itself from `analog_tasks.py` |
| 4 | "Analog triggers (`analog_triggers`) ... episodes found in the factor series as known at the time (look-ahead safe, like known_series)" | Done | `analogs.episodes` on `factors.known(points, as_of, pub_lag)` (Brent 12 days, US 10y 4, rupee 0, dollar 8); test_look_ahead_a_series_counts_only_from_its_publication_and_horizons_wait_for_their_sessions |
| 5 | "Brent up 5% or more in a week; US 10-year yield up 25 bp or more in a week; rupee down 2% or more in a month (rupees per dollar up 2%); broad dollar index up 2% or more; the down-side mirrors as their own triggers" | Done | eight triggers in `analogs.TRIGGERS` (a week = 7 calendar days, a month = 30; the dollar's span is a month); test_planted_episodes..., test_basis_points_and_month_triggers, the fall mirror in test_cooling_off_and_no_overlap |
| 6 | "Episodes must not overlap: define a cooling-off rule and record it" | Done | D85: a new episode needs a new crossing after the later of 30 calendar days and the 20th session after the end; stored per episode (`cool_until`); validation refuses overlap; test_cooling_off_and_no_overlap (inside, run spanning the end, open, unknown end, gaps), validation test |
| 7 | "Each episode stores its trigger, start and end dates, size and the data source" | Done | `analog_triggers` (trigger, episode, status, start, end, base, peak, size, first move, cool_until, sessions after); the series' source in the snapshot's meta and in `/api/world/analogs` per trigger |
| 8 | "Analog statistics (`analog_stats`), per trigger and each of the 35 sectors" | Done | rows per trigger × sector × horizon, plus the Nifty 500's own row |
| 9 | "what the sector did over t+1, t+5 and t+20 sessions after the episode, against the Nifty 500 (excess return; find FinLit's Nifty 500 series in its index store)" | Done | `analogs.excess`; Nifty 500 from Redis `idx:px:NIF500`, else `idx:long:NIF500`, else `presets.history.ensure_bench` (D86); test_the_export_reads_sessions_sectors_the_nifty_500_and_the_logged_events |
| 10 | "N, median, IQR and the share of positive outcomes" | Done | n, median, q1, q3 (route adds `iqr`), hit_rate, mean; planted values recovered exactly (median 1.5, q1 -0.5, q3 3.5, hit 6/9) |
| 11 | "'N too small' below 8, keeping N and the sample period and giving no figure" | Done | test_n_too_small_below_eight... (7 vs 8); validation refuses a figure on such a row; the route line "N too small: 7 episodes from ... ; at least 8 needed." |
| 12 | "sessions start after the trigger's end" | Done | from the close of the last session on or before the end; test_the_end_date_session_is_never_counted (a 50% move planted on the end date changes nothing) |
| 13 | "Event studies (`event_study_stats`). CAR over [0,+1], [0,+5] and [-1,+5]" | Done | `analogs.event_rows`; planted ARs recovered: 3.0, 3.0, 3.5 |
| 14 | "US FDA warning letters and import alerts on Indian pharma companies" | Done | `analog_tasks.is_fda_alert` on items the matcher linked to a Pharma company; measured on the company and on the Pharma sector |
| 15 | "tariff announcements (USTR and the other trade items in the wire)" | Done | `is_tariff` on official wire items (USTR, White House/USTR Federal Register items, the other official wires; anti-dumping/countervailing, OFAC and SEC left out); measured on every sector |
| 16 | "peer guidance cuts ... If this cannot be identified reliably, build the method and say plainly that it is open" | Built, open | `is_guidance_cut` + `PEER_SECTORS` (xco: peers → Indian sectors); identification `unverified`: every figure carries the note "How these events are found has not yet been checked against a hand-read set of headlines ..."; listed as open |
| 17 | "abnormal return = return − beta × Nifty 500 return, with beta from the window before the event" | Done | beta over sessions [-130, -11] (at least 60); beta 1.3 and 0.8 recovered |
| 18 | "placebo dates, seeded so the result is reproducible, and a sign test" | Done | seed = sha256(inputs hash, kind, entity); exact two-sided sign test (9 of 9: p 0.0039); test_placebo_draws_are_reproducible_from_their_seed; placebo windows never overlap an event's, and no placebo share when fewer than 100 sessions lie away from the events (test_no_placebo_share_when_events_leave_too_few_sessions_away_from_them) |
| 19 | "N, and 'N too small' below 8" | Done | event stats rows; validation; route line |
| 20 | "event dates on or before the as-of date" | Done | read only events published and stored by the end of the as-of day (IST); compute drops later ones; validation refuses an event after asOf or a day 0 before publication; export test (the later letter is logged, not read) |
| 21 | "Immutable, reproducible snapshots exactly like 14a's: id from the input hash, a trigger refuses updates, readers take the newest complete snapshot, the newest K kept" | Done | `an-<as of>-<12 hex>`, UPDATE triggers on all four tables and the snapshot, KEEP 15 + newest full; test_results_make_an_immutable_snapshot..., test_old_snapshots_are_removed_whole... |
| 22 | "Compute as a new task on Part 24's offload path (a GitHub Actions workflow like offload-factor-betas.yml)" | Done | task `analog-stats`, `.github/workflows/offload-analog-stats.yml` (passes the offload lint), `client.COMPUTE`; local end-to-end run below |
| 23 | "dispatched by the same weekday-night job impact-stats, with a reduced server fallback" | Done | `job="impact-stats"`, after factor-betas; fallback: sectors only, 100 placebo draws; test_the_impact_stats_job_sends_analog_stats_and_falls_back_on_the_server; 14a's job test now runs both fallbacks |
| 24 | "Measure the fallback's memory and time on a production-sized local store (the box has 2 GB, so the budget is about 200 MB). Record the registry weight" | Done | below: both reduced runs in one job process 9.5 s, 176 MB peak; weight stays 200 MB (LIMIT_POLICY and comment in `jobs/registry.py`, JOBS.md) |
| 25 | "GET /api/world/analogs and GET /api/world/events, gated exactly like /api/world/betas" | Done | `world/analogs_api.py` reuses betas_api's `_gate`; route test: anon and member 403 `desk_closed`, MFA admin 200, member 200 once the switch is on, 400 on bad input |
| 26 | "Sample period, N and the method go on every figure" | Done | each row: n, nNeeded, sampleStart, sampleEnd, snapshotId, asOf, `line`; the view carries `method`; wording test |
| 27 | "Wording: 'past co-movement, not a forecast'. No causal language. Describe, never advise (finlit.wording.problems)" | Done | caption "Past co-movement, not a forecast. Computed by FinLit."; test_no_causal_or_advice_wording_anywhere_finlit_writes (every line, method, disclaimers, labels) |
| 28 | "No user frontend. Add the Console's offloaded-work summary for the new task, like factor-betas has" | Done | `OffloadAdmin.tsx`: results line (episodes, events, sectors, figures, N too small) and two tables (episodes per rule, events per kind with the unverified note); new vitest case; shots |
| 29 | "Tests: planted episodes ... look-ahead ... overlap and cooling-off ... N too small ... placebo seeds ... same snapshot id ... validation ... route gating ... seed everything read" | Done | `test_world_analogs.py` (21); DB tests use 2010-2011 dates, clear what they read (candles, series, events before 2014, their own items) and seed it |

## The common brief

| # | Point | Evidence |
|---|---|---|
| 30 | Migration number 206 only; `test_etf.py -k migration_numbering` after merging origin/main | passed after the final merge (see the PR body) |
| 31 | bandit `-ll`: no Medium or High | `bandit -ll -r finlit`: 0 results |
| 32 | CodeQL: no exponential regex; URL hosts by `urlparse` | new regexes anchored, no nested quantifiers (`_SNAP`, `_KEY`, `_SOURCE`, `_WORD`, `SECTOR`); the event rules check tokens, not patterns; no URL substring tests |
| 33 | Tests do not depend on the clock or other files' state | fixed dates (2010-2013, away from 14a's 2016-2019), `ist_today` patched in the job test, `now` passed; private DB `finlit_test_639` |
| 34 | Jobs never stop or weaken | impact-stats keeps its schedule, limit and weight; it gains a second task after the first; offload-dispatch unchanged |
| 35 | Wording: describe, never advise; no source-use wording | item 27; docs use source, as of and credit line only |
| 36 | Screenshots at 1280 and 390, light and dark, each ≤200 KB, no sideways scroll, no console errors | `639-shots/analog-stats-card-{desktop,phone}-{light,dark}.png` (63-92 KB; page overflow 0 and no console error in all four) |
| 37 | Docs: WORLD.md row, section, D85-D88; MAINTAINER-MAP one new line; JOBS.md row | done (row 14 Done with #590 and #639, "Part 14b: what is in place", the impact-stats row extended) |

## Measurements (10 Dec 2026; a copy of the bench store finlit_bench_590: 1,200 companies × 1,150 sessions, 35 sectors, the four series, a synthetic Nifty 500 in the index store, 280 logged events)

```
impact-stats (whole worker process, both tasks fall back, ru_maxrss)   9.5 s, peak 176 MB
impact-stats --force fallback --task analog-stats                      5.9 s, peak 164 MB -> 35 sectors, 1,056 figures
full export on the server                                              2.8 s, 0.20 MB gzip, 854 sessions, 12 FDA companies, 280 events
full compute (runner side)                                             1.7 s, peak 92 MB -> 864 analog rows, 195 event rows, 158 events, 71 episodes
```

## Local end-to-end run (10 Dec 2026; API on port 8639 on the same copy)

```
$ python -m finlit.world.offload.client analog-stats --runner manual --run-id manual-e2e-639-0011
export symbols=12 days=854 factors=4 / compute rows=864 / stored rows=1059          (exit 0)
(the same run id again)                    duplicate rows=1059
--skip-if-fresh-hours 20                   skipped fresh=1
(a wrong secret)                           failed http=403
GET /api/world/analogs, /api/world/events  anon 403 desk_closed; admin 200 (snapshot an-20261204-6e05b6ba10bf, full)
```

A line from that run: "In 12 episodes from 4 Dec 2023 to 8 Sep 2026 (their end dates) when the rupee weakened 2% or more within a month
(rupees per dollar up 2% or more), Bench 3's return over the 5 sessions after each episode, less the Nifty 500's, had a median of -0.34%
(middle half -2.16% to +0.76%); it was above the Nifty 500's in 5 of 12."

## Found and fixed while building

- The first placebo rule (no session within 10 of any event) left 13 eligible sessions out of 854 for tariffs, which come about weekly, so
  the placebo share read 0.00 on random data. Now a placebo window only has to avoid overlapping an event's window (more than 6 sessions
  away), and with fewer than 100 such sessions no placebo share is given and the line says so. On the same data the shares now read 0.41,
  0.14 and 0.06.
- An event dated before the first session held was mapped to that first session; it is now left out (counted in the notes).
- The guidance-cut rule matched "cuts prices ...; outlook later" (any noun within four words); only words that describe the guidance may now
  stand between the verb and the noun.

## Upgrades beyond the brief

- `world_event_log`: events found are kept after the items are pruned at 180 days, so the sample grows night by night instead of staying at
  six months.
- The Nifty 500's own return after each trigger is a row of its own, so the excess can be read against what the market did.
- `--task analog-stats` on the worker's `impact-stats` (with `--force`) runs one task now.
- Each event in `/api/world/events` carries its headline, link, source name and credit line.

## Open

- The peer guidance-cut rule is not checked against a hand-read set of headlines (its figures say so).
- History: the world store keeps about 14 months of most series and items are kept 180 days, so most figures say "N too small" until more
  history builds up; a one-off back-fill of the series would add episodes at once.
- The US FDA is not a register source of its own; its letters come from the media lane, as Part 2's matcher links them.
- Parts 17 and 18 show these figures to members; no member page here.
