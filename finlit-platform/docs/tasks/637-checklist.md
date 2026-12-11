# Task #637: Global Desk Part 12, quality harness, gold set and freshness monitoring

Branch `claude/world-part-12` from main (27c45394b), merged with origin/main again before the push. Migration **204** (free on main when
merged). Decisions **D77 to D80** in `docs/WORLD.md`. Every point of the brief is a row; each has its evidence.

**Before (live, 11 Dec 2026, 00:46 IST, `https://finlitventures.com/api/jobs/status`)**: `world_calendar` read **unknown** (Nasdaq's
`nasdaq-econ-calendar` had never succeeded: health failing, no last success, while the Fed, ECB and BoJ pages and the stored events held data);
`offload_factor_betas` read **unknown** ("no results yet: last run not sent (no-key)"). Every other world dataset read fresh; `world_tags` and
the gauges lane were not in the live list (Part 10's job not deployed at the time); `gdelt-doc-api` was failing and `gdelt-gkg-en` was fine.

**Shots** (`docs/tasks/637-shots/`, 24 files, 30 to 197 KB each): a local build of this branch (API on port 8637, database
`finlit_shots_637`, Redis db 12) with a freshness report shaped like the live state above, the gold set scored once with the offline dictionary
(as CI scores it) and one correction entry (the calendar fix of this task); an administrator with MFA for the Console. Long pages are cut into
parts (`-1`, `-2`, ...) to stay under 200 KB. Each view was checked by script: page width equal to the viewport (no sideways scroll) and no
console error, in all 8 views (methodology and Console; desktop 1280 and phone 390; light and dark).

| # | Point of the brief | Status | Evidence |
|---|---|---|---|
| 1 | Grow Part 10's 188-headline gold set into a versioned set of about 300 stories, versioned with the taxonomy and the rules | Done | `backend/finlit/world/gold_set.txt` (300 stories: 188 from Part 10, 83 from Part 2's held-out set, 29 new from the recorded feeds), `gold.VERSION` 2026-12-10.1, `gold.taxonomy_version()` 27:c25da8d5, scored against `impact.rules_version()`; test_the_gold_set_has_300_labelled_stories_and_says_who_labelled_them, test_the_versions_name_what_was_measured |
| 2 | Label each story for driver, entities (Part 2's matcher) and India relevance | Done | Every row has drivers, entity ids (all in Part 2's dictionary: checked by the first test) and yes/no; the labelling rules are in the file's header |
| 3 | CI tests that fail below set floors for precision, recall and entity linking; record the floors and how they were measured | Done | `gold.FLOORS` (drivers 0.93 / 0.86, entities 0.93 / 0.95, India 0.96 / 0.87) and `gold.MEASURED` (on 10 Dec 2026, rules 2026-12-07.1:48735aa798, offline dictionary: drivers 0.951 / 0.887, entities 0.952 / 0.980, India 0.983 / 0.897, N = 300); test_the_rules_and_the_matcher_stay_above_the_floors, test_the_recorded_figures_are_the_ones_measured (fails if the record drifts while the rules' version is the same); D77 |
| 4 | Record honestly who labelled what, as a labeller field | Done | Each row ends `d:<labeller> e:<labeller> i:<labeller>`; the header says every first label was machine-written by an AI coding session (auto-569, auto-592, auto-637: tasks #569, #592, #637), not by a person (follow-up: the labeller ids no longer name a model), and that 26 entity rows differ from the matcher and follow the rules; shown on the page ("Who labelled it", shot `methodology-*-2` / `-1`) and in the Console |
| 5 | A Console labelling view, backed by a table in migration 204, so the team can add a second label; agreement as a figure | Done | `world_gold_labels` (migration 204); Console > World health > "Label the gold set" (blind: the first label shows only after one's own is saved); `gold.agreement` (exact share, overlap, Cohen's kappa for India, N); WorldHealthAdmin.test.tsx "labels blind", test_world_health_methodology_labels_and_corrections, test_agreement_exact_overlap_and_kappa; shot `console-*-2`; D78 |
| 6 | Freshness per source and lane in `jobs/freshness.py`: official wire 30 min, media 1 h, GDELT tone 3 h, markets EOD 30 h, calendar daily | Done | `WORLD_LANES` (wire 0.5 / 2 h, media 1 / 3 h, tone 3 / 6 h, markets 30 / 54 h, calendar 24 / 30 h); test_each_lane_has_the_promised_thresholds; D79 |
| 7 | Others only where the lane exists: tags, clusters, gauges, screen | Done (screen not built) | `world_tags`, `world_stories`, `world_gauges` lanes (1 / 3 h, 1 / 3 h, 3 / 6 h); Part 7's screen does not exist, so no lane (D79 says it is added with Part 7) |
| 8 | Fix: `world_calendar` reads "unknown" while Nasdaq's calendar fails; it must read "stale" or say which source is late, never "unknown" when data exists | Done | `judge_lane`: the deciding source never answered while the lane holds data reads stale and names it with its last error; test_the_calendar_reads_stale_and_names_nasdaq_never_unknown; test_a_stale_calendar_lane_forces_its_job_and_then_alerts (the supervisor forces world-calendar twice, then `stale:world_calendar` names Nasdaq) |
| 9 | Check every world dataset in the public `/api/jobs/status` and fix any other "unknown" | Done | Live check above; `offload_factor_betas` (and every offloaded task) now reads stale after a failed run with nothing kept and late before its first run (`ledger.judge`); test_every_world_dataset_in_the_report_has_a_known_status_when_data_exists |
| 10 | Corrections log in migration 204: what was wrong, what changed, when, by whom, the story or item | Done | `world_corrections` (wrong_since, created_at, what_wrong, what_changed, by_name and by_user, concerns kind, reference and link); a trigger refuses edits and deletes, an entry is withdrawn with its reason; test_the_corrections_log_is_never_edited_or_deleted; D80 |
| 11 | Administrators add entries in the Console | Done | Console > World health > "Corrections log" (add, withdraw; audited; words through the no-advice check; links a FinLit path or https only, compared by parsed host); test_a_correction_describes_and_links_safely, WorldHealthAdmin.test.tsx "adds a correction ..."; shot `console-*-2` / `-3` |
| 12 | The public reads them on the methodology page | Done | `/world/methodology` "Corrections" (withdrawn entries left out); WorldMethodology.test.tsx "lists each correction ..."; shot `methodology-*-2` |
| 13 | AI usage panel reading Part 23's router counters: calls, fallbacks and remaining free quota per provider today; counts only, never keys | Done | `quality_api.ai_usage` (Quota.usage per provider: calls, ok, fallbacks = quota + error + invalid, cap and left, next reset; state words with "Not set up" for a missing key); plus `ai:fo:<IST day>` facts-only counts written by the router; test_the_ai_usage_counts_fallbacks_and_facts_only, test_a_call_that_ends_on_facts_only_is_counted_for_the_panel, the route test asserts no `keyEnv`, `_API_KEY`, `modelId`; shot `console-*-3` |
| 14 | Console "World health" panel (administrators only): lanes' freshness, gold-set scores and version, corrections, AI usage, offloaded tasks' last results | Done | Console tab "World health" (`components/admin/WorldHealthAdmin.tsx`), `GET /api/world/admin/health` behind admin_ctx (anonymous and member refused in the route test); WorldHealthAdmin.test.tsx (6); shots `console-*` |
| 15 | Public page "Methodology and corrections" at `/world/methodology`: stories formed, tagged, linked to India (Parts 4, 9, 10) | Done | "How the desk works" (A story, Its tags, Its link to India); WorldMethodology.test.tsx "explains how a story is formed ..."; shot `methodology-*-1` |
| 16 | ... the sources and lanes, with delays and as-of times | Done | "Sources and lanes" table: promise, late and behind limits, state, last good read, the check's time and the lane count; a late lane's reason; link to `/world/sources` for each source's own delay and credit line; shot `methodology-*-1` |
| 17 | ... the gold set's size, version and scores | Done | "How often the tags are right": N, gold-set, taxonomy and rules versions, time, precision and recall per part, floors, labellers, second labels; shots `methodology-*-1` / `-2` |
| 18 | ... the corrections log | Done | Row 12 |
| 19 | Classify it in `seo.py` as public and indexed | Done | `PUBLIC["world/methodology"]`; tests/test_seo.py (24 passed, every route classified, title and description lengths); `docs/search-growth/PROGRESS.md` entry |
| 20 | No market hit rates, no performance claims; tagging accuracy is a method figure | Done | The page says so in the gold-set section; WorldMethodology.test.tsx "describes and never advises, and publishes no market or performance claim" |
| 21 | Link it from `/world/sources` and the desk's footer where sensible | Done (footer with Part 6) | A "Methodology and corrections" card on `/world/sources`; "How the tags are checked" on the impact card's as-of line; there is no desk footer yet (Part 6), noted in WORLD.md |
| 22 | Describe, never advise; every number carries its as-of time and N | Done | Every new text line through `finlit.wording.problems` (scratch check, no finding); corrections checked on save; scores carry time and N; lanes carry the check's time |
| 23 | Screenshots of the page and the Console panel: desktop 1280 and phone 390, light and dark | Done | `docs/tasks/637-shots/methodology-{desktop,phone}-{light,dark}-N.jpg`, `console-...-N.jpg` (24 files, each at most 200 KB, no sideways scroll, no console errors) |
| 24 | Do not build calibration against returns; leave a stub saying what Part 15 adds | Done | WORLD.md "Calibration against returns: Part 15 adds it" |
| 25 | Any job added is declared fully in `jobs/registry.py` with its JOBS.md row | Done | `world-gold` (daily 21:40 IST, light, 120 MB, limit 5 min, SLA 30 h, LIMIT_POLICY entry, worker command, admin alert in jobs/cli.py); JOBS.md row; test_the_world_gold_job_is_declared_in_full |
| 26 | Migration numbering checked after merging origin/main | Done | `tests/test_etf.py -k migration_numbering` passed after the merge (204 is the newest on main) |
| 27 | WORLD.md row Done, "## Part 12: what is in place" before Part 13, D77-D80 after D76; MAINTAINER-MAP one line; JOBS.md one row | Done | `docs/WORLD.md`, `docs/MAINTAINER-MAP.md`, `docs/JOBS.md` |

## Upgrades (beyond the brief)

- Blind second labelling (the first label hidden until one's own is saved) and Cohen's kappa for India relevance, so agreement measures two
  independent readings.
- A lane's detail names every late source with its last error, addresses cut to their host and key names hidden, in `/api/jobs/status` too.
- The router now counts calls that end on the facts-only result per task (`ai:fo:<IST day>`), shown in the Console.
- The corrections log cannot be edited or deleted (a database trigger); an entry added in error is withdrawn with its reason.
- Console > World health lists the stories the last scoring got wrong and has "Score now"; the nightly score rings the admin bell under a floor.
- The impact card links to the methodology page from its as-of line.

## Tests

- Backend: `tests/test_world_gold.py` (10), `tests/test_world_quality.py` (10); every `tests/test_world_*.py`, `tests/test_jobs*.py`,
  `tests/test_worker_commands_static.py`, `tests/test_seo.py`: 916 passed, 1 skipped (the embedding model file is not on this machine);
  `tests/test_etf.py -k migration_numbering` 1 passed after the merge. bandit `-ll` on `finlit`: no Medium or High finding.
- Frontend: `WorldMethodology.test.tsx` (9), `WorldHealthAdmin.test.tsx` (6); vitest on `src/styles`, `src/components/admin`,
  `src/components/world`, `src/lib` and the world pages: 332 files, 3,174 tests passed; `tsc -b` clean; lint 0 errors, 0 warnings on the
  touched files; `vite build` passes.

## Findings for Part 15 (the rules were not changed here)

The scoring got 70 stories wrong, among them a neighbour's central bank read as the RBI (the Reserve Bank of Australia), mentha oil read as crude
oil, a chip maker read as AI spending, and 26 India stories with no driver and no Indian name linked. Console > World health lists them.

## Open

- Second labels from the team (the agreement figures fill as they come in).
- The desk's footer link (Part 6) and Part 7's screen lane.
- Calibration against returns (Part 15).
- `docs/WORLD.md`'s parts table carries duplicate rows for Parts 8 and 9 from an earlier merge (not touched here).
