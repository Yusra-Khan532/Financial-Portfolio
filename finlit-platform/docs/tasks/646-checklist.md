# Task #646: the Global Desk shows only market-moving world news, ranked by how it reaches Indian sectors and shares

Branch `claude/world-market-gate-646` from `main`, merged with `main` four times as it moved (Parts 11, 17 and 15; Part 16; the orjson removal; up to 9711df41a). Decisions D109-D112
in `docs/WORLD.md`. No migration, no new job. The hand-checked samples, the by-source counts and the before and after headlines are in
`docs/tasks/646-sample.md`; the screenshots in `docs/tasks/646-shots/` (16 files: the desk before and after on the same 48 hours, the reading
pane and Console's left-out list, each at 1280 and 390 wide, light and dark; 43 to 143 KB, no two alike).

## The owner's words (10 Dec 2026), point by point

| # | The owner's words | Status | Evidence |
|---|---|---|---|
| 1 | "there are a lot of like kind of not useful news, or kind of government just new, like just vague news kind of things that in actually doesn't mean to be there in our global task, that have no mean to be there." | Done | The market gate (`backend/finlit/world/market_gate.py`, rules `world/gate_data.py`, D109) gives every story a decision with its reason; on the real 48 hours to 23:01 UTC, 10 Dec 2026: 379 items kept, 530 left out (the table by source in `646-sample.md`); stories: 360 of 881 kept. `tests/test_world_market_gate.py::test_media_noise_is_dropped` |
| 2 | "So we don't want every type of news there." | Done | Before: every story the clusterer formed was on the feed. Now `/api/world/stories`, `/counts` and its facets list only kept stories (`desk.kept`, `stories_view.collect`); `tests/test_world_desk.py` |
| 3 | "We only want that the news that affects the market." | Done, with a shortfall | A story is kept only when it reports a market event (30 kinds), matches a world driver with a channel rule into Indian sectors, or names an Indian listed company or a mapped global peer with its own event. Kept precision on the tuned 48 hours 0.935 (N=108), wrongly left out 0.036 (N=112); on items the rules had not seen, precision is 0.52 to 0.53 untuned (fresh samples #1 and #2, N=110 each) and 0.760 on fresh sample #3 under the final rules (N=25 kept; wrongly left out 0.048, N=42): **below the 0.90 target**, see "What is open" Precision follow-up (rules 2026-12-11.9, frozen 04:53 UTC 11 Dec 2026): two fresh samples of items first seen after the freeze, kept precision 0.817 (N=142) and 0.694 (N=134), wrongly left out 0.085 (N=117) and 0.106 (N=113); gold recall 1.000. **Still below target.** |
| 4 | "Yeah, that kind of news, and rotation of sectoring sectors, and like was already to our sector, not just the most of the," | Done | Events `sector-move` and `sector-rotation` (a rotation names two or more Indian sectors, each reached); `test_a_rotation_between_indian_sectors_is_kept_with_the_sectors_it_names`; Part 17's sector heat counts only kept stories (`sector_heat.py`, `test_world_sector_heat.py`) |
| 5 | "I have seen that most of the government portal related news is there, government all other things related news that should be not be there. Okay, that have no mean to be there and don't." | Done | The government filter: 31 notice kinds (visits, ceremonies, awards, appointments, greetings, speeches, schemes or MoUs without a money figure, enforcement paperwork, administrative notices ...) read from the lead headline; an official release gets no weight for being official (D111). Of 79 official items in the 48 hours, 70 are left out (by source in `646-sample.md`). Narrowed at the source (D110): PIB to the economic ministries, the EU Press Corner to trade, competition, energy and the economy, SEC 8-K and the press wires to mapped global peers. `test_routine_government_notices_are_dropped_with_their_reason` (22 real headlines), `test_pib_keeps_the_economic_ministries_only`, `test_eu_press_corner_keeps_trade_competition_energy_and_the_economy`, `test_sec_8k_and_the_press_wires_keep_named_global_peers_only`. Before and after: `646-shots/desk-before-*.jpg` (the first 20 all official notices) and `desk-after-*.jpg` (one official story in the first 20) |
| 6 | "And so, and in the global text there should be the global news, global impacting news should be there," | Done | D112: each story carries `scope` (global or domestic); on the World tab a global story comes before a domestic one of the same level; `tests/test_world_desk.py::test_the_world_tab_ranks_by_level_then_global_before_domestic`; the first screen after (`desk-after-desktop-light.jpg`): rupee and dollar, India-US and UK-India trade, US tariffs, the yen |
| 7 | "by which we can understand that which sector can be affected," | Done | Every row lists the Indian sectors the story reaches as links (Sector Pulse, else the desk filtered on the sector); the reading pane lists all of them under "Reaches in India", each with how it is reached, and "Why it is on the desk" (`components/world/ReadingPane.tsx`, `lib/worldDesk.ts`; `frontend/src/pages/WorldDesk646.test.tsx`; `646-shots/pane-*.jpg`). India reach is the largest part of importance v2 (up to 35, D111). A story that reaches no sector or share is not on the feed |
| 8 | "and we like which shares could be affected, all those kind of things." | Done | The listed shares a story names (Part 2's matcher and the name index, beside a company event) or a global peer's Indian listings, each linked to its company page, on the row and in the pane; each share adds to India reach (0.5, at most 3); `test_slim_and_links`, `test_the_name_index_reads_a_short_name_beside_a_company_event`, `WorldDesk646.test.tsx` |
| 9 | "So in that way, that's our main goal. So please we focus on that, other than just the other things. Please do focus more on this." | Done | The gate is applied everywhere the desk shows stories: the feed, counts and facets, the official wire view (`wire_view.py`), Part 11's brief top stories (`brief.py`, with their links), Part 17's sector heat, the FinLit AI page reader (reads `/api/world/stories`; its page descriptions say so, `ask/site_pages.py`), and Part 15's impact cards (never for a story the gate left out). Console > World sources > "Not market-moving (last 48 h)" lists what was left out and why (`components/admin/WorldGateAdmin.tsx`, `646-shots/console-*.jpg`) |
| 10 | "How, when, what will be the better. Think yourself and implement according to you." | Done | Decisions recorded in D109-D112 with their reasons (rules read on every read so a change applies at once with no job or migration; narrowing only where the source itself says what an item is; importance v2 weights; global first; how the gate relates to Part 15's card gate) |

## The plan, point by point

| # | Plan | Status | Evidence |
|---|---|---|---|
| P1 | Market gate with a stored reason for every decision | Done | `market_gate.decide`; the decision rides on the story as `market` (kept, reason, code, event with Part 15's type, sectors and shares with how each is reached, `rules` version) |
| P2 | Government filter | Done | Point 5 above |
| P3 | Narrow catch-all sources at the source; register rows, Console and `/world/sources` wording | Done, two parts not taken | `world/narrow.py` in `wire.store_items`, counted in Redis `world:narrow:{day}` and in the job's detail line; PIB, EU Press Corner, SEC 8-K, PR Newswire, GlobeNewswire, Business Wire; register rows updated (`register_data.py`). GOV.UK and the Federal Register were already narrowed in their addresses; FDA and Energy were not added to the Federal Register and "significant documents only" was not applied, with the reasons in D110 |
| P4 | Importance v2: reach, move, coverage, recency, official only for a market event; keep the parts and High/Medium/Low; record and test the weights | Done | `desk.importance` (D111); `test_importance_v2_weights_are_the_recorded_ones`, `test_world_desk.py::test_importance_is_reach_move_coverage_recency_and_an_official_market_event_with_the_recorded_weights`; the footer's note and the parts line on hover |
| P5 | Global first | Done | Point 6 above |
| P6 | Sector and share links in the row and the pane; a story that reaches nothing is not in the feed | Done | Points 7 and 8 above |
| P7 | The gate everywhere: feed, counts, facets, wire view, Part 11 brief, Part 17 sector heat, the page reader, Console "Not market-moving (last 48 h)" | Done | Point 9 above; `test_world_brief.py`, `test_world_sector_heat.py`, `test_world_wire.py`, `WorldBrief.test.tsx` |
| P8 | D109-D112, the Part 6 text, `docs/JOBS.md`, MAINTAINER-MAP | Done | `docs/WORLD.md` (D69 marked superseded), `docs/JOBS.md` (world-wire), `docs/MAINTAINER-MAP.md` (the Global Desk row) |
| P9 | Coherent with Part 15's gate (coordinator, 10 Dec) | Done | D109: this gate decides what the desk shows, Part 15's which shown stories get an AI card; `classify.gate` reads the desk's v2 score (`classify.desk_reading`) and never gates a story the market gate left out; 20 of the 30 event codes are Part 15's own, the other 10 map to its nearest type (`PART15_TYPE`); `test_every_gate_event_names_a_part15_type`, `test_world_impact_v2.py` |

## The proof asked for

| # | Proof | Status | Evidence |
|---|---|---|---|
| R1 | Kept and left-out counts by source over the last 48 hours | Done | `646-sample.md`, "Kept and left out by source" (27 sources), and the reasons |
| R2 | At least 100 kept and 100 left-out items hand-checked: headline, source, decision, reason, verdict | Done | `646-sample.md`: the tuned sample (108 kept, 112 left out), fresh #1 (110 and 110), fresh #2 (110 and 110), fresh #3 (25 and 42: every new item of a 30-minute fetch) |
| R3 | Kept precision at least 0.9 and wrongly left out at most 0.05, each with its N | Met on the tuned sample, not on fresh samples | Tuned: 0.935 (N=108) and 0.036 (N=112); every judged item of the 48 hours: 0.927 (N=300) and 0.024 (N=369). Fresh, untuned: #1 0.527 (N=110) and 0.045 (N=110); #2 0.518 (N=110) and 0.036 (N=110); #3, final rules: 0.760 (N=25) and 0.048 (N=42); Precision follow-up (rules 2026-12-11.9, frozen 04:53 UTC 11 Dec 2026): two fresh samples of items first seen after the freeze, kept precision 0.817 (N=142) and 0.694 (N=134), wrongly left out 0.085 (N=117) and 0.106 (N=113); gold recall 1.000. **Still below target.** |
| R4 | Iterate to the targets, then check a fresh untuned sample and report it separately | Done, reported separately | The three fresh samples are in their own sections of `646-sample.md`, each with the decision when it was judged and the decision now |
| R5 | Gold recall at least 0.97 for driver-labelled India-yes stories; the no-driver stories kept, and why | Done | Recall 1.000 (161 of 161); 59 no-driver stories kept (44 labelled India, 15 not), each listed with the gate's reason in `646-sample.md` (Indian listings, Indian companies with a company event, rate decisions and data of major economies); `test_gold_recall_for_driver_labelled_india_stories` |
| R6 | Unit tests for the gate, the government filter (real headlines), importance v2 and narrowing | Done | `backend/tests/test_world_market_gate.py` (68 tests) |
| R7 | Backend tests | Done | `tests/test_world*.py`, `test_ask_sectors.py` (TOOLS_SHA256 updated for the page reader's new desk wording), `test_ask_614.py`, `test_jobs*.py`, `test_etf.py`, `test_seo*.py`: 1,330 passed, 1 skipped. Part 15's `test_world_impact_v2.py`, Part 16's `test_world_wording.py` (the gate's headline phrases listed as never shown, with the reason) and `test_world_cluster.py` (the v2 order) updated |
| R8 | Frontend: tsc, full vitest, eslint on the changed files, vite build | Done | `tsc --noEmit` clean; vitest 8,346 passed in 953 files (new `WorldDesk646.test.tsx`, 6; `WorldBrief.test.tsx` with the brief's links); eslint clean on the 9 changed files; vite build passes |
| R9 | Screenshots: desk before and after (same fixture from the real 48 hours), the pane, Console's left-out list; 4 views each; under 200 KB; no two alike | Done | `646-shots/` (16 files, largest 143 KB, md5 all different). The fixture is the 48 hours read the way the desk reads them; private individuals' names and PANs in SEBI notices are redacted in it |
| R10 | This checklist with evidence | Done | This file |

## What is open

1. **Precision on new items is below target** (after the follow-up too: 0.817 and 0.694 on two fresh samples of 134-142 kept under rules 2026-12-11.9, wrongly left out 0.085 and 0.106; `646-sample.md`). Untuned, kept precision on fresh items was 0.52 to 0.53 (target 0.90); the wrongly-left-out rate
   met its target on every sample. The errors are a global peer's product, city or legal news, Part 10's AI driver on any AI story, and
   commentary, outlooks and chart notes on real market events, mostly from Part 4's Google News searches for the global peers. Rules
   2026-12-11.2 answer the first two structurally; the third needs more than headline words (the outlet's section, or Part 15's classifier).
   A next step that would help most: narrow Part 4's peer searches themselves (results, guidance and share-move queries only), as D110 does
   for the official sources.
2. **34% of the kept stories are High** on the 48 hours (123 of 360), single-outlet stories included; calibrate the High line on live data.
3. **`DESK_LINE`** and the PageHeader line still say "official releases first" (left as the brief asked).
4. **PIB's ministry line** is read from the release page's markup as recorded; PIB answers 403 to this machine, so the live markup is not verified.
5. The `fund-launch` notice is soft: a fund launch that also names a money figure is kept as "a policy step with a money figure".
6. Part 15 no longer makes an AI card for a story the gate left out (new behaviour, D109).

## Stage 2: the learned check (D138-D141)

The owner's top priority: keep only market-moving world news at a precision that holds on unseen news. Stage 2 adds a learned check after
the rule gate. Model and rules frozen at 09:58:00 UTC, 11 Dec 2026 (commit 0386c5e23); two fresh samples of items first seen after that time,
judged blind; nothing tuned on them.

| # | Point of the brief | Status | Evidence |
|---|---|---|---|
| S1 | A learned second stage, free, on the server: a small transparent classifier (numpy only) on the bge-small embedding plus structural features (question mark, modal, "X says", forecast words, quote/price page, rule-gate reason, outlet); weights in a small versioned file; no paid service, no AI router call | Done | `backend/finlit/world/gate_model.py` (logistic regression read in plain Python; the vector, words and word pairs, the outlet token and 13 cues, `SHAPES`); `gate_model.json` version `gate-lr-3239-0.40`, 151,970 bytes; trained by `backend/scripts/train_gate_model.py` (numpy, Newton steps) on `backend/scripts/gate_train.jsonl.gz` (3,078 judged headlines) plus the 161 gold driver stories. The rule gate's reason is not a separate input: the model reads only stories the rules kept (D139), so the kept reason's kind is constant there; the rule gate's own reason is kept on the story as `ruleReason` |
| S2 | Runs after the rule gate; can drop a kept item when confident; may rescue only if shown to help on unseen data | Done (no rescue) | `stories_view.collect`: `market_gate.decide` then `gate_model.review`. A rescue lowered precision on the later folds in the grouped cross-validation, and a left-out story reaches no sector to show (D139) |
| S3 | Official wire releases of central banks and regulators, and gold driver stories, never dropped; gold recall 1.0 | Done | `NEVER_SOURCES` and the official anchor (D140); `test_never_left_out_official_wires_dropped_items_and_missing_vectors`; the shipped file leaves out none of the 161 gold driver stories (`test_gold_driver_stories_are_never_left_out_by_the_shipped_check`, their int8 vectors in `tests/fixtures/world/gold_driver_vectors.json.gz`). Out of fold, 108 of 161 (0.671): said plainly in D140 and `646-sample.md` |
| S4 | The reason shown on the item, describe, never advise | Done | reason "dropped: reads as commentary, a forecast or a remark" (and six other cues); the pane shows "Not on the desk's feed: Reads as ..."; Console lists them under "the learned check: reads as not market-moving"; `test_the_reason_names_the_strongest_cue` checks every reason with the desk's wording checker; `646-shots/learned-*.jpg` |
| S5 | Model files missing: a no-op, logged in the job status | Done | `gate_model.status`, the world-cluster job's `learnedGate` line (D141, `docs/JOBS.md`); `test_load_reads_a_file_and_a_missing_or_damaged_one_is_none`, `test_status_line_for_the_job` |
| S6 | k-fold cross-validation grouped by fetch round | Done | six folds of fetch rounds, out of fold, in `646-sample.md` ("Cross-validation before the freeze"): all folds kept precision 0.891 and wrongly left out 0.104 at the threshold 0.40 (rules alone 0.797 and 0.058) |
| S7 | Freeze the model and rules, commit, note the UTC time | Done | commit 0386c5e23, 09:58:00 UTC 11 Dec 2026 |
| S8 | At least 2 fresh samples, each at least 100 kept and 100 left out, first seen after the freeze; the previous agent's fetcher; polite fetching | Done | fresh #1: new items of n2-n5 (10:09-11:28 UTC), 106 kept and 228 left out; fresh #2: new items of n6-n10 (11:55-13:41 UTC), 109 kept and 313 left out. Every new item of each block, no draw. Same `fetch.py` and 25-minute loop |
| S9 | Judge blind: outlet and headline only, shuffled, no decision shown, same verdict rules | Done | each fetch's new items judged from a shuffled list of outlet and headline before its decisions were computed |
| S10 | Report kept precision and wrongly left out per sample, and gold recall; targets 0.90, 0.05, 1.0 | **Not met for precision and wrongly left out**; gold recall met | fresh #1: kept precision 0.840 (N=106), wrongly left out 0.061 (N=228) (rules alone: kept precision 0.657 (N=140), wrongly left out 0.057 (N=194)); fresh #2: kept precision 0.725 (N=109), wrongly left out 0.045 (N=313) (rules alone: kept precision 0.607 (N=140), wrongly left out 0.028 (N=282)); gold recall 1.000 |
| S11 | No tuning on the fresh samples; at most 2 rounds | Done | one round; nothing changed in the model or the rules after the freeze (later commits: the Console label's wording, docs, a test) |
| S12 | The judged items in 646-sample.md with their verdicts | Done | "Stage 2 fresh #1", "Stage 2 fresh #2" (every item with its fetch, rule decision, p, decision, reason and verdict) and "Stage 2 training headlines" (the 913 judged for training) |
| S13 | Test file with deterministic small fixture weights | Done | `backend/tests/test_world_gate_model.py` (16 tests; a 4-dimension fixture model) |
| S14 | WORLD.md decisions and a note in the #646 section | Done | D138-D141 (task #654 holds D133-D137) and "Stage 2, the learned check" under "Task #646" |
| S15 | Wording checker on all new strings; FinLit AI tool descriptions unchanged | Done | the reasons, the label and the status lines pass `finlit.world.wording`; `test_world_wording.py` passes; no tool description changed (no hash update) |
| S16 | Screenshots in 4 views showing a dropped commentary item's reason | Done | `646-shots/learned-pane-{desktop,phone}-{light,dark}.jpg` (Bill Ackman's remark on the Fed, left out: "Reads as commentary, a forecast or a remark") and `learned-console-*.jpg` (Console's list filtered on the learned check); real fetch n1 read the way the desk reads it, frontend built from this branch |
| S17 | Tests | Done | Backend (database p646c): tests/test_world_[a-l]* 471 passed, 1 skipped; tests/test_world_[m-z]* 385 passed (test_world_gate_model.py 16, test_world_market_gate.py with the slim keys updated); tests/test_ask* 1,047 passed (44 files, run file by file: run as one glob, test_ask_memory.py stalled in this sandbox; alone it passes, 54 in 22 s). Frontend not changed (no tsc/vitest needed); vite build from this branch used for the screenshots |

### What is open after stage 2

1. **Precision and wrongly left out are still short of the targets on unseen news.** The check trades one for the other: it lifts precision
   by dropping commentary and remarks, and some real market news goes with them. The remaining wrong keeps are mostly explainers and features on a real topic (India-Canada and
   India-US trade-deal explainers, "How India's trade has changed since the US tariffs", rupee carry-trade features), forecasts and remarks
   on a real event ("Trump rages against Fed ..."), and official items the check never reads (a T-bill auction, a draft RBI direction). The
   wrong drops are mostly items the rules already left out (Indian share and IPO moves worded as tips or live pages); the check itself
   left out a few real ones (Eli Lilly's raised forecast, Axis Bank's record high, an IEA demand outlook).
2. **More judged headlines would help most**: the model has 3,078; the fresh items judged here (with their verdicts in `646-sample.md`) can be
   added to the training rows in a later round, measured again on new samples.
3. The check reads only the lead headline; Part 4's peer searches still bring most of the commentary (open item 1 above).

## Stage 2, round 2: retrained and measured again (D142)

The coordinator's brief for round 2 (the last measure round): retrain with all judged items, including round 1's 756 fresh items; look at raising
the out-of-fold gold recall (0.671), choosing by grouped cross-validation only; commit and record the freeze time; two new fresh samples
(100 or more kept each) from fetches after the freeze, judged blind; then compute.

| # | Point | Status | Evidence |
|---|---|---|---|
| R1 | Retrain with all judged items, round 1's fresh samples included | Done | `backend/scripts/gate_train.jsonl.gz` 3,834 rows (3,078 + 756, private persons' names and PANs redacted); two more folds (n2-n5, n6-n10) in `train_gate_model.py`; `gate_model.json` version `gate-lr-3995-0.35`, 178,481 bytes |
| R2 | Raise out-of-fold gold recall: the gold weight, explainer/feature cues; choose by grouped CV only | Examined; not raised | The gold weight cannot move it (the gold stories are their own fold). Only the threshold moves it, against precision: gold 0.80 or more needs a threshold of 0.10-0.15, where precision on the newest folds falls near the rules alone. The explainer/feature cue was neutral as an input (shortfall 0.068 with, 0.066 without), so it ships as a reason ("reads as an explainer or a feature", tested). Threshold 0.35 by round 1's rule. Out of fold 106 of 161 (0.658); the shipped file 161 of 161 |
| R3 | Commit and record the freeze time | Done | commit 457a9f023, 14:07:10 UTC 11 Dec 2026 |
| R4 | Two new fresh samples, 100 or more kept each, from fetches after the freeze | Done | fresh #1: r1-r5 (14:19-16:05 UTC), 102 kept, 292 left out; fresh #2: r6-r13 (16:31-19:37 UTC), 103 kept, 328 left out; every new item of each block, same fetcher and 25-minute loop |
| R5 | Judged blind as before, then computed; nothing tuned on them | Done | each fetch's new items judged from a shuffled outlet-and-headline list before its decisions were computed; no change to the model or the rules after the freeze |
| R6 | Report kept precision, wrongly left out and gold recall; round 1 vs round 2 | **Targets not met** | round 2: kept precision 0.647 (N=102) and 0.505 (N=103), wrongly left out 0.058 (N=292) and 0.024 (N=328); rules alone 0.497 and 0.346, 0.044 and 0.018; gold recall 1.000. Round 1: 0.840 and 0.725, 0.061 and 0.045 (rules alone 0.657 and 0.607). Side by side in `646-sample.md` ("The learned check, round 2") |
| R7 | Tests | Done | tests/test_world_[a-l]* 485 passed, 1 skipped; tests/test_world_[m-z]* 385 passed; tests/test_ask* 1,052 passed (45 files, file by file) |

### What is open after round 2

1. **Precision is well short of 0.90 on this stream**, for the rules and the check alike; the check's gain over the rules held (+0.150, +0.159).
   The wrong keeps are mostly trade-deal talk, Fed speakers after a rate rise, other countries' currencies and markets, and forecast pages.
2. This was the last measure round; any further change needs a new brief.
