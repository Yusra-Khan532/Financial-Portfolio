# Task #570: Global Desk Part 24, offload compute (GitHub Actions, Kaggle)

The owner in chat, 7 Dec 2026: "Continue the work with full speed. Run multiple agents parallelly and with full focus. Don't compromise with quality."
Earlier: "Start your work on mm, implementing the feature of global news."
This task is Part 24 of docs/WORLD.md (the zero-budget plan): heavy Global Desk compute runs off the server on free runners (GitHub Actions,
Kaggle) and lands its results back through one guarded upload route.

Part 24's table, word for word from the zero-budget plan ("Part 24 — Offload compute (M)"), each row split into its points, with the evidence.
Tests are in `backend/tests/test_world_offload.py` (36) and `frontend/src/components/admin/OffloadAdmin.test.tsx` (4); shots in `570-shots/`.

| # | Requirement (words of the plan) | Status | Evidence |
|---|---|---|---|
| 1 | "Goal: Run heavy batch work on free machines while the server keeps serving pages" | Done | `.github/workflows/offload-world-betas.yml` runs the first task on GitHub's machines; the server only exports inputs (one streamed gzip query) and stores results; the client never touches the database. Local run: export 0.04 s on the API, compute on the runner |
| 2 | "User sees: Nothing, except faster pages and wider statistics" | Done | no member page changes; the only visible part is Console > Data health > Offloaded work (admin). Wider statistics: `world_betas` (beta, correlation, n for 4 world series × 60/250 sessions × every company with prices), ready for Parts 7, 13, 26 |
| 3 | "Data: Signed exports of the inputs each job needs" | Done | `GET /api/world/offload/export/{task}` signed with HMAC-SHA256 over task, run id and expiry (at most 6 h ahead); 403 tampered, 410 expired, 503 no secret; test_export_addresses_are_signed_expiring_and_tamper_proof, test_the_export_is_signed_gzip_with_every_input_and_enters_the_run |
| 4 | "Backend: Dispatch: an `offload-dispatch` job in the registry calls `workflow_dispatch` in the NIGHT window" | Done | `jobs/registry.py` Job `offload-dispatch` (every 30 min, limit 8, `--max-minutes 3`, LIMIT_POLICY, docs/JOBS.md row); `world/offload/dispatch.py` posts `workflows/offload-world-betas.yml/dispatches` with `{"ref", "inputs": {"run_id"}}` only in 23:00–05:00 IST; test_dispatch_only_in_the_night_window_once_a_night_and_fallback_after_the_runner_had_its_chance, test_dispatch_calls_workflow_dispatch_with_the_run_id_and_a_missed_deadline_falls_back (fake GitHub), test_the_job_is_registered_with_its_limit_policy_and_command |
| 5 | "Workflows: `.github/workflows/offload-*.yml` for statistics, backfills, translation and regression" | Statistics done; others with their parts | `offload-world-betas.yml` (statistics). Backfills (Part 15), translation (Part 4) and regression (Part 12) add their own `offload-<task>.yml` and a `TASKS` entry when those parts exist; the lint already checks every `offload-*.yml` |
| 6 | "Endpoints: a signed export endpoint" | Done | see 3 |
| 7 | "and an authenticated, idempotent results endpoint" | Done | `POST /api/world/offload/results/{task}`: HMAC over task, run, timestamp and SHA-256 of the body; 5-minute window; once per run id ("duplicate" changes nothing); schema check; one transaction; partial (<50% of companies) refused; older than results in place refused; test_results_are_signed_over_the_body_and_the_time_in_a_five_minute_window, test_results_are_stored_once_per_run_and_a_bad_or_failed_run_leaves_the_previous_results, test_the_results_route_refuses_unsigned_replayed_and_mismatched_posts |
| 8 | "Other runners: a Kaggle notebook for annual reports" | Stub done, not run | `world/offload/runners/kaggle_notebook.py` (Kaggle secret, sparse clone, client `--runner kaggle`); the annual-report task itself is Part 13/15 work; not run on Kaggle (brief: do not) |
| 9 | "and an optional Oracle helper on the same contract" | Done | `world/offload/runners/oracle_helper.sh` (cron line, `--runner oracle --skip-if-fresh-hours 20`, log of counts) |
| 10 | "Logs: print counts only" | Done | `client.say()` is the only output (fixed words and numbers); test_the_client_prints_counts_only; lint checks no `print(`, one `sys.stdout.write`; local run output below |
| 11 | "First task: a 30-minute model benchmark on the t3.small" | Replaced (D20) | No model exists yet to benchmark (they arrive with Parts 4 and 15); the first task is world betas, and the ledger records compute seconds per run on the runner and on the server, so the benchmark is a ledger report once a model task exists. Recorded as decision D20 in docs/WORLD.md |
| 12 | "Frontend: Offloaded jobs appear in the Console jobs page" | Done | Console > Data health: the jobs banner (bannerLines) takes the offload rows like any job; the "Offloaded work" panel below it; `570-shots/offloaded-work-{desktop,phone}-{light,dark}.png`, `offloaded-work-task-{desktop,phone}.png`; OffloadAdmin.test.tsx (4 tests, incl. "an overdue offloaded task reaches the Data health banner") |
| 13 | "and `/api/jobs/status` like any other" | Done | rows with `class: "offload"`, the same fields, SLA 30 h, late / overdue, `offloaded: [...]`; dataset `offload_world_betas` in the freshness report; test_offloaded_tasks_appear_in_jobs_status_with_freshness_and_alerts; local: `offloaded ['world-betas']`, row state `failed`, reason "results refused: …; the previous results stay in place" |
| 14 | "Plan: Internal" | Done | export/results routes need the shared secret; Console routes need admin, sign-in code, Origin, CSRF; public status names no key ("a key is not set on the server") |
| 15 | "Proof: A dispatched run writes results that the next page load shows" | Done | test_a_dispatched_run_lands_and_the_next_page_load_shows_it (ASGI: results then admin view); local end-to-end below (client against the API on port 8124, then /api/jobs/status and the Console page) |
| 16 | "A failed run leaves the previous results in place and raises a freshness alert" | Done | test_results_are_stored_once_per_run_and_a_bad_or_failed_run_leaves_the_previous_results (failure report, schema refusal, partial, a write that fails half-way: table identical), test_offloaded_tasks_appear_in_jobs_status_with_freshness_and_alerts (late after failure, stale at 54 h, overdue, admin bell, resolved by the next good run); local: failed + malformed run, table unchanged (240 rows, same run id and sum) |
| 17 | "Risks: Runner queue delays: a results deadline triggers an on-box fallback at reduced scope, such as betas for the top 100 only" | Done | 3-hour deadline per dispatched run; past it the run is "expired" and `dispatch.fallback` computes the 100 largest companies on the server through the same ledger path (scope "reduced", job degraded); test_dispatch_calls_workflow_dispatch_with_the_run_id_and_a_missed_deadline_falls_back, test_no_key_is_reported_cleanly_and_the_server_runs_the_reduced_version; local `worker offload-dispatch --force dispatch` with no token: not-sent + server run of 240 rows, status degraded |
| 18 | "Public logs: a lint step fails any workflow that prints rows" | Done | `python -m finlit.world.offload.lint` is the workflow's first step (allowlisted commands only, no `${{ }}` in commands, secrets only as env, no artifact upload or debug logging, read-only permissions, runners without print/echo/cat/set -x); test_every_offload_workflow_passes_the_lint_and_one_exists, test_the_lint_fails_a_workflow_that_could_print_rows (10 bad variants) |

