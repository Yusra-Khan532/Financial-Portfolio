# Task #591: Global Desk Part 6, the desk itself (feed, filters, reading pane, story pages)

Task words (the build brief for task #591; one phrase about data sources in the design row is given in brackets in FinLit's own words):

> `/world`: dense table of stories ranked India-first: time (IST, relative and absolute), entity chips, FinLit's story line / lead headline,
> outlet count, driver tag, importance. Importance v1 = official anchor + coverage count + India relevance (Indian entities and drivers) +
> recency; document the formula as a decision with its weights, computed server-side and tested.
> Region tabs (World, US, Europe, China, Japan, Middle East, Emerging markets, India), a breaking strip from the official wire, filter chips
> (Market, Corporate activity, Country, Provider/outlet, Driver, Indian sector, Importance, Official-only, Language; Watchlist and Instrument need
> sign-in and the member's own lists: wire them only if FinLit's existing watchlist/portfolio APIs make it straightforward, else state as next).
> Reading pane: FinLit's one-line summary (when present), lead headline, source, time, chips, the outlets list with links ("Read at publisher"),
> the story timeline, official full text where the item is official. Story page `/world/story/:id`. Media items only as headline, outlet, time,
> link; no NewsArticle authorship markup for aggregated stories; the fixed disclaimer plus the AI note where a summary came from the router.
> "Updated HH:MM IST" and the held-back (advice) counter. Keyboard: `/` search, j/k, Enter, Alt+Shift+F filters, Esc. Phone: one column, the
> pane as a full-screen sheet.
> Backend: extend the stories routes as needed (filters, `/api/world/counts`), `Cache-Control: public, max-age=60` where shared, Redis shared copy
> like the other world routes, behind the `world_desk` switch exactly like Part 9 (the desk pages and routes 403 desk_closed for members until
> open; administrators always). Every route/page classified in backend/finlit/seo.py (desk pages in PRIVATE until the desk opens) or
> tests/test_seo.py fails. Add the desk to the Markets menu only in the way Part 9 handled gated pages.
> Reuse existing design tokens and world.css patterns; text ≥12px via var(--fs-*), radius tokens only; ChartZoomCoverage EXEMPT entry for any
> chart file. Do NOT build impact logic; in the reading pane and the story page leave one clearly marked spot where the "How this reaches India"
> card will go.
> Proof: API tests (filters, gates, cache headers, importance ordering), keyboard tests, UI tests (vitest), and 4-view screenshots (desktop 1280 /
> phone 390, light / dark) of the desk, the pane and the story page via a local build with an administrator session and seeded stories, plus the
> "not open yet" card for a member. Each shot ≤200 KB, no sideways scroll, no console errors.
> (Coordinator, during the work:) merge the latest origin/main; migrations 194-197 are taken (202 if one is needed); decisions stay D69-D72.

The design row (main_report.md "#### Part 6"; zero.md wins: "Reading pane: opens with FinLit's one-line summary, then the outlet list", "no
publisher thumbnails"): "Reading pane: headline, source, time, chips with % change [where the data source covers it], official full text or
FinLit's factual line, other coverage, story timeline, 'Read at publisher'"; "Frontend: ... menu, ticker strip, phone HUBS".

Tests: `backend/tests/test_world_desk.py` (9), `frontend/src/lib/worldDesk.test.ts` (7), `frontend/src/pages/WorldDesk.test.tsx` (13).
Shots: `docs/tasks/591-shots/` (local API with seeded stories from the recorded feeds in `backend/tests/fixtures/world/`, every time moved so the
newest report is 20 minutes old; Vite dev build; an administrator and a member; desktop 1280 and phone 390, light and dark).

| # | Point | State | Evidence |
|---|---|---|---|
| 1 | Dense table ranked India-first: time (IST and how long ago), entity chips, story line / lead headline, outlet count, driver tag, importance | Done | `WorldDesk.test.tsx` "shows the table ranked for India with its five columns ..."; `test_world_desk.py::test_the_feed_ranks_india_first_and_every_filter_narrows_it`; shots `desk-*` |
| 2 | Importance v1 = official + coverage + India relevance + recency, weights as a decision, server-side, tested | Done | D69 in `docs/WORLD.md`; `world/desk.py::importance`; `test_world_desk.py::test_importance_is_official_coverage_india_and_recency_with_the_recorded_weights` (each part and level) and the feed order test |
| 3 | Region tabs (World, US, Europe, China, Japan, Middle East, Emerging markets, India) | Done | D70; `test_regions_drivers_sectors_markets_and_corporate_words`; `WorldDesk.test.tsx` "switches region tabs ..."; shots `desk-*` (tabs with counts) |
| 4 | Breaking strip from the official wire | Done | `Breaking` in `WorldDesk.tsx` (`/api/world/wire`, six items; an item that joined a story opens it in the pane, others link to the source); the wire's items carry `storyId`; UI test; shots `desk-*` |
| 5 | Filter chips: Market, Corporate activity, Country (Top 20 economies), Provider, Driver, Indian sector, Importance, Official only, Language | Done | D72; `desk.parse/matches/facets`; `test_the_feed_ranks_india_first_and_every_filter_narrows_it` (every filter), `test_the_filters_are_checked_and_anything_unknown_is_dropped`; UI test "opens the filters ..."; shots `filters-*` |
| 6 | Watchlist and Instrument (sign-in, the member's own lists) | Done | Instrument (an NSE symbol) open to all; Watchlist from the member's own watchlists (`lib/watchlist.ts`), sent only when turned on, answer private; UI test "asks a visitor to sign in ..."; `test_the_desk_routes_follow_the_switch_and_cache_like_part_9` (a watchlist's symbols: private) |
| 7 | Reading pane: summary first, lead headline, source, time, chips, outlets with links ("Read at ..."), story timeline | Done | `ReadingPane.tsx`; UI test "reads a story in the pane ..." (order checked); shots `pane-*` |
| 8 | Official full text where the item is official | Partly | Part 3 stores an official item's headline, time, address and details, not its body: the pane shows the release's agency, form and items and "Read the full release at <source>". The body reader is open (below) |
| 9 | Story page `/world/story/:id` | Done | `WorldStory.tsx`; UI tests "the story page ..."; shots `story-*` |
| 10 | Media items only as headline, outlet, time, link; no NewsArticle markup; no thumbnails | Done | UI tests (no `ld+json`, no `img` in the pane); shots script `ldjson: 0, imgs: 0` in all four views |
| 11 | The fixed disclaimer plus the AI note where a summary came from the router | Done | Pane footer and desk footer; UI test checks the AI note and the disclaimer |
| 12 | "Updated HH:MM IST" and the held-back counter | Done | `stories_view.totals`; UI test; shots `desk-*` ("Updated 23:46 IST", "24 tip headlines held back in 24 hours") |
| 13 | Keys `/`, j/k, Enter, Alt+Shift+F, Esc | Done | `worldDesk.test.ts` (deskKey, typing left alone); `WorldDesk.test.tsx` "works from the keys ..."; the shots script presses j, Enter, Esc and Alt+Shift+F in all four views |
| 14 | Phone: one column, the pane as a full-screen sheet | Done | UI test "opens the pane as a full-screen sheet on a phone"; shots `desk-phone-*`, `pane-phone-*` (sheet: 1) |
| 15 | Routes: filters, `/api/world/counts`, public max-age=60 where shared, Redis shared copy | Done | D71; `test_the_desk_routes_follow_the_switch_and_cache_like_part_9` (public 60 s for everyone, private for symbols, no-store for an admin while closed; counts; 404 for an unknown story) |
| 16 | Behind `world_desk` exactly like Part 9 (403 desk_closed; administrators always) | Done | `api.desk_gate` on the wire, stories, story and counts; tests in `test_world_desk.py`, `test_world_cluster.py`, `test_world_wire.py`; UI test and shots `closed-*` (a member) |
| 17 | Every route/page classified in `seo.py` (PRIVATE until the desk opens) | Done | `/world` (exact) and `/world/story/*` PRIVATE; `test_world_desk.py::test_the_desk_pages_stay_out_of_search_until_the_desk_opens`; `tests/test_seo.py` passes |
| 18 | Markets menu only as Part 9 handled gated pages | Done | No menu entry (Part 9 added none); D72 records that the row comes with the desk's opening; "Stories in the news" on `/world/sources` (in the Markets menu) links to the desk for readers who can see it |
| 19 | Tokens and world.css patterns; text ≥12px via `var(--fs-*)`; radius tokens; ChartZoomCoverage | Done | `styles/world-desk.css`; `src/styles` vitest (80 files) passes; shots script: no text under 12 px; no chart file added |
| 20 | Part 10's slot in the pane and the story page, rendering nothing | Done | `ReadingPane`'s `impact` prop, marked `{/* Part 10: How this reaches India ... */}`, between the official release and Coverage; UI test checks nothing renders there |
| 21 | Shots: 4 views, ≤200 KB, no sideways scroll, no console errors | Done | `docs/tasks/591-shots/` (28 files, largest 199 KB); the script's report: `sideways: false`, `errors: []`, no failed request, in all 8 runs |
| 22 | Design: chips with % change | Not done | Price moves per name need Part 7's world markets screen and the stock price store wired per entity; open below |
| 23 | Design: ticker strip, phone HUBS | Not done | The ticker strip belongs with Part 7's markets screen; the phone hub row with the menu row at the desk's opening |
| 24 | Coordinator: merge origin/main, migration numbers, D69-D72 | Done | Merge commit `c56a149be` (no conflicts); no migration needed; `test_etf.py -k migration_numbering` passes |
| 25 | Part 10 merged first (task #592): its card goes in the slot of point 20 | Done | Second merge of origin/main: `WorldDesk.tsx` (desktop pane and phone sheet) and `WorldStory.tsx` pass `<ImpactCard>` into the slot; UI test checks the card sits between the official release and Coverage with a level-3 heading; the Stories box keeps Part 10's per-row card and this part's "Open the Global Desk" link; shots `pane-impact-*`, `story-impact-*` (story 411, 4 drivers, 4 views, largest 133 KB, no sideways scroll, no text under 12 px, no console errors) |

Upgrades (beyond the brief): the search box (headlines, names, outlets and drivers; `/` focuses it) with its words kept in the address; every
filter kept in the address so a filtered desk can be shared and Back works; each chip shows how many stories it would leave, counted against the
other filters; an "Instrument" box that takes any NSE symbol; the importance parts on hover and in the pane; an open pane follows j and k on a
computer; the cursor follows a story opened from the address or the breaking strip; "Clear all" keeps the region tab; the timeline marks the
official step.
