# Task #578: Global Desk Part 3, the official wire and the news core tables

Task words, verbatim (the build brief for task #578, 7 Dec 2026):

> Build Global Desk Part 3 (workspace task #578): the official wire and the news core tables.
>
> Your part: "#### Part 3 — Official wire and the news core tables" (line ~522) in main_report.md, and Part 3 in zero.md. In short: the news core
> tables. These are items (one row per item: source_id, headline, url, published time, kind, language, a hash for de-duplication) and their links to
> Part 2's entities (through `matcher.link_and_log`). The official wire: every active official source in the register (the RBI, SEBI, PIB, NSE/BSE,
> the Fed, US trade and sanctions, the SEC, EIA, the ECB/EU, the BoE/UK, the BoJ, the PBoC, the WTO/IMF), read through the Part 22 adapters into
> those tables. A job that keeps it current, at the pace each source allows; respect the per-host caps. A public read route under /api/world/* that
> is cached in Redis. It shows the headline, a link to the source, the source's name and the time, plus FinLit's own one-line summary only where
> Part 23's router gives one; otherwise the facts-only line. A minimal, clear view to prove it. Either a 'Latest from official sources' list on the
> Global Desk sources page or a small page, behind the `world_desk` switch for non-admins, as WORLD.md says. Keep it small; Part 6 builds the real
> desk. Migration number: 186. Decision numbers: D33–D36.

Rows 1-14 are the brief; rows 15-27 the plan's Part 3 lines (main_report.md "#### Part 3" and zero.md's Part 3 row; zero wins where they differ).
Backend tests: `backend/tests/test_world_wire.py` (named `test_...` below), recorded answers in `backend/tests/fixtures/world/` (fetched on 7 Dec 2026
and trimmed). Frontend: `frontend/src/components/world/wireLatest578.test.tsx` (vitest). Shots: `docs/tasks/578-shots/` (a local build of this branch
with API 8578, DB `finlit_test_578`, Redis db 14; the wire read once from the recorded answers; one item carries a sample summary so both lines show).

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | "items (one row per item: source_id, headline, url, published time, kind, language, a hash for de-duplication)" | Done | `news_items` in migration 189: `source_id` (references `world_sources`), `title`, `url` (http/https only), `published_at` with `time_precision`, `kind`, `language`, `dedup_hash` (unique, 64 hex characters); test_an_rbi_burst_read_twice_gives_each_release_once |
| 2 | "their links to Part 2's entities (through `matcher.link_and_log`)" | Done | `news_item_entities` (item, entity, method, confidence); `wire.link_pending` calls `matcher.link_and_log` per item and adds the publisher's own entity (`cb:rbi`, `body:sebi`, `cb:fed` …) where it exists; test_the_job_reads_every_official_source_at_its_own_pace checks the links |
| 3 | "every active official source in the register (the RBI, SEBI, PIB, NSE/BSE, the Fed, US trade and sanctions, the SEC, EIA, the ECB/EU, the BoE/UK, the BoJ, the PBoC, the WTO/IMF)" | Done, two waiting | 20 sources in use: rbi-press, sebi-rss, pib-rss, nse-announcements, nse-circulars (new), bse-notices, fed-press, fedreg-public-inspection, fedreg-documents, ustr-press, ofac-recent, sec-8k, eia-today-in-energy, ecb-press, eu-presscorner, boe-news, govuk-news, boj-whatsnew, wto-news, prnewswire; test_every_official_source_of_the_brief_is_in_use_with_an_adapter. Waiting: `imf-news` (the IMF answers 403 to the server; the relay carries only exchange hosts) and `pboc-news` (its robots.txt turns every reader but one search engine away; D34). Both stay planned with the reason in the register |
| 4 | "read through the Part 22 adapters into those tables" | Done | New adapters in `world/adapters/official.py` (Federal Register, SEC 8-K, NSE, BSE, PIB, OFAC, PBoC) beside Part 22's `FeedAdapter`; every read through `Http` (per-host gap, per-run cap, ETag/Last-Modified, the relay); test_every_recorded_feed_reads_with_its_source and one test per adapter |
| 5 | "A job that keeps it current, at the pace each source allows" | Done | Job `world-wire` every 5 minutes; each source read when its register refresh has passed (never under 5 minutes; 15 minutes or more 00:00-06:00 IST); test_the_pace_each_source_allows_and_the_night; test_the_job_reads_every_official_source_at_its_own_pace (+2 min: nothing read; +5 min: the 9 five-minute sources only) |
| 6 | "respect the per-host caps" | Done | One request at a time per host with a 1 s gap, at most 20 to a host a run (Part 22's `Http`); PIB release pages at most 8 a run; test_the_job_reads_every_official_source_at_its_own_pace (per-host gap and count asserted) |
| 7 | "A public read route under /api/world/* that is cached in Redis" | Done | `GET /api/world/wire` (`world/wire_view.py`); Redis key `world:wire:v1:<generation>:<filters>` for 60 s; the job moves the generation on when it stores items; test_the_public_route_behind_the_desk_switch (cache key asserted) |
| 8 | "It shows the headline, a link to the source, the source's name and the time" | Done | Each item: `title`, `url`, `source.name` and `source.credit`, `when` ("7 Dec 2026, 07:07 IST", or the date alone for a date-only item), `kindLabel`, linked names; test_facts_line_and_times; shots |
| 9 | "plus FinLit's own one-line summary only where Part 23's router gives one" | Done | `wire.summarise` asks `ai.router.card` (task "card", story id `wire:<id>`, schema one line, candidates from the item's links); kept only when the router returns an AI result that passes its checks and FinLit's word check, with its label; test_a_summary_only_where_the_router_gives_one (an advice line is refused and the facts line stays) |
| 10 | "otherwise the facts-only line" | Done | `facts_line`: "Official release from <source>. Names: …"; vitest and shots show both |
| 11 | "A minimal, clear view to prove it … 'Latest from official sources' list on the Global Desk sources page" | Done | `components/world/WireLatest.tsx` on `/world/sources`, the newest 8 items; `wire-*.png` |
| 12 | "behind the `world_desk` switch for non-admins, as WORLD.md says" | Done | The section renders only when `/api/world/status` says the desk is open to the reader; administrators see it marked "Administrators only" while the switch is off; the route answers 404 to anyone else. vitest (visitor: nothing, no request to the wire); the shots' visitor runs: section absent, 0 requests to `/api/world/wire` in all 4 views; test_the_public_route_behind_the_desk_switch (404 for a visitor, open to everyone with the switch on) |
| 13 | "Keep it small; Part 6 builds the real desk" | Done | One section, no filters on the page (the route has them for Part 6) |
| 14 | "Migration number: 186. Decision numbers: D33–D36" | Done, number changed | 186 was already used on main (task #564, `186_*`) when this branch was cut, so the tables are in **189** (187 and 188 are held by the parts in flight); `tests/test_etf.py -k migration_numbering` passes after merging main. Decisions D33-D36 in WORLD.md |
| 15 | Plan: "Tables `news_items` (canonical URL with unique hash, title, title SimHash, `published_at` timestamptz, fetched_at, language, country, region, kind, display_class, tip_flag, sentiment, story_id)" | Done | All columns present; canonical address (`wire.canonical`: tracking parameters and fragment removed); `title_simhash` (test_simhash_near_titles_are_close) |
| 16 | Plan: "`news_stories` (first/last seen, lead item, official anchor, region, importance, coverage count, status)" | Done | Table in migration 189 (Part 4 fills it) |
| 17 | Plan: "`news_item_entities` (item, entity, method, confidence)" | Done | Row 2 |
| 18 | Plan: "Light job `world-wire` every 5 min 06:00–24:00 IST and 15 min otherwise" | Done | Row 5; `jobs/registry.py` (priority 23, 150 MB, limit 8 min, SLA 1 h, LIMIT_POLICY note), worker `refresh-world-wire`, JOBS.md row; test_the_world_wire_job |
| 19 | Plan: "using ETag/If-Modified-Since and robots.txt" | Done | Conditional requests from Part 22's `Http`; robots.txt in `world/adapters/robots.py` for sources read as pages (D34); test_robots_txt_is_asked_once_and_honoured_for_pages, test_robots_missing_reads_and_robots_down_does_not |
| 20 | Plan: "per-source health (newest item age, last success) written to `world_sources`" | Done | Each read writes `last_success_at`, `newest_item_at` or the error and the rest (Part 22's back-off); freshness dataset `world_wire`; test_a_failing_source_is_recorded_and_rests_and_the_run_is_partial, test_the_wire_freshness_dataset |
| 21 | Plan: "NSE via its RSS, or the existing relay if AWS is refused" | Done | NSE's RSS on nsearchives.nseindia.com (answers the server); BSE through the existing relay (`relay=True`); test_nse_announcements_carry_the_subject, test_bse_notices_read_rss_shaped_xml |
| 22 | Plan: "Tone scored inside the existing `news-sentiment` job" | Open | Not done: that job's gate scores article text, not bare headlines; scoring headlines there needs its own change and check. Left to Part 4/5 and stated in WORLD.md |
| 23 | Plan: "Items kept 180 days unless they lead or anchor a story; under 10 MB a day" | Done | `wire.prune` once a day; test_items_kept_180_days_unless_they_lead_or_anchor_a_story. Size: about 300 items a day at under 1 KB each |
| 24 | Plan: "No publisher body text stored" | Done | Only the headline, the address, the time and the publisher's number are stored; feed descriptions are read only to add NSE's "SUBJECT" to its headline |
| 25 | Plan: "Parser fixtures (RSS/Atom variants, RBI bursts), dedup test, health test" | Done | 17 new recorded answers; test_an_rbi_burst_read_twice_gives_each_release_once; test_a_failing_source_is_recorded_and_rests_and_the_run_is_partial |
| 26 | Plan: "live: `world-wire` in jobs status with items from ≥ 10 sources within 24 h" | After deploy | The run reports `sourcesWithItems24h`; locally from the recorded answers, 18 of 20 sources gave items (SEBI's recorded answer and the stand-in BSE answer aside). Check on `/api/jobs/status` after the deploy |
| 27 | zero.md: "the Federal Register public-inspection feed …; SEC 8-K Atom; BSE notices XML and NSE circulars; PR Newswire; the BoJ API. Blocked hosts: reached through the relay. Health: each source reports to the register" | Done | All in use; the BoJ through its "what's new" RSS feed (the BoJ's statistics API carries series, not releases); blocked hosts through the relay (BSE); health per source (row 20) |

## Shots (`docs/tasks/578-shots/`, desktop 1280 and phone 390, light and dark; each under 80 KB)

- `wire-*`: "Latest from official sources" as an administrator with the switch off ("Administrators only"): the newest 8 items, NSE's top item with
  its sample summary and label, the others with the facts line.
- The visitor runs (same 4 views) found no section and made no request to `/api/world/wire`.

No sideways scroll and no console errors in any of the 8 runs.

## Upgrades (beyond the brief)

1. **Date-only items stay date-only** (D35): a publisher that gives a date and no time (OFAC, the Federal Register's documents) is shown as the date,
   never as a made-up midnight time.
2. **PIB's real release time**: its feed carries no dates, so each new release page is read once for "Posted On" (cached 30 days, at most 8 a run).
3. **One document once across two lists**: the Federal Register's public-inspection and documents lists share one key per document number.
4. **Routine SEC filings left out** (exhibits-only and governance items), and the headline says what was filed ("… files 8-K: Results of
   Operations and Financial Condition").
5. **A bursty publisher never fills the list**: at most 3 items from one source in an unfiltered list.
6. **Console > World sources' "Check now"** on a wire group reads that group's sources at once.
7. **OFAC's live list**: the old RSS file has had nothing new since 2023; the recent-actions page replaces it.

## Open

- `imf-news` and `pboc-news` stay planned (row 3).
- Tone (row 22).
- BSE's live answer is read through the relay and was not seen from the build machine (BSE turned it away); the parser reads RSS-shaped XML.
- Owner step (optional): `SEC_CONTACT_EMAIL` in `/opt/finlit/.env.aws`, the contact address the SEC asks for; unset uses FinLit's own.
