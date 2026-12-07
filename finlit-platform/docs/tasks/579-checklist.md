# Task #579: Global Desk Part 5, GDELT coverage and tone

Task words, verbatim (the build brief for task #579, 7 Dec 2026):

> Build Global Desk Part 5 (workspace task #579): GDELT coverage and tone. [...] Your spec is "#### Part 5 — GDELT coverage and tone, ported from
> `lab-global-tone`" (line ~554) in main_report.md, plus Part 5 in zero.md. In short: Port the Trading Lab's `lab-global-tone` work (find it under
> backend/finlit/lab/) to a shared world module. Read GDELT's bulk files (the 15-minute GKG/events exports, not the rate-limited DOC API) for how
> widely a story or topic is covered and in what tone. Link it to Part 2's entities and drivers. Part 2's entities job already reads the newest GKG
> file for unknown names, so reuse that code rather than fetching twice. Store aggregates per entity, driver and day: article count, source count,
> average tone, and a tone spread. Add a job and a cached public read route under /api/world/*. Add a small, clear proof view: for example, a
> coverage-and-tone strip for a driver or company in the Console, or on the Sources page under "How widely a story is covered". Keep it small;
> later parts use the data. Keep memory low. GKG files are large, so stream them. Respect GDELT's own update pace. Assignments: Migration number:
> 187. Decision numbers: D37–D40. Branch: claude/world-part-5. Test DB: finlit_test_579, with Redis db 15. API 8579, Vite 5179.

Rows 16 to 24 are the plan's Part 5 table (`main_report.md`), rows 25 to 28 zero.md's Part 5 lines; zero.md wins where they differ (the job's
name, the count source). Backend tests: `backend/tests/test_world_coverage.py` (named `test_...` below). Frontend:
`frontend/src/components/world/coverageStrip579.test.tsx` (vitest). Shots: `docs/tasks/579-shots/`, from a local build of this branch (API 8579,
DB `finlit_test_579`, Redis db 15, Vite 5179) after the job ran against GDELT's real files of 6 and 7 Dec 2026.

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | "Port the Trading Lab's `lab-global-tone` work ... to a shared world module" | Done | The branch's `lab/gtone.py` (never merged; not under `backend/finlit/lab/` on main) is ported into `backend/finlit/world/coverage.py`: its DOC API queries (now one per driver, 27), the pacer (7 s between calls, one 30 s pause after a 429 or a dropped connection), the percentile (ties count half) and the 90-day timelines (D39). test_the_pacer_keeps_gdelts_spacing_and_backs_off_after_a_429, test_doc_timelines_join_by_day, test_the_doc_api_gives_each_driver_its_90_days_once_a_day |
| 2 | "Read GDELT's bulk files (the 15-minute GKG/events exports, not the rate-limited DOC API) for how widely a story or topic is covered and in what tone" | Done | `world/gdelt.py`: both manifests (`lastupdate.txt`, `lastupdate-translation.txt`), the English and translingual GKG zips. The GKG is the count source, one row per article with its outlet and tone; the events export is not used for counts (many events per article, no tone spread) and is listed in the register as planned for Part 4 (D37). test_the_manifest_names_the_newest_file_and_is_asked_over_https, test_rows_stream_from_the_zip_with_titles_tone_places_and_language |
| 3 | "Link it to Part 2's entities and drivers" | Done | `coverage.Linker` with Part 2's matcher, aliases and driver links; the rules are D38. Tuned on real files: test_the_linker_finds_entities_and_drivers, test_the_false_hits_seen_in_real_files_stay_out ("Brent Venables", the Gold Cup, "gas pedal", a basketball "Border War", Italian "ai"), test_themes_count_only_when_mentioned_often_and_in_place, test_organisation_names_link_only_when_they_are_one_entitys_and_need_no_context, test_the_sample_files_link_without_the_noise, test_every_driver_has_a_rule_and_a_doc_search |
| 4 | "Part 2's entities job already reads the newest GKG file for unknown names, so reuse that code rather than fetching twice" | Done | Part 2's own download code is gone from `entities_job.py`; both use `world/gdelt.py`. The coverage job keeps each day's India-story organisation names in Redis (`world:gdelt:orgs:<IST day>`); the nightly `world-entities` job takes yesterday's whole day once (about 96 files' names instead of one file) and downloads the newest file only when that is missing. test_part_2_reads_the_kept_names_instead_of_downloading (no request made), test_the_job_reads_both_lanes_once_waits_for_a_late_file_and_feeds_part_2 |
| 5 | "Store aggregates per entity, driver and day: article count, source count, average tone, and a tone spread" | Done | Migration 187 `world_coverage_daily` (kind, key, IST day): `articles`, `articles_tl`, `sources` (distinct outlets), `tone_sum`, `tone_sq` and the generated `tone_avg` and `tone_sd` (population standard deviation), exact however many files are added. test_a_file_is_counted_once_and_the_store_gives_the_exact_average_and_spread, test_a_tally_keeps_exact_sums_for_the_average_and_the_spread |
| 6 | "Add a job" | Done | `world-gdelt` (`refresh-world-gdelt --max-minutes 5`): every 15 minutes, light, priority 25, 120 MB, limit 10, SLA 2 hours, `LIMIT_POLICY` entry, docs/JOBS.md row, worker command with `record_run`. test_the_world_gdelt_job_is_declared; test_jobs* and test_worker_commands_static pass |
| 7 | "a cached public read route under /api/world/*" | Done | `GET /api/world/tone` (every driver) and `?entity=<id>`: Redis 5 minutes, `Cache-Control: public, max-age=300, stale-while-revalidate=600`, cleared by each run; 400 for a malformed id, 404 for an unknown one. test_the_public_route_lists_every_driver_and_one_entity |
| 8 | "Add a small, clear proof view: ... on the Sources page under 'How widely a story is covered'" | Done | `components/world/CoverageStrip.tsx` inside that topic's card on `/world/sources` (the card spans its row): a driver choice, the latest complete day's articles, outlets, average tone and spread, the comparison or why there is none yet, today so far with the files read, a 30-day bar line, what the figures mean, the credit line and the describe-only line. Shots `strip-*`; vitest "sits in its topic's card ...", "switches driver ...", "names the DOC API ...", "before a complete day ..." |
| 9 | "Keep it small; later parts use the data" | Done | One strip in an existing card; `useEntityTone(id)` and `?entity=` are ready for company pages; the bar line is its own component (row 20) |
| 10 | "Keep memory low. GKG files are large, so stream them" | Done | `Http.download` streams 64 KB chunks into a temporary file (1 MB in memory, then disk) with a size cap; `gdelt.lines` reads the zip member line by line. test_reading_a_big_file_holds_one_line_at_a_time (6.7 MB of rows, Python peak under 1.5 MB). A live run of the whole worker process peaked at 107 MB (`ru_maxrss`), under the job's 120 MB weight |
| 11 | "Respect GDELT's own update pace" | Done | Every 15 minutes, GDELT's own interval; only files the manifest has named (never ahead of it), at most 4 a lane a run, each file once (`world_gdelt_slices`, same transaction); a file named before it is up (404) is asked next run; one request at a time to a host; the DOC API at most 2 drivers a run, each once a UTC day, 7 s apart. test_pending_files_newest_first_never_ahead_of_the_manifest, test_the_job_reads_both_lanes_once_waits_for_a_late_file_and_feeds_part_2 (asks counted) |
| 12 | "Migration number: 187" | Done | `backend/finlit/migrations/187_world_coverage.sql`; `tests/test_etf.py -k migration_numbering` passes |
| 13 | "Decision numbers: D37–D40" | Done | docs/WORLD.md: D37 the count source, D38 linking, D39 the DOC API and the Lab port, D40 days, comparisons and the register |
| 14 | "Branch: claude/world-part-5" | Done | Pushed; no PR opened (the coordinator opens it) |
| 15 | "Test DB: finlit_test_579, with Redis db 15. API 8579, Vite 5179" | Done | Every backend test run and the shots used these |
| 16 | Plan, Goal: "... multilingual coverage-volume and tone trends per driver" | Done | English and translingual lanes (65 languages), counted apart (`articles_tl`, "N translated"); per driver per IST day |
| 17 | Plan, User sees: "Sparklines such as 'Coverage of Red Sea shipping 4× its 30-day average' in the desk side rail and on driver pages" | Done for this part; the places come later | The strip writes "Coverage 2.1× its 30-day average of 101.5 articles a day" (vitest) with the bar line. The desk side rail (Part 6) and driver pages (Part 9) do not exist yet; they drop in `Sparkline` and `useWorldTone` |
| 18 | Plan, Data: "GDELT DOC 2.0, ... citation and link; one request per 5 s" | Done | DOC API calls 7 s apart (test asserts every pause at least 5 s); its own credit line "Source: the GDELT Project's DOC 2.0 API (https://www.gdeltproject.org/) ..." shown whenever its counts are used; the files' credit line on every answer |
| 19 | Plan, Backend: "Rebase `origin/lab-global-tone` ... onto main; rename the job `world-tone`; topics become Part 2 drivers; public route `/api/world/tone` carrying the GDELT citation; 429 backoff" | Done (job name per zero.md) | Ported by hand, not rebased (WORLD.md's triage: 20 conflicting files); the job is `world-gdelt`, zero.md's name for it, since it now reads the files; the 14 Lab topics became the 27 Part 2 drivers; the route carries `credit` and `docCredit`; the 429 pause in `Pacer` |
| 20 | Plan, Frontend: "Sparkline component reused by Parts 6, 9 and 21" | Done | `components/world/Sparkline.tsx` (generic points, label, unit, class); vitest "the Sparkline is a reusable daily line ..." |
| 21 | Plan: "Free" | Done | The route is public; the Sources page is open to visitors |
| 22 | Plan, Guardrails: "Described as coverage and tone, never as a prediction" | Done | "These figures describe coverage; they say nothing about where prices go next." and "Describes news coverage only; not a recommendation. Information only, not investment advice." on every answer; test_the_words_describe_and_never_advise (`finlit.wording.problems`), vitest word check |
| 23 | Plan, Proof of done: "Branch tests updated; spacing test (≥ 5 s); live data for all drivers" | Done | The Lab's tested parts are covered in `test_world_coverage.py` (row 1); the spacing test is test_the_pacer_keeps_gdelts_spacing_and_backs_off_after_a_429; live: the job counted all 96 English files of 6 Dec 2026 (IST) on the local copy, and 25 of the 27 drivers had articles that day (China API supply and EU CBAM had none, shown as 0); the route lists all 27 |
| 24 | Plan, Risks: "GDELT's manifest was intermittently empty on 6 Dec; shared-IP 429s" | Done | An empty manifest makes the run partial, never failed, and is recorded on the source row (test_a_manifest_gdelt_leaves_empty_makes_the_run_partial_never_failed); the DOC API answered 429 from this machine on 7 Dec: the run paused once, recorded "GDELT asked for fewer requests (HTTP 429)" and left the rest for the next run, while the file counts carried on |
| 25 | zero.md: "Coverage counts: per driver, from the GKG rows Part 4 already downloads. The throttled DOC API is now used only for enrichment" | Done (Part 4 not built yet) | Counts come from the files only; the DOC API's daily counts stand in for the comparison only while the files have fewer than 7 complete days, labelled, never added to the file counts (test_too_little_history_uses_the_doc_api_and_says_so_or_makes_no_comparison). Part 4 is not built, so this job downloads the files; Part 4 should read them through `world/gdelt.py` from this job (Open) |
| 26 | zero.md: "Port: `lab-global-tone`. Route: `/api/world/tone`" | Done | Rows 1 and 7 |
| 27 | zero.md job table: "`world-gdelt`: English and translingual GKG ... Server, light (streamed; only filtered rows kept) ... Every 15 min" | Done | Row 6; only the aggregates and the two open days' outlets are kept |
| 28 | zero.md fetch: "download the GKG zips, stream-parse them, keep the filtered rows ... then delete the zip" | Done | The temporary file is closed (deleted) after each file is counted |

## Shots (`docs/tasks/579-shots/`, desktop 1280 and phone 390, light and dark; each at most 200 KB)

- `strip-*`: the topic "How widely a story is covered" on `/world/sources`: the English GKG serving now (last read minutes ago), translingual
  standing by, the DOC API "Not answering" (it answered 429 from this machine that morning), BigQuery coming; then the strip on its default
  driver (AI capex, the most covered on the latest complete day): 6 Dec, 1,463 articles from 697 outlets, tone −0.8, spread ±2.8; "No 30-day
  comparison yet ... 0 so far" (the local copy has one complete day); today so far with the files read; what the figures mean; the credit line.

No sideways scroll and no console errors in any of the four views (checked by the shot script). The comparison line and the bar line need 7
complete days; they are shown with test data in the vitest file.

## Upgrades (beyond the brief)

- **The serving source on the Sources page**: the job records which lane serves the topic in `world_groups`, as Part 22's resolver does, so the
  card says "Read from GDELT 2.0 Global Knowledge Graph (English) · last read N min ago" and marks it "Serving now".
- **Translated coverage counted apart**: "37 translated" beside the articles, from the translingual lane.
- **Late files and gaps**: a translingual file GDELT names an hour before it is up is asked again; a missed hour is filled in about two runs; filling
  an older gap never makes a source look behind.
- **Exact tone over any number of files**: sums and sums of squares, so the average and the spread never drift.
- **Part 2 reads a whole day of names**: about 96 files' worth instead of the newest file, with no extra download.
- **Any entity**: `/api/world/tone?entity=co:RELIANCE` and `useEntityTone` for company pages later.
- **Precision tuning on real files**: theme mentions must be at least 3, phrases in English titles only, a "strict" driver needs its place.

## Standing rules checked

- Wording: the route's texts pass `finlit.wording.problems`; nothing reads as advice; no buy or sell words.
- No model name in code, tests, commits or the PR. No secret: GDELT needs no key.
- Jobs: one new 15-minute job with an SLA and a deadline below its limit; Part 2's job keeps its schedule and gets more names, not fewer.
- bandit `-ll` on the new and changed files: no finding. URL checks compare `url.host`, never a substring.
- Lint (0 errors, 53 warnings as before), `tsc -b`, `npm run build`, vitest: see the PR's test section.

## Open

- Part 4 should take the GKG rows from this job's reader instead of downloading them again (zero.md, row 25).
- The desk side rail (Part 6) and driver pages (Part 9) show the strip and `Sparkline` when they are built.
- `gdelt-history` (BigQuery, monthly) for Parts 9, 14 and 17.
- The first 30-day comparison from the files appears after 7 complete days on the server; until then the DOC API's counts stand in where it
  answers, else the strip says why there is none.
