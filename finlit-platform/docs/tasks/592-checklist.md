# Task #592: Global Desk Part 10, story impact cards v1 (rule-based), "How this reaches India"

Task words, verbatim (the plan's Part 10 in main_report.md, and the zero-budget row that wins where they differ):

> Goal: Every story shows how it can reach India: deterministic, transparent, cheap.
> User sees: A "How this reaches India" card in the pane and on the story page: matched drivers with "matched because" (terms and entities),
> channels, sectors with mechanism lines, links to sector pages and "companies classified in this sector", caveats, as-of; "No India link found"
> when nothing matches.
> Backend: Light job `world-tag` every 10 min: driver tags from entity hits, keyword rules, provider concepts and GDELT themes into
> `story_drivers` (story, driver, method, matched terms, score); `/api/world/stories/{id}/impact`.
> Frontend: Impact card component reused by Parts 11, 17 and 18.
> Plan: Free; company lists shown when signed in.
> Guardrails: No company-level direction words; the explanation of why the tag matched is visible.
> Proof of done: Driver-tag precision ≥ 0.85 on the Part 12 gold set before release; UI tests.
> Risks: Keyword misfires (palm oil vs crude) are fixed by entity disambiguation; low recall at first.
>
> (zero-budget) Tag input: GDELT theme codes added. Otherwise unchanged, since it was already rule-based with no AI cost. Job and route:
> `world-tag` and the impact route.
>
> (Coordinator) Migration 203 ONLY (194 to 197 taken on main). Decisions D73-D76 ONLY. Branch claude/world-part-10 from the latest origin/main;
> the route gated like the other desk routes (403 desk_closed for members until the desk opens, administrators always); describe, never advise
> (finlit.wording.problems on every line); a hand-labelled set of at least 60 headlines, precision at least 0.85 reported honestly with recall;
> API, job and UI tests; 4-view screenshots; show the card where a story is visible today; say how Part 6's slot renders it.

Backend tests: `backend/tests/test_world_impact.py` (16, named `test_...` below). Gold set: `backend/tests/fixtures/world/impact_gold_592.txt`
(188 headlines). Frontend: `frontend/src/components/world/impactCard592.test.tsx` (vitest, 13) and the updated
`storiesLatest587.test.tsx`. Shots: `docs/tasks/592-shots/` (a production build served by `vite preview` against a local API on a private
database, the recorded feeds of 6-7 Dec 2026 read once and moved to the present, stories formed by Part 4's clusterer, tagged by this job;
NSE's industry file loaded as the classification; an administrator, the desk switch off).

| # | Point | Done | Evidence |
|---|---|---|---|
| 1 | Every story shows how it can reach India: deterministic, transparent, cheap | Yes | Rules only (`world/tag_data.py`, versioned), no AI, no outside request; every match stores what made it; `test_each_kind_of_evidence_is_kept_with_what_matched`, `test_the_rules_version_moves_with_any_rule` |
| 2 | A "How this reaches India" card in the pane and on the story page | Yes (where stories are shown today) | `components/world/ImpactCard.tsx`, under each story of "Stories in the news" on `/world/sources` behind "How this reaches India"; Part 6's pane and story page render `<ImpactCard storyId={story.id} />`; shots `impact-*.png`; vitest "opens the card for one story at a time, asked only when opened" |
| 3 | Matched drivers with "matched because" (terms and entities) | Yes | "Matched because": headline words, names in the reports, GDELT's article themes, the publisher's own topic; vitest "shows each driver, what matched..."; `test_the_route` (keyword and provider lines, the publisher's name not its id) |
| 4 | Channels | Yes | Each driver's channels with their line and mechanism; shots |
| 5 | Sectors with mechanism lines | Yes | Part 9's rule line, why, caveat, strength and listed-company count per NSE sector, industry or basic industry; `test_the_card_without_a_database`, `test_the_route` |
| 6 | Links to sector pages | Yes | Sector Pulse link where the live board has the group (`pulseHref`); vitest checks `/sectors/consumer-durables` |
| 7 | "Companies classified in this sector" | Yes | From company_classification, largest by market value first, at most 8, linked to `/stocks/<symbol>`; `test_the_route` (ZZ592P2, the largest, first); vitest "lists the companies ... behind a button"; shots show the list open |
| 8 | Caveats, as-of | Yes | Two rule caveats plus the reverse note, when the rules read it and their version, the library disclaimer; vitest "always shows the caveats, the as-of and the disclaimer" |
| 9 | "No India link found" when nothing matches | Yes | `state: none` with the reason; `test_the_route` (the cricket story, and a theme-only story under the bar); vitest; shot `impact-no-link-desktop-light.png` |
| 10 | Light job `world-tag` every 10 min | Yes | `jobs/registry.py` (light, interval 10, limit 5, 120 MB, SLA 1 h, LIMIT_POLICY "deadline: ..."), `worker.py refresh-world-tag`, `docs/JOBS.md` row, freshness dataset `world_tags`; `test_the_job_is_declared_bounded_and_light`, `test_jobs*` and `test_worker_commands_static` pass |
| 11 | Driver tags from entity hits, keyword rules, provider concepts and GDELT themes | Yes | Four methods (`impact.METHODS`); `test_each_kind_of_evidence_is_kept_with_what_matched`, `test_the_job_reads_new_and_changed_stories_only` (keyword + provider on one story, a GDELT-theme-only story) |
| 12 | Into `story_drivers` (story, driver, method, matched terms, score) | Yes | Migration 203 (also methods, entities, themes, providers, items, rule and story versions, time); `test_the_job_reads_new_and_changed_stories_only` |
| 13 | `/api/world/stories/{id}/impact` | Yes | `world/impact_api.py`; `test_the_route`, `test_the_route_is_named_in_the_module_docstring` |
| 14 | Impact card component reused by Parts 11, 17 and 18 | Yes | `ImpactCard` takes `storyId` or `impact` (a payload) and a heading level; vitest "says when the rules have not read the story yet" renders from a payload with no request |
| 15 | Free; company lists shown when signed in | Yes | No plan gate; the names only with a session, a visitor gets the count and "Sign in"; `test_the_route` (visitor: no `companyList`; member: present), vitest |
| 16 | No company-level direction words | Yes | Part 9's company notes are not on the card; `test_the_card_without_a_database` and `test_the_route` check none is served; vitest "never shows a company-level direction" |
| 17 | The explanation of why the tag matched is visible | Yes | "Matched because" on every driver; shots |
| 18 | Driver-tag precision ≥ 0.85 | Yes | 188 hand-labelled headlines: tp 142, fp 2, fn 11, **precision 0.986, recall 0.928** (`test_precision_and_recall_on_the_gold_set` asserts both ≥ 0.85). Labelled before the rules were run; about 123 recorded from the feeds of 6-7 Dec 2026, 65 written with the traps. Part 12 will widen it |
| 19 | UI tests | Yes | `impactCard592.test.tsx` 13 tests; `src/components/world` and `src/styles` 501 tests pass |
| 20 | Keyword misfires (palm oil vs crude) fixed by entity disambiguation | Yes | Avoid phrases and names (cmd:palm-oil, edible oils) cancel crude oil's evidence, sure phrases included; `test_crude_palm_oil_is_not_crude_oil`, `test_the_other_misfires_the_plan_names` (gold medal, monsoon session, Pakistan rupee, EU tariffs on Chinese EVs, US CPI), and the job test's palm-oil story |
| 21 | Low recall at first | Measured | 0.928 on the set; the 11 misses are listed in the PR (mostly headlines that name the driver only by implication) |
| 22 | GDELT theme codes added to the tag input | Yes | `world/media.py` `gkg_tags` keeps the drivers' theme counts and places on each GDELT item; `test_gkg_tags_keep_only_the_drivers_themes`, `test_the_report_of_a_stored_item` |
| 23 | Migration 203 only | Yes | `migrations/203_story_drivers.sql`; `tests/test_etf.py -k migration_numbering` passes |
| 24 | Decisions D73-D76 only | Yes | `docs/WORLD.md` D73 (rules), D74 (job), D75 (card), D76 (gate and cache) |
| 25 | Gated like the other desk routes | Yes | 403 `desk_closed` for visitors and members while the switch is off; administrators 200 (`private, no-store`); everyone once on (`private, max-age=60`); 404 for a tip-led, unknown or zero id; `test_the_route` |
| 26 | Describe, never advise: wording on every line | Yes | `test_every_line_of_the_rules_and_the_card_passes_the_wording_check`; `test_the_route` runs `finlit.wording.problems` on every line served; the route logs any slip |
| 27 | 4-view screenshots, each ≤ 200 KB, no sideways scroll, no console errors | Yes | `592-shots/impact-desktop-light.png` (187 KB), `-desktop-dark` (183), `-phone-light` (182), `-phone-dark` (177), plus `impact-no-link-desktop-light.png` (58); the shot script found no sideways scroll, no console error and no text under 12 px in all 8 runs (administrator and visitor); a visitor asks nothing while the desk is closed |

Upgrades beyond the brief (listed separately):

- Each match keeps every method that agreed, the names, themes and publishers, and how many reports matched; the score rises when two kinds
  of evidence or several reports agree.
- The rules carry a version (date and hash): any rule edit reads the open stories again by itself.
- A story the rules have not read yet says so ("Not read yet") instead of "No India link found".
- "Companies classified here" opens behind a button per sector line, so the card stays short; the count shows "8 of 193".
- Strength of each match in words (strong, clear, some match).
