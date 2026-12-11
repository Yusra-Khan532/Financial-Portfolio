# Task #649: Global Desk Part 20, FinLit AI and MCP integration

Part 20 of docs/WORLD.md. Decisions D121-D124. No migration, no job, no table. Tests: `backend/tests/test_world_ai_649.py` (48, new) and
`frontend/src/components/world/askWorld649.test.tsx` (7, new), plus the suites listed below.

Shots are in `docs/tasks/649-shots/`. They come from this branch's production build (`vite build`, `vite preview`) with a local API on the
task's own database. The account, the Global Desk and FinLit AI are answered locally. Every other `/api/` call (the company report's data) is
answered by FinLit's live public API, sent without the local cookie.

The local database holds:
- Part 2's source register and Part 9's seeded driver library.
- Four sample stories of the last hours, titled "Sample: ...", from outlets named "(sample)", each with its driver tags.
- Asian Paints' NSE place.
- A Gold member.

FinLit AI's written answers are not configured locally, so the panel's box reads "Search the questions". The pre-answered answers need no AI.
Every view was checked for sideways page scroll (none) and for page errors and failed desk calls (none).

## Step 0: the task, word for word, as numbered points

The task text: "docs/WORLD.md Part 20 (depends on 6-18 and 23): FinLit AI answers questions about world stories, drivers, sector heat, analogs
and a stock's global links from the desk's own data (tools in finlit/ask, the page register), within the plan allowances (D4), with the fixed
labels and the wording checker; the same tools are exposed read-only through FinLit's MCP server. Hidden while the desk is closed."

1. "FinLit AI answers questions about world stories"
2. "drivers"
3. "sector heat"
4. "analogs"
5. "and a stock's global links"
6. "from the desk's own data"
7. "(tools in finlit/ask, the page register)"
8. "within the plan allowances (D4)"
9. "with the fixed labels"
10. "and the wording checker"
11. "the same tools are exposed read-only through FinLit's MCP server"
12. "Hidden while the desk is closed."
13. "(depends on 6-18 and 23)"

The lines of docs/WORLD.md that name Part 20, word for word:

14. `| 20 | FinLit AI and MCP integration | M | 3 | 6–18, 23 | To do |`
15. `| D4 | Plan placement | The earlier report's table; the Live widget strip and computed gauges free for everyone; pre-answered story questions for every plan, free-text questions within the FinLit AI allowances (Combined 60, Gold 100, Platinum 300 a month) | 6–21 |`
16. `| D9 | AI providers and member data | The router chain; member text only to providers that do not keep or train on it | 15, 20, 23 |`
17. `and the brief: 7, 8, 26, 11, 12, 23. Phase 2, the evidence engine: 13–18. Phase 3: 19–21.`

The brief's own points:

18. Tools over desk data, no live web call at answer time: today's market-moving stories (the #646 market gate where it is in place), a story
    with its impact card, a driver with its channel rules, sector heat, analogs and event studies, the pre-open brief and the evening wrap, a
    stock's, sector's, fund's or ETF's global links (Part 18).
19. Each answer cites the desk page.
20. AI text carries "AI-assisted · not reviewed"; checked with the wording checker (desk profile); withheld if it fails.
21. D4: pre-answered story questions for every plan; free-text questions count against the FinLit AI allowances; reuse the ask quota; never
    copy a price.
22. The page register: add the world pages to `site_pages.py` if missing; move `TOOLS_SHA256` if it changes.
23. MCP: the same tools, read-only, with its tool pattern, auth and rate limits.
24. While `world_desk` is off: the tools are not listed and answer the closed line. Company statistics follow `company_stats_shown()`;
    public metrics follow `world_public_metrics`.
25. Frontend: wherever FinLit AI is opened from a world page (story page, reading pane, sector heat, links block), it is told the context;
    suggested questions per story (pre-answered).