## Guidance points from the brief

| # | Point | Evidence |
|---|---|---|
| 19 | OFFLOAD_SECRET HMAC, expiring export URLs | `contract.py`; item 3 |
| 20 | Results: HMAC of body + timestamp, replay window, idempotent by run id, schema-validated, atomic | item 7; savepoint write; test with a write that fails half-way |
| 21 | Run ledger feeding /api/jobs/status with overdue / freshness alerts | migration 181 `offload_runs`; `ledger.py`; items 13, 16 |
| 22 | Runner-agnostic client + Kaggle stub | `client.py` (`--runner github|kaggle|oracle|manual`); item 8 |
| 23 | How to switch it on (server env vars, repo secret names) | docs/WORLD.md "Part 24: what is in place" > Switching it on; `deploy/aws/.env.aws.example` (OFFLOAD_SECRET, OFFLOAD_GH_TOKEN, optional OFFLOAD_GH_REPO / OFFLOAD_GH_REF); Actions secret OFFLOAD_SECRET, variable FINLIT_SITE_URL |
| 24 | NIGHT window and no-key tests | test_dispatch_only_in_the_night_window…, test_no_key_is_reported_cleanly_and_the_server_runs_the_reduced_version |
| 25 | 4-view screenshots of the Console page | `570-shots/offloaded-work-desktop-light.png`, `-desktop-dark.png`, `-phone-light.png`, `-phone-dark.png` (deviceScaleFactor 2, no sideways overflow in any view) |

