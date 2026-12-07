# Task #572: Global Desk sources page, a new structure (more interactive, easier to understand)

## The task, word for word

The owner in chat, 7 Dec 2026: "And also, one major thing that should be focused that the UI UX or can be said the structure representation structure. This is very too much bad of these global data sources. Just too bad. Please have a good in a more interactive way, more understanding way. In that. So think briefly how you can do that first of all, and how you can implement it, plan a proper structure of the page and a representation structure of anything of the data and all those things. So it could be more interactive, more good to understand and see."

## Step 1: what is wrong today (live, 7 Dec 2026, shots `572-shots/before-*`)

1. A wall of 109 identical text cards, each with six dense lines (note, four facts, limits, credit). Nothing says which matter now and which come later.
2. No overview: a reader cannot see at a glance how many sources are live, what areas and regions are covered, or how fresh the data is.
3. Thirteen flat filter chips of very different weight (24 sources to 1), filtering by one thing only.
4. The desk's real structure is invisible: FinLit reads 46 **topics** (for example "US 2-year and 10-year yields"), each with a first source and backups that take over when it stops answering (Part 22). The page lists sources one by one and never shows the backup chain.
5. Four state words that read alike: "In use", "In use now", "Working", "Arrives with the Global Desk".
6. Long credit and limit lines dominate every card; the useful line (what it is for) is lost.
7. On a phone the list is a very long scroll with no way to jump.

## Step 2: the plan (the new structure)

**Organising idea: topics, not a flat list.** The page answers three questions in order: *What does the Global Desk read? Is it working now? Where does each figure come from, and what stands behind it?*

1. **At a glance** (four tiles, each a filter): Live now (sources FinLit reads today), Coming (sources that arrive as the desk is built), Topics covered (46), Regions (India, US, Europe, Asia, Global). Plus "Last read" freshness from the newest successful read.
2. **How the desk reads the world**: three steps in one row: *Read* (official sites, market data, news feeds) → *Check* (a backup takes over when a source stops answering; stale data is flagged; every line passes the no-advice check) → *Show* (Global Desk pages, each figure with its credit line).
3. **Coverage map**: a grid of the six areas (Official announcements, News coverage, Markets and prices, Interest rates, Economy and calendar, Behind the scenes) by region (India, US, Europe, Asia, Global). Each cell shows how many sources and how many are live; shading by count; hover/focus says it in words; a click filters the explorer below. A table view of the same data is the explorer itself.
4. **Explorer** (the main list):
   - Toolbar: search; Live now / Coming / All; region; area; view switch *By topic* / *Table*. The choice is kept in the address (shareable, Back works). Active filters show as chips with ×, plus Clear all and a result count.
   - **By topic** (default): one card per topic, grouped under the six areas, live topics first. Each card: topic name, area and region, one line for its status ("Served by Federal Reserve H.15 · read 12 min ago" or "Arrives with the Global Desk"), and the **backup chain**: 1 → 2 → 3, each source with a state dot, how it is read and how often. A source opens in place to show what it is used for, limits, the credit line, last read and its website.
   - **Table**: every source in one sortable table (source, topic, area, region, read as, how often, state); a row opens its details. On a phone it becomes a compact list.
5. **One clear set of states** with a legend: Serving now (the source a topic is read from now), Standing by (a working backup), Read today (FinLit reads it today in another job), Behind schedule, Not answering, Paused, Coming. Colour is never the only signal (a word and a dot shape).
6. **Side column** (desktop, sticky): the legend, How FinLit uses AI, Report a problem, the disclaimer. On a phone they follow the explorer.
7. Backend: each source carries its topic; the answer adds the 46 topics (name, area, the source serving it now) and the six areas, from one table in `world/topics.py`, with a test that every topic in the register has a name and an area (a new source can never arrive unnamed). The Console's World sources tab shows the same topic names instead of codes.

## Checklist (each point proven in Step 4)

| # | Point | Evidence |
|---|---|---|
| 1 | Structure planned before building, recorded here and in the PR | this file, Step 2 |
| 2 | At-a-glance tiles: live, coming, topics, regions; each tile filters || `after-*-top.png`; test "tiles count and filter" (WorldSources.test.tsx); locally the Live tile sets `?state=live` |
| 3 | Last read freshness line || `after-*-top.png` ("Last read … ago: name"); test "shows the last read" |
| 4 | How the desk reads the world: three steps || `after-*-top.png`; test "three steps" |
| 5 | Coverage map: areas × regions, counts and live counts, shading, words on hover/focus, click filters || `after-*-map.png`, `after-desktop-light-mapfilter.png` (a click on Markets × US gives "5 topics · 7 sources of 109", `?area=markets&region=us`); test "map counts and filters with the URL" |
| 6 | Explorer toolbar: search, state, region, area, view; kept in the address; chips with ×; Clear all; count || `after-*-explore.png`, `after-*-mapfilter.png` (chips, Clear all, count); tests "filters by state, region and search" and the URL checks |
| 7 | By-topic view: topic cards in six areas, live first, status line, backup chain, details open in place || `after-*-explore.png`, `after-*-chain.png` (a source opened in place); test "topic chain and opening a source" |
| 8 | Table view: sortable, details open in place, phone list || `after-*-table.png` (desktop table, phone list, 21 live rows); test "table sorts and expands" |
| 9 | One set of states with a legend; never colour alone || `Legend` on every shot; each tone has its own dot shape and word; test "legend lists every state" |
| 10 | Side column: legend, AI note, report a problem, disclaimer; phone order || `after-desktop-*-top.png` (side column), phone shots (it follows the explorer); test "notes" |
| 11 | Backend: topics and areas in the answer; every register topic named (test) || `backend/tests/test_world_topics.py` (5 tests); with the register, adapters and widgets tests: 80 passed |
| 12 | Console World sources tab shows topic names || `WorldSourcesAdmin.test.tsx` (4 passed): the group heading shows "US 2-year and 10-year yields" with the code `rates-us` beside it |
| 13 | 4 views (desktop/phone × light/dark), no sideways scroll, no console errors || 24 after-shots (desktop 1280 and phone 390, light and dark); a script checked `scrollWidth <= innerWidth` and an empty console on every view |
| 14 | Keyboard and screen reader: every control reachable, map cells are buttons with labels, details are disclosure buttons || map squares are `button`s with labels such as "Markets and prices, US: 7 sources, 3 read today"; chain links and table rows are disclosure buttons with `aria-expanded` / `aria-controls`; tiles and view switch use `aria-pressed`; tests query by role |
| 15 | Wording: describe, never advise; the world wording check passes on every new line || `finlit.wording.problems` passes on every topic, area and new page line (test_world_topics, the page test's wording guard) |
| 16 | Tests, tsc, build, lint (0 errors, no new warnings) || vitest 314 files, 3,105 tests passed; tsc clean; build passed; lint 0 errors, 53 warnings (none in the changed files); backend world tests 80 passed |