26. Four views, no sideways scroll, no page errors.
27. An evaluation: a fixed question set (20 or more) with the expected tool calls and grounded answers, run without calling an outside AI.
28. Docs: D121-D124, "Part 20: what is in place", the Part 20 row Done (task #649).

## Checklist with evidence

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | World stories | Done | `get_world_stories` (24 h by default; 6/24/48/72 h, region, driver, sector, importance, words) over `/api/world/stories`; `get_world_story` over the story and its impact card. Question set: 7 story questions |
| 2 | Drivers | Done | `get_world_driver` (the library, or one driver with its channel rules, caveats and matched stories) over `/api/world/drivers[/{code}]`. 3 questions |
| 3 | Sector heat | Done | `get_sector_heat` (24h, 7d) over Part 17's route, its plan included (Gold and up; an anonymous MCP caller gets the plan line). 2 questions |
| 4 | Analogs | Done | `get_world_analogs` (the 8 triggers, horizon 1/5/20, the event kinds) over `/api/world/analogs` and `/api/world/events`. 4 questions |
| 5 | A stock's global links | Done | `get_global_links` (stock, sector, fund, etf) over Part 18's `/api/world/links/...`. 5 questions |
| 6 | From the desk's own data | Done | every tool reads a desk route in-process as the member (`MemberGateway`) or as a visitor (MCP); no outside call at answer time. `test_stories_read_the_desk_route_with_its_filters_and_cite_the_desk`, `test_driver_heat_analogs_brief_and_links_read_their_routes` |
| 7 | Tools in finlit/ask, the page register | Done | `backend/finlit/ask/world.py` (7 tools), `ask/tools.py` (`definitions(world)`), `ask/pages.py` (page links), `ask/site_pages.py` (the story page now also reads `/api/world/stories/{id}/questions`) |
| 8 | Within the plan allowances (D4) | Done | a written question about the desk is an ordinary FinLit AI question: same quota (`ask/quota.py`), same allowances; `test_a_written_answer_that_read_the_desk_is_labelled_counted_and_checked` checks that `used` goes up by one; pre-answered questions are free and counted nowhere (no `ai_usage` row) |
| 9 | Fixed labels | Done | a written answer that read the desk carries `label: "AI-assisted · not reviewed"` (D5, `world/wording.LABEL_AI_NOT_REVIEWED`) in its done event and in the cached copy; the panel shows it as a chip; the pre-answered evidence line carries it when Part 15's card is AI text. vitest `shows the pre-answered question at once with its label and page...` |
| 10 | The wording checker | Done | `ask/world.check`: Part 16's desk profile plus the label check, on the whole answer; a failing answer is replaced by `WITHHELD` and the stream ends with `stop: "withheld"`. 7 advice, ranking, forecast and label strings caught (`test_answers_that_advise_forecast_or_rank_are_withheld`); the route withholds a ranking answer (`test_a_written_answer_that_read_the_desk_is_labelled_counted_and_checked`) |
| 11 | The same tools through MCP, read-only | Done | `mcp/server.py`: the 7 tools are added to `tools/list` (with `readOnlyHint`) while the desk is open; same envelope, same per-key rate limits, same call counter. `test_mcp_lists_the_desk_tools_only_while_the_desk_is_open` (21 closed, 28 open) |
| 12 | Hidden while the desk is closed | Done | D121: the tool list without the 7 tools is byte for byte the old list (`TOOLS_SHA256` unchanged); a call by name answers the closed line `CLOSED`; MCP lists 21 and answers the closed line; `/.well-known/mcp.json` leaves them out; the frontend pieces sit inside pages that are themselves closed |
| 13 | Depends on 6-18 and 23 | Done | all read routes from Parts 6-18 are on the base (the Part 18 branch); Part 23's router is FinLit AI's own engine chain, unchanged |
| 14 | Row 20 | Done | the row reads **Done** (task #649) |
| 15 | D4: pre-answered story questions for every plan; free text within the allowances | Done | `GET /api/world/stories/{id}/questions` (every plan and visitors once the desk is open, never counted); free text as in 8 |
| 16 | D9: member text only to providers that do not keep or train on it | Done (unchanged) | the desk questions go through FinLit AI's existing engines and their settings; nothing new is sent anywhere |
| 17 | Phase 3 | Noted | Part 20 is the second of Phase 3 |
| 18 | The seven subjects; the market gate | Done | the 7 tools above. The #646 market gate (`world/market_gate.py`, PR #1418) is not on this base: it changes the stories route itself, so `get_world_stories` follows it once merged. Until then the route's importance order applies |
| 19 | Each answer cites the desk page | Done | every tool result carries `page: {title, link}` and a note asking the model to cite it; `pages.page_links` turns each tool used into a link under the answer (`/world/story/501`, `/world/drivers/crude-oil`, `/world/sectors`, `/world/brief`, `/stocks/ASIANPAINT` ...). Question set checks the link for each |
| 20 | Label, checker, withheld | Done | as 9 and 10 |
| 21 | D4 quota reuse; no price copied | Done | no new counter, no allowance figure in code or text; the panel's quota line is the existing one |
| 22 | `site_pages.py`; `TOOLS_SHA256` | Done | world pages were already registered (Part 6-18); the story page adds its questions route. `TOOLS_SHA256` unchanged (closed list); the open list is pinned as `OPEN_SHA256` in the new test |
| 23 | MCP pattern, auth, rate limits | Done | as 11; the MCP caller is an anonymous visitor, so plan gates apply as on the site (sector heat answers its Gold line) |
| 24 | Closed desk; company stats; public metrics | Done | as 12. Company statistics come only through Part 18's route, which applies `company_stats_shown()`; no tool reads a public metric route, so `world_public_metrics` keeps its own gate |
| 25 | Context from world pages; pre-answered questions per story | Done | `components/world/AskWorld.tsx`: "Ask FinLit AI about this story" in the reading pane and on the story page (the story's pre-answered questions plus "Ask your own question"); "Ask FinLit AI about sector heat", "... about this driver", "... about these links". The panel shows what it was opened about, its questions, and sends the subject's page with a written question (`pageForAsk`). vitest 7 |
| 26 | Four views | Done | `docs/tasks/649-shots/`: story, panel-answer, panel-story, heat, panel-heat, driver and links, each desktop 1280 and phone 390, light and dark (28). No sideways scroll, no page errors |
| 27 | Question set | Done | `QUESTION_SET` in `test_world_ai_649.py`: 26 questions (24 desk questions over all 7 tools, 2 that must read nothing), each with the expected reads, a fact the answer must hold, the page link, the checker and the figure check. All pass with a mocked model; no outside AI is called |
| 28 | Docs | Done | `docs/WORLD.md` (row, D121-D124, "Part 20: what is in place"), `docs/MAINTAINER-MAP.md` row |

## Tests

- Backend: `tests/test_world_*.py tests/test_ask*.py tests/test_mcp*.py` on `finlit_test_p20`: 1816 passed, 1 skipped, 1 failed
  (`test_world_wire.py::test_check_now_on_a_wire_group_reads_each_source`, the known fixture clock bomb).
- Frontend: `tsc --noEmit` clean; vitest world, ask and assistant files 72 files, 556 tests passed (after the story page order test was moved
  to include the new block); lint 0 errors (51 warnings, none in the touched files); `npm run build` passes.

## Upgrades (Step 5)

- The figure check: a written desk answer whose figures are not in what the tools read is found (`ungrounded`), and tested on the question set.
- The desk is read before the model is asked: a question on a desk page, or one that names a desk subject, gets the right tool's data
  prefetched (`preread`), so the first answer is grounded without an extra tool round.
- A cached desk answer keeps its label and is not counted again.
- The panel answers a story's pre-answered questions at once, with the desk page link, and keeps the subject only while the reader stays on
  the page they opened it from.
- MCP's `/.well-known/mcp.json` lists the desk tools only while the desk is open.
