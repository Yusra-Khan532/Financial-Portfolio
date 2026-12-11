# Task #654: the economic calendar's Nasdaq read gets no answer from the server (relay and a stand-in)

Decisions D133-D137 in docs/WORLD.md. Migration 233 (`econ_values_sources`), no new job, no new route (two fields added to `/api/world/calendar`).
Tests: `backend/tests/test_world_calendar_relay_654.py` (12, new), `backend/tests/test_world_calendar.py` (35, two assertions adjusted for the
stand-in's request and rows), `frontend/src/pages/WorldCalendar.test.tsx` (7, one row and two checks added), plus the suites listed at the end.

## Before (live, 11 Dec 2026, https://finlitventures.com/api/world/methodology, lane `world_calendar`)

```
"status": "stale", "actual": "10 Dec 18:32 IST",
"detail": "Nasdaq economic calendar has not given a good read yet (no answer within 15 s); the lane's other sources last answered 10 Dec 18:32 IST;
           late: Nasdaq economic calendar (not answering, has not answered yet: no answer within 15 s)"
```
Reproduced from the build container the same day with the job's own client (`calendar.make_http`, FinLit's User-Agent):
`api.nasdaq.com` -> `NoAnswer: no answer within 15 s` (curl: HTTP/2 stream INTERNAL_ERROR). `nfs.faireconomy.media` answered 200 with JSON.

**Cause:** `api.nasdaq.com` gives no answer to the server's requests (from the AWS address, and from this container), and the calendar had no
other route to Nasdaq and no other source for the release figures, so the lane, decided by Nasdaq alone, stayed stale while the Fed, ECB, BoJ
and Cleveland Fed steps succeeded.

## Step 0: the task, word for word, as numbered points