## Local end-to-end run (6 Dec 2026, 23:18 UTC; database finlit_test_p24_shots, API on port 8124, 30 companies × 272 sessions)

```
$ python -m finlit.world.offload.client world-betas --runner manual --run-id manual-e2e-570-0001
start runner=manual
export bytes=38158
export symbols=30 days=251 factors=4 seconds=0.04
compute rows=240 seconds=0.01
stored rows=240                                            (exit 0)
$ (the same run id again)                     ... duplicate rows=240      (exit 0, nothing changed)
$ ... --run-id manual-e2e-570-0002 --skip-if-fresh-hours 20   skipped fresh=1 age_hours=0.00   (exit 0)
$ (a wrong secret)                            start runner=manual / failed http=403   (exit 1)
a failure report (run 0004)                   200 {"status": "recorded", "outcome": "failed"}
a malformed result (run 0005, corr 2.5)       422 {"status": "rejected", "detail": "row 0: corr must be between -1 and 1"}
world_betas before / after                    240 rows, run manual-e2e-570-0001, same sum: unchanged
GET /api/jobs/status                          offloaded ['world-betas']; world-betas failed: "results refused: row 0: corr must be
                                              between -1 and 1; the previous results stay in place"; lastSuccessAt set; rows 240
$ python -m finlit.worker offload-dispatch --max-minutes 3 --force dispatch      (no OFFLOAD_GH_TOKEN)
{'status': 'partial', 'error': "world-betas: no-key: OFFLOAD_GH_TOKEN is not set in /opt/finlit/.env.aws (...); the server computed the
betas of the 100 largest companies by market value"}
GET /api/jobs/status                          world-betas degraded: "no-key: a key is not set on the server (Console > Data health
                                              names it); the server computed ... (240 rows)"
```

## Tests run

- Backend: `tests/test_world_offload.py` 36 passed (after the CI fix of 7 Dec: fixed clocks around 23:00 and 00:00 IST and 00:00 UTC, and a hostile-line lint test); with `test_world_*.py`, `test_wording.py`, `tests/test_jobs*.py` and the files that read
  the touched docs and config: 713 passed; a second shard (security, worker commands, auth, integration, ask, discovery, EOD, fund files, macro
  outlook, MF, SEO, prism, scorelive): 512 passed. bandit -ll on the changed code: no issues.
- Frontend: `npx tsc -b` clean; vitest on `components/admin`, `src/styles`, `components/header`, `components/nav`, `src/lib`, `pages/Console`:
  313 files, 3088 passed; `npm run build` ok; `npm run lint` 0 errors, 53 warnings (unchanged).
