# Task #587: Global Desk Part 4, the media lane, the advice filter and story clustering

Task words, verbatim (the build brief for task #587, 7 Dec 2026):

> Your part's spec: "#### Part 4 — Media coverage lane, advice filter and story clustering (M)" in main_report.md (line 538), and every Part 4
> line in zero_budget_report.md (line 548 and grep "Part 4", "clustering", "tip filter"). The zero-budget version wins where they differ (GDELT GKG
> English and translingual, publisher RSS, Google News RSS with search terms (WORLD.md D16) instead of paid feeds; FinLit's own clustering:
> MinHash/SimHash, then entity agreement, then a small embedding cosine within 48-72 hours, anchored on the official item). Any embedding or
> language model goes through Part 23's ai/router.py or runs cheaply on the server; work too heavy for the 2 GB server goes through Part 24's
> world/offload. Also port the US-edition part of lab-global-mood if it helps.
>
> Must haves: the media lane fills news_items (kind media) beside the wire; the tip/advice filter keeps tip headlines (targets, buy/sell calls,
> multibagger, "stocks to buy") off the desk using finlit.wording.problems plus a tip-pattern list, recorded with the reason, never deleted
> silently; URL canonicalisation and de-duplication; a machine-translation label; clustering fills news_stories (lead item, members, sources
> count, first and last seen, anchored on an official item when one exists); a job (or jobs) declared in jobs/registry.py with SLA, memory
> weight, limit and LIMIT_POLICY note plus JOBS.md rows; a route for stories behind the world_desk switch like Part 3's /api/world/wire (admins
> always; 404 or desk_closed for others); any new page or route must be classified in backend/finlit/seo.py (PRIVATE while the desk is closed)
> or tests/test_seo.py fails; any new chart component must be on the list in frontend/src/components/ChartZoomCoverage.test.tsx. Display:
> headline, FinLit's own summary (labelled AI-assisted where the router wrote it), link and source name; never the publisher's full text.
>
> Your numbers: migration 193 ONLY. Decisions D53-D56 ONLY. Branch: claude/world-part-4 from the latest origin/main. Every outbound request
> names itself with the shared FinLit User-Agent (product/version form); never send a browser's User-Agent.
>
> (Coordinator, during the work:) Part 5 (#1318) is now merged into main (313c1e1ae). Merge origin/main into your branch and take GKG rows from
> world/gdelt.py (the shared streamed reader) instead of downloading GDELT files again.

Rows 1-16 are the brief; rows 17-24 the plan's Part 4 lines (main_report.md "#### Part 4" and zero_budget_report.md line 548; zero wins where
they differ). Backend tests: `backend/tests/test_world_media.py` (53) and `backend/tests/test_world_cluster.py` (14), named `test_...` below;
recorded answers in `backend/tests/fixtures/world/` (the ten publisher feeds, Google News India and US, Currents; recorded on 7 Dec 2026 and
trimmed). Frontend: `frontend/src/components/world/storiesLatest587.test.tsx` (vitest, 4). Shots: `docs/tasks/587-shots/` (a production build of
this branch served by `vite preview` against a local API on 8587, DB `finlit_shots_587`, Redis db 10; the wire and the media lane read once from
the recorded answers, stories formed with the headline model; the top story carries a sample summary so both line styles show).

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | "the media lane fills news_items (kind media) beside the wire" | Done | Migration 193 adds the kind `media` with `outlet`, `outlet_domain`, `translated`, `title_norm`; `world/media.py` `store_media`; the wire's route keeps them off (`wire_view.py`); test_the_job_reads_every_media_source_at_its_own_pace (431 media items from the recorded feeds) |
| 2 | "the tip/advice filter keeps tip headlines (targets, buy/sell calls, multibagger, "stocks to buy") off the desk using finlit.wording.problems plus a tip-pattern list" | Done | `world/advice.py` (D54): Part 0's tip list, the desk's pattern list, then `wording.problems`; test_tip_and_brokerage_call_headlines_are_held_back_with_their_reason (the corpus, each with its rule), test_news_headlines_are_not_mistaken_for_calls, test_the_recorded_feeds_hold_back_a_few_and_keep_the_rest (under 10% of the publisher feeds' headlines; the seeded run held back 24 and kept 431) |
| 3 | "recorded with the reason, never deleted silently" | Done | Stored with `tip_flag`, `tip_reason` and `extra.tip_rule`; counted on the story ("1 tip or brokerage-call headline held back under FinLit's no-advice rule"); prune never keys on the flag; test_one_article_is_one_row_old_items_are_left_and_tips_are_kept_but_flagged, test_the_stories_view_shows_headline_link_outlet_and_never_a_tip |
| 4 | "URL canonicalisation and de-duplication" | Done | `media.canonical` (https, www./m./amp. dropped, AMP page to article, fragment and tracking parameters dropped, query sorted, no trailing slash) is the dedup key; the same headline from the same outlet within 72 h is one row; test_canonical_addresses_one_article_however_it_was_linked, test_one_article_is_one_row_... |
| 5 | "a machine-translation label" | Done | GDELT translingual items are marked `translated`; the item and the page say "In Hindi, found through GDELT's machine translation"; test_language_and_the_machine_translation_label, test_gdelt_rows_reach_the_lane_..., vitest "lists the reports on request, the machine-translated one labelled" |
| 6 | "clustering fills news_stories (lead item, members, sources count, first and last seen, anchored on an official item when one exists)" | Done | `world/cluster.py` (D55) writes `lead_item_id`, members (`news_items.story_id`, `cluster_how`, `cluster_score`), `coverage`, `outlets`, `first_seen`, `last_seen`, `anchor_item_id`, `official`, `entities`, `languages`, `hidden_tips`; test_six_reports_of_one_event_are_one_story_anchored_on_the_official_item |
| 7 | "a job (or jobs) declared in jobs/registry.py with SLA, memory weight, limit and LIMIT_POLICY note" | Done | `world-news` (priority 24, 120 MB, limit 8 min, every 10 min, SLA 1 h) and `world-cluster` (priority 26, 250 MB, limit 9 min, every 10 min, SLA 1 h), each with its LIMIT_POLICY "deadline" note; worker commands `refresh-world-news` and `refresh-world-cluster`; test_the_world_news_and_world_cluster_jobs, tests/test_jobs*.py, test_worker_commands_static |
| 8 | "plus JOBS.md rows" | Done | Two rows after world-wire; the world-gdelt row names the hand-off |
| 9 | "a route for stories behind the world_desk switch like Part 3's /api/world/wire (admins always; 404 or desk_closed for others)" | Done | `GET /api/world/stories` and `/api/world/stories/{id}` (`world/stories_view.py`, D56): 404 for a visitor while the switch is off, open to admins always and to everyone once on; test_the_stories_route_behind_the_desk_switch; the shots' visitor runs made 0 requests to `/api/world/stories` |
| 10 | "any new page or route must be classified in backend/finlit/seo.py (PRIVATE while the desk is closed)" | Done (nothing to add) | No new page: the section sits on `/world/sources`, already classified; `seo.py` classifies pages, not `/api/*` routes; tests/test_seo*.py pass |
| 11 | "any new chart component must be on the list in ChartZoomCoverage.test.tsx" | Done (none added) | No chart in this part |
| 12 | "Display: headline, FinLit's own summary (labelled AI-assisted where the router wrote it), link and source name" | Done | Each story: the lead headline linked to its publisher (new tab, noopener), the outlet, "N outlets · first reported HH:MM IST", the official mark, the summary with "AI-assisted · not reviewed" only where the router gave one, otherwise the facts line; vitest; shots |
| 13 | "never the publisher's full text" | Done | Only headline, address, time and outlet are stored; no body is read; the router is given headlines and outlet names only; test_a_story_summary_only_from_the_router_and_only_when_it_passes |
| 14 | "Any embedding or language model goes through Part 23's ai/router.py or runs cheaply on the server" | Done | Summaries through `ai.router.card` (story id `story:<id>`, one answer per version); headline vectors from a small int8 ONNX encoder on the server (`world/embed.py`, one thread, about 120 MB), built at image build by `scripts/export_embed_model.py` and optional (the job says when it is missing); test_the_model_is_optional, test_the_image_builds_the_model_and_ships_without_it_when_the_export_fails |
| 15 | "take GKG rows from world/gdelt.py (the shared streamed reader) instead of downloading GDELT files again" | Done | `coverage.py` hands each counted file's rows to `media.GkgPicker`, then `media.store_gkg`; test_gdelt_rows_reach_the_lane_from_world_gdelt_without_a_second_download (each file asked once; a second run adds nothing) |
| 16 | "Every outbound request names itself with the shared FinLit User-Agent; never send a browser's User-Agent" | Done | `Http` now always sends `FinLit/1.0 (+https://finlitventures.com; Global Desk)`, also on streamed downloads; test_google_news_is_asked_once_per_search_with_finlits_user_agent |
| 17 | main_report: "Light job `world-news` every 10–15 min" | Done | Every 10 minutes (row 7) |
| 18 | main_report: "clustering within 48 h requiring title similarity plus a shared entity ..., with the official item as anchor" | Done | Join within 48 h of a story's last item and 72 h of its first; entity agreement plus title similarity; official anchor (D55); row 6 |
| 19 | main_report proof: "the six BASF–Aether headlines become one story; the Syrma "Buy …; target of Rs 2100" headlines are flagged and hidden" | Done | test_six_reports_of_one_event_are_one_story_anchored_on_the_official_item; the Syrma line in the tip corpus ("tip-list") |
| 20 | main_report risk: "Over-merging distinct events (Apple's merged alerts) is mitigated by requiring entity agreement" | Done | The company guard (two items naming companies with none in common never join), the calendar-day guard, broad names at half weight; test_the_guard_two_companies_never_one_story_however_alike_the_words, test_a_dated_daily_column_is_a_new_story_each_day_and_broad_names_count_half |
| 21 | zero: "GDELT's English and translingual GKG ..., filtered by economic themes, India and watch-list locations, and a domain allow-list. Publisher RSS, Google News RSS and Currents sit beside it" | Done | GKG rows kept only from the 389-outlet list, naming a company, central bank, body, commodity, index or currency or a driver (drivers come from Part 5's theme and phrase links); at most 60 + 30 a file; ten publisher feeds, 16 Google News searches (India and US editions), Currents with `CURRENTS_API_KEY`; test_the_picker_keeps_known_outlets_named_things_and_its_cap |
| 22 | zero: "MinHash, then entity agreement, then bge-small cosine ≥ 0.85 within 48–72 hours, anchored on the official item" | Done, thresholds tuned | MinHash 8x4 blocking, SimHash near-duplicates, entity agreement, then cosine alone at 0.88 (stricter than the plan's 0.85, so a headline with no shared name joins only when nearly the same; set on the recorded feeds); with shared entities the cosine bar is 0.80 / 0.82 (D55); test_the_embedding_step_joins_what_words_miss_..., test_the_real_model_puts_one_event_above_unrelated_headlines |
| 23 | zero: "Language ID: fastText" | Done another way | The language comes from the source (feeds and GDELT name it) and else from the headline's script (`media.detect_language`); a fastText model would add a dependency and memory for headlines whose language is already given. test_language_and_the_machine_translation_label |
| 24 | zero: "Pipeline: tip filter, URL canonicalisation and machine-translation label. Display: headline, own summary, link and source name" | Done | Rows 2-5 and 12 |

## Shots (`docs/tasks/587-shots/`, desktop 1280 and phone 390, light and dark; 125-131 KB each)

- `stories-*`: "Stories in the news" as an administrator with the switch off ("Administrators only"): six stories, the top one (8 outlets) with
  its sample summary and label and its 9 reports opened; the others with the facts line; two official releases with the "Official release" mark.
- The visitor runs (same 4 views) found no section and made no request to `/api/world/stories`.

No sideways scroll, no console errors and no text under 12px in any of the 8 runs.

## Upgrades (beyond the brief)

1. **Outlets counted by their own domain**: The Economic Times and The Times of India are two outlets, not one `indiatimes.com`.
2. **A daily column is never one story**: "Gold rate on 4 December" and "... 6 December" stay apart (the calendar-day guard).
3. **Broad names count half**: gold, the Sensex and the rupee appear in every market report, so they do not glue unrelated stories together.
4. **Tips joined but never shown**: a tip naming the story's company joins it so its held-back count is honest.
5. **Console > World sources' "Check now"** on a media group reads that group at once.
6. **Freshness datasets** `world_news` and `world_stories` (1 hour, 3 hours late) on `/api/jobs/status`.
7. **The Trading Lab's mood reader** names itself in the same product/version form (`lab/mood.py`).
8. **The tip list no longer reads "reduce" or "add" as a call** unless "to/at/with/as" comes before it ("upgraded missiles could reduce US bases"
   is news).

## Open

- Currents is read only once `CURRENTS_API_KEY` is set (optional owner step).
- The lab-global-mood US-edition port: not done. The desk now reads Google News's US edition for itself (16 searches); the Lab's mood page is a
  separate feature with its own sentiment scoring and is left for its own task.
- Tone per story (GDELT's tone is kept on each GDELT item) waits for Parts 6 and 10.
- The publisher feeds' live shapes were read from recorded copies; the first live runs show in Console > World sources.