| # | Point | Where | Evidence |
|---|---|---|---|
| 1 | "when the direct Nasdaq read gets no answer, ask the same address through the existing Cloudflare Worker relay, the way deals.py / earnings/transcripts.py do (relay_settings(): EXCHANGE_RELAY_URL/KEY, else AMFI_RELAY_URL/KEY)" | `world/calendar.py` `_nasdaq_day`, `_relay_get`, `_relay_default` (imports `earnings.transcripts.relay_settings`) | test `a_nasdaq_day_with_no_answer_is_asked_through_the_relay` (direct ConnectTimeout -> 1 direct request, 15 relay requests, 54 Nasdaq rows, `full_via: relay`) |
| 2 | "Add api.nasdaq.com (exact host, the /api/calendar/economicevents path only, GET only) to the worker's allowlist in finlit-platform/deploy/amfi-relay/worker.js" | `worker.js` `isNasdaq`, `allowed`, the method check, redirects only to the same host and path | test `the_worker_allows_only_nasdaqs_calendar_path_by_get` (runs the worker in node: the path 200; another path, a subdomain, a look-alike host, www, http, another port 404; POST 405; no key 403) |
| 3 | "update its README with the one redeploy step for the owner" | `deploy/amfi-relay/README.md`, section "11 Dec 2026" | the section's "Owner step (once)" |
| 4 | "A relay that could not reach Nasdaq never stands in for Nasdaq's own answer (keep the honest source attribution)" | `_relay_get`: only `X-Relay` without `X-Relay-Error`, status 200; no redirect followed; rows stay `nasdaq-econ-calendar` | test `a_relay_that_did_not_reach_nasdaq_never_stands_in_for_it` (relay error, an answer without the relay's mark, a redirect: no Nasdaq row, Nasdaq's failure with both reasons, no key in the error) |
| 5 | "A second free stand-in source for the release figures, reachable without the relay" | ForexFactory weekly calendar JSON, register row `ff-weekly-calendar` | D135; live read from this container: 102 rows |
| 6 | "Research and pick one that is free and plain JSON/CSV/HTML" | `https://nfs.faireconomy.media/ff_calendar_thisweek.json` | D135 (why, over the agencies' own calendars, and its limits) |
| 7 | "verify its shape from this container if the network allows ... pin the parser to a documented sample" | fixture `tests/fixtures/world/calendar/ff_thisweek_20261211.json` (read live 11 Dec 2026, 103 events) | test `the_stand_in_is_read_with_its_own_source_never_as_nasdaq` |
| 8 | "Store its rows with their own source_id and source_url, never labelled as Nasdaq" | `parse_ff`: `source_id ff-weekly-calendar`, `source_url` forexfactory.com/calendar, keys `ff:` | same test; the forecast cell says "Forecast", source "ForexFactory" (test `the_stand_ins_cells_say_where_they_come_from`) |
| 9 | "merge with Nasdaq rows by country+time+name without duplicating" | `release_name`, `pair_releases`, `absorb` (in `write`), `fold` (stand-in rows for official meetings) | tests `pairing_by_country_time_and_name`, `the_stand_in_merges_into_nasdaq_without_duplicates` (one row a release after Nasdaq answers, after re-reads, and for the FOMC meeting) |
| 10 | "consensus/prior from it only where Nasdaq gave none" | `absorb` and `fold` fill only blank cells; migration 233 `consensus_source`, `prior_source`; API `priorSource`, page "from ForexFactory" | merge test (Nasdaq's own consensus and prior kept; a later Nasdaq consensus takes the cell and its source); frontend test "lists the events by IST day" |
| 11 | "Update the freshness lane so it is fresh when either source gave a full read" | `jobs/freshness.py`: lane primary both rows, `calendar_facts` (newer of `full` and `standin_full`) | test `the_lane_is_fresh_from_either_calendar_and_names_which` |
| 12 | "and its detail names which one" | "last full read from Nasdaq", "... from Nasdaq through FinLit's relay", "... from the ForexFactory weekly calendar (standing in for Nasdaq)"; the page's "Last full read ..., from ..." | same test; frontend test |
| 13 | "never send a browser-spoofing User-Agent (use the project's existing honest UA)" | `calendar.UA` sent and forwarded as `X-Fwd-User-Agent`; the worker uses `FinLitRelay/1.0` for Nasdaq when none is sent, never its browser string | relay test checks the headers (no "Mozilla"); worker test checks the agent Nasdaq receives |
| 14 | "never stop or weaken any job, schedule, timeout or retry" | registry untouched; 15 s per request and the 3-minute deadline unchanged; Nasdaq's `full` (the full-read timing) set exactly as before | `test_register_topics_and_the_job` unchanged and passing |
| 15 | "describe, never advise" | new wording is descriptive (blank reasons, lane detail, docs) | catalogue wording test passes |
| 16 | "no model names in code or commits; no secrets anywhere; never commit .claude/worktrees/" | the relay key is a test value (`test-key`), checked not to reach the error text | diff reviewed |
| 17 | "If you need a migration, use the next free number after the highest ... on origin/main" | 233 (232 the highest on origin/main; no remote branch holds 233) | `233_econ_values_sources.sql` |
| 18 | "Record decisions in docs/WORLD.md using the next free D number" | D133-D137 (D132 the highest) | docs/WORLD.md |
| 19 | "Tests ... relay fallback on timeout, stand-in parse, merge without duplicates, lane fresh from either source. Run the existing world calendar tests too." | see below | see below |

Standing rules: numbers as the source printed them, every blank with its reason (the stand-in's rows say it gives no released figure); the
disclaimer unchanged; no plan gate touched; no job stopped or weakened. The page change is one small line per cell (no layout change).

## Tests run (database `cal654`)

- `test_world_calendar_relay_654.py` 12 passed (new); `test_world_calendar.py` 35 passed; `test_world_quality.py`, `test_world_brief.py`: 97 passed with the two above.
- 317 passed: world calendar, relay, quality, register, freshness, health, brief, adapters, exchange relay, NSE relay, gauges, widgets, coverage, job registry, screen.
- 374 passed: world entities, factor betas, impact, impact v2, markets, media, offload, wire, jobs due, supervisor, MCP.
- Frontend: `WorldCalendar.test.tsx` and `worldCalendar.test.ts` 13 passed; `tsc --noEmit` clean. Bandit on the changed backend files: no finding.

## Open

- The owner redeploys the worker once (deploy/amfi-relay/README.md). Until then the relay answers Nasdaq addresses 404 "host not allowed",
  which the job reads as the relay not reaching Nasdaq; the stand-in keeps the lane fresh meanwhile.
- Whether Nasdaq answers Cloudflare's addresses with FinLit's own User-Agent is not known until the redeploy; the job's register row will say.
- The stand-in covers this week and the major currencies only (no India rows) and gives no released figures.
- Not done here (the caller's instruction): no pull request, no merge, no workspace update, no live after-check.
