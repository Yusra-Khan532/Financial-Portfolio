# Task #590: Global Desk Part 14a, factor statistics (betas)

Part 14 of docs/WORLD.md (the zero-budget plan), the first half: factor statistics. 14b (analogs and event studies) is the next task.
Decisions D65-D68. Migration 201. Tests: `backend/tests/test_world_factor_betas.py` (21), `backend/tests/test_world_offload.py` (36, updated),
`frontend/src/components/admin/OffloadAdmin.test.tsx` (5, one new). Shots in `590-shots/`.

## The brief, point by point

| # | Requirement (words of the brief) | Status | Evidence |
|---|---|---|---|
| 1 | "Build on Part 24's offload and do not duplicate it; keep its ledger, deadlines and reduced fallback working" | Done | a second task `factor-betas` in `world/offload/tasks.py` on the same contract, client, ledger (`offload_runs`), deadline expiry and fallback (`dispatch.fallback`); `world-betas` is unchanged; `test_world_offload.py` 36 passed |
| 2 | "Table `factor_betas`: entity type sector/stock, entity, factor, window 250/750, beta, Newey-West SE, t, R², sign stability across sub-windows, N, sample start and end, as_of, snapshot id" | Done | migration `201_factor_betas.sql` (also status, the blocks used and the Newey-West lag); D65 |
| 3 | "Entities: the 35 sectors and the top 500 stocks" | Done | sectors from `sector_master` + the open primary `company_sector_mapping` (equal-weighted, members among the 1,000 largest, at least 6 a day); stocks the 500 largest by `listing_quotes.market_cap`; test_the_export_builds_sessions_sectors_companies_and_known_factors (the sector return checked by hand) |
| 4 | "Immutable snapshots: readers take the latest complete one" | Done | `factor_beta_snapshots` writing → complete in one transaction; triggers refuse any UPDATE of a figure and of a snapshot except writing→complete; the route reads the newest complete snapshot holding the entity; test_results_make_an_immutable_snapshot_and_the_same_inputs_make_the_same_one |
| 5 | "Factors come from series FinLit already stores" | Done | 15 factors from `macro_points` (Brent, US 10y and 2y, broad dollar, FBIL rupee), `world_quotes_daily` (gold, S&P 500, Nasdaq, Nikkei, Hang Seng, FTSE, DAX), `world_gauges` (overnight India, dollar lead, shipping stress); no new fetch |
| 6 | "`known_series(as_of)` must respect each series' publication lag, documented" | Done | `tasks.known_series` + `factors.known` (d + lag <= as of); the lags per factor in `factors.FACTORS` and D67; test_known_keeps_only_what_was_published_by_the_as_of_date, test_look_ahead_later_data_does_not_change_a_past_snapshot |
| 7 | "Return days are aligned honestly (Indian vs US sessions), with the method stated in a decision" | Done | D66: lag 1 for series closing after India, lag 0 for those closing before 15:30 IST; holiday steps dropped, never zero; test_synthetic_series… (lag 0 and 1), test_a_wrong_alignment_would_not_recover_the_beta, test_a_holiday_is_left_out…, test_the_move_kind_adds_up_the_moves_inside_one_indian_step |
| 8 | "Heavy compute runs through Part 24's path on the Actions runner" | Done | `.github/workflows/offload-factor-betas.yml` (workflow_dispatch with run id, lint first, sparse checkout, read-only); `client.py` COMPUTE has `factor-betas`; local end-to-end run below |
| 9 | "The reduced server fallback must stay within the 2 GB box: measure its memory and set the registry weight from the measurement" | Done | measured below: 164 MB peak, 7.2 s; `weight_mb=200` and LIMIT_POLICY text in `jobs/registry.py` |
| 10 | "Dispatch in weekday NIGHT windows only" | Done | job `impact-stats` with TimeRule `WEEKDAY_NIGHTS` (Mon-Fri 23:00 to 03:30 IST); `dispatch.run(job=...)` so offload-dispatch no longer sends it; test_weekday_nights_only_and_the_job_is_declared (Saturday night idle), test_the_impact_stats_job_dispatches_on_weekday_nights_and_falls_back_on_the_server |
| 11 | "Declare the job (registry, JOBS.md row, freshness)" | Done | `jobs/registry.py` (SLA session 16 h, weight, limit 8, LIMIT_POLICY), `worker.py impact-stats`, docs/JOBS.md row, freshness dataset `offload_factor_betas` counted in weekday hours |
| 12 | "Proof: synthetic series with known betas recovered within tolerance" | Done | test_synthetic_series_with_known_betas_are_recovered_within_tolerance (4 kinds × lags, 4 betas incl. 0 and negative, 250 and 750); Newey-West error equal to the matrix formula to 1e-9 |
| 13 | "Proof: reproducible snapshots" | Done | test_snapshots_are_reproducible_same_input_same_output (same id and rows, input order irrelevant, one changed close = a new id); a second run with the same inputs writes nothing |
| 14 | "Proof: 'N too small' below a stated threshold" | Done | MIN_N 125 / 375 (half the window); the row keeps N and sample, no figure; edge 124/125 tested; validation refuses a figure on such a row |
| 15 | "Proof: no causal language" | Done | test_no_causal_or_advice_wording_anywhere_finlit_writes (every line, the method, caption, disclaimer, labels; `finlit.wording.problems` and a causal word list) |
| 16 | "Proof: every number carries its sample period" | Done | each row has `sample_start`, `sample_end`, `n`; each route line starts "Over N sessions from D to D"; tested in the route test |
| 17 | "Read route `GET /api/world/betas?entity=...`, gated like Part 9 (403 `desk_closed` for members until the `world_desk` switch is on; administrators always)" | Done | `world/betas_api.py`; test_the_read_route_follows_the_desk_switch_and_gives_each_figure_its_sample (anon and member 403 `desk_closed`, MFA admin 200, member 200 once on, 400 on bad input) |
| 18 | "No new page is required" | Done | none added; the only visible change is the Console card's "When" line (below) |
| 19 | "14b (analogs and event studies) is not in scope; list it as next" | Done | WORLD.md row 14 and "Part 14: what is in place" |

## The common brief

| # | Point | Evidence |
|---|---|---|
| 20 | Migration number 201 only; `test_etf.py -k migration_numbering` after merging origin/main | 1 passed after the merge of 10 Dec 2026 |
| 21 | bandit `-ll`: no Medium or High | 0 Medium, 0 High on `world/offload/`, `world/betas_api.py`, `jobs/registry.py`, `worker.py` (one string-built query rewritten as a static one) |
| 22 | CodeQL: no exponential regex, URL hosts by `urlparse` | new regexes are anchored, no nested quantifiers (`ENTITY`, `SECTOR_CODE`); no new URL tests |
| 23 | Tests do not depend on the clock or other files' state | fixed `now` and `as_of` (2016-2019 dates for seeded rows); each DB test seeds and clears what it reads; private DB `finlit_test_590` |
| 24 | Jobs never stop or weaken | no job changed except offload-dispatch now dispatching only its own task (world-betas); factor-betas has its own job |
| 25 | Wording: describe, never advise | item 15 |
| 26 | Screenshots at 1280 and 390, light and dark, each ≤200 KB, no sideways scroll, no console errors | `590-shots/factor-betas-card-{desktop,phone}-{light,dark}.png` (90-148 KB; page overflow 0 and no console error in all four) |
| 27 | Docs: WORLD.md row, section, D65-D68; MAINTAINER-MAP one line; JOBS.md one row | done |

## Measurements (7 Dec 2026; private DB with 1,200 companies × 1,150 sessions, 35 sectors, all 15 series)

```
impact-stats --force fallback (whole worker process, ru_maxrss)   7.2 s, peak 164 MB  -> 35 sectors + 100 companies, 4,050 rows
full export on the server                                          3.5 s, 1.58 MB gzip, 535 series × 751 sessions
full compute (runner side)                                         4.6 s, peak 118 MB  -> 16,050 rows
```

## Local end-to-end run (7 Dec 2026; API on port 8590 on the same DB)

```
$ python -m finlit.world.offload.client factor-betas --runner manual --run-id manual-e2e-590-0001
export symbols=500 days=751 factors=15 seconds=2.96 / compute rows=16050 seconds=4.98 / stored rows=16050      (exit 0)
(the same run id again)                       duplicate rows=16050                                           (exit 0)
--run-id manual-e2e-590-0002 --skip-if-fresh-hours 20                   skipped fresh=1                   (exit 0)
(a wrong secret)                              failed http=403                                                (exit 1)
GET /api/world/betas                          anon 403; admin 200 (snapshot fb-20261204-bcb214441313, full, 35 + 500)
```

## Console (the one visible change)

Console > Data health > Offloaded work now prints each task's own "When" line from the server (`when`), so the factor-betas card says
"Sent on weekday nights (Monday to Friday, from 23:00 IST; ...) by the impact-stats job; results due within 2.5 h, ..." and world-betas keeps
its NIGHT-window line; the deadline shows halves of an hour. The results line counts companies only (500), not companies plus sectors.

## Upgrades beyond the brief

- Three FinLit gauges (Part 26) and seven world indices as factors, not only the macro series.
- Weekday-hours freshness: Friday night's snapshot is still fresh on Monday evening, so weekends raise no false alarm.
- The route names each factor's source, observations and first and last date, and the N needed for each window.

## Open

- 750-session windows need about three years of each factor; the world store keeps about 14 months for most series, so most 750-session
  figures say "N too small" until a deeper history is loaded (a one-off back-fill).
- The Console runs table's "Companies in" column counts the series sent (500 companies + 35 sectors = 535) for this task.
- 14b, analogs and event studies, is the next task; Parts 17 and 18 show these figures to members.
