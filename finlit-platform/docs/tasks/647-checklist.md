# Task #647: Global Desk Part 18, global links on stocks, sectors and funds

Part 18 of docs/WORLD.md. The owner's goal, word for word: "by which we can understand that which sector can be affected, and which shares
could be affected". Decisions D113-D116. No migration, no job, no new page (so no `seo.py` change). Tests:
`backend/tests/test_world_links_647.py` (16, new) and `frontend/src/components/world/globalLinks647.test.tsx` (10, new), plus the suites below.

Shots are in `docs/tasks/647-shots/`. They come from this branch's production build (`vite build`, `vite preview`) with a local API on the
task's own database. The account, the Global Desk and Sector Pulse are answered locally; every other `/api/` call (the company report, the
fund and ETF data) is answered by FinLit's live public API, sent without the local cookie.

The local database holds:
- FinLit's live NSE places for 58 companies.
- The live monthly portfolios of Parag Parikh Flexi Cap Fund (122639, 30 Nov 2026) and Nippon India ETF Gold BeES.
- Sector Pulse's test release (Banks, Ferrous Metals, Industrial Products).
- Part 9's seeded driver library.
- Nine sample stories of the last 7 days, titled "Sample: ..." from "Sample outlet (local test data)".
- Seven sample accepted figures, sourced "Sample report (local test data)".

The shots use a Gold member, a Free member for the lock, and GOLDBEES for "no data". Every view was checked for sideways page scroll (none) and
for server errors.

## Step 0: every line about Part 18 in the plan reports, word for word

From the first plan report (the build plan):

1. `| Watchlist reach | Direct mention only | Direct, plus indirect through disclosed exposure ("linked through crude-linked raw materials") | 18, 19 |`
2. `| News tagged to each stock | Bloomberg CN, Trendlyne, TradingView | Adopt, plus indirect exposure | 18 |`
3. `| Honest "no cause found" line | Benzinga WIIM | Adopt for links, never to explain price moves | 18 |`
4. `- **Phase 2 (Parts 13–18) adds the evidence engine.** It brings cited company exposure, factor statistics and analogs, gated LLM reasoning, a compliance gate, sector heat, and Global links on every stock, sector and fund.`
5. `| Fund exposure to world drivers | — | Yes | — | Yes | Yes | Yes |` (plan columns: Free, MF + ETF, Equity, Combined, Gold, Platinum)
6. `| Global links tab: direct and indirect stories, cited exposure facts | Sector part only | — | Yes | Yes | Yes | Yes |`
7. `| Stock-level factor sensitivities and analogs (after Part 16) | — | — | — | — | — | Yes |`
8. `| 18 | Global links on stocks, sectors and funds | M | 2 | 13, 15, 16 |`
9. `| Frontend | Impact card component reused by Parts 11, 17 and 18 |`
10. `| Plan | Free headline version; Gold and Platinum get the full version once Parts 17–18 exist |`
11. `| User sees | Through Part 18: facts such as "58% of FY26 revenue from North America (annual report, p. 212)" |`
12. `| User sees | Through Parts 17–18: statistics blocks with sample period and "past co-movement, not a forecast" |`
13. `| Guardrails | Gates Platinum stock statistics (Parts 14 and 18), alert wording (Part 19) and any public metric |`
14. Part 18's own table:
    - `| Goal | A CN-style tab on every stock, plus sector and fund views, including indirect exposure |`
    - `| User sees | A stock-page "Global links" tab with:<br>• direct stories that name the company;<br>• indirect stories labelled with the link ("linked through crude-linked raw materials, FY26 annual report p. X");<br>• cited exposure facts;<br>• drivers the company is exposed to;<br>• Platinum statistics as history once Part 16 clears;<br>• an honest empty state: "No world story linked in the last 7 days".<br>A sector-page block. A fund page showing the share of holdings in sectors exposed to each active driver (from `mf_holdings` and `mf_industry`) |`
    - `| Data and licence | Parts 13–15 |`
    - `| Backend | /api/stocks/{SYM}/global, /api/sectors/{slug}/global, /api/funds/{id}/global with their own plan checks |`
    - `| Frontend | New tab in the company page, sector block, fund block |`
    - `| Plan | Equity, Combined, Gold and Platinum for stocks (Free sees the sector part); MF+ETF, Combined, Gold and Platinum for funds; Platinum statistics |`
    - `| Guardrails | Facts and mechanisms only; no "beneficiary"; never explains a price move |`
    - `| Proof of done | Tests for direct and indirect link labelling; four views; live on 10 well-known exposures such as Infosys, Asian Paints, ONGC, Muthoot and Sun Pharma |`
    - `| Depends on | 13, 15, 16 (a sector-only v1 can ship right after Part 10) |`
    - `| Size | M |`
    - `| Risks | Thin disclosure coverage; stale exposure values between annual reports |`
15. `| Data and licence | Parts 6 and 18 |` (Part 19)
16. `| Depends on | 6, 18 |` (Part 19)
17. `| Data and licence | Parts 6–18; summaries only of public-domain or reuse-permitted official text |` (Part 20)
18. `| 2. Evidence engine | 13–18 | Cited company exposure; betas, analogs and event studies; gated LLM cards with confidence tiers; counsel gate; sector heat and analog explorer; Global links on stocks, sectors and funds | Needs the Phase 1 data and gold set; company-level content waits for counsel |`
19. `| "Global links" tab on each stock | Direct and indirect world stories, cited exposure, drivers | 18 |`
20. `| Fund exposure to world drivers | Share of a fund's holdings in exposed sectors | 18 |`
21. `| Honest "no link found" | No invented causes | 10, 18 |`
22. `| D4 | Legal review | ... | 16 (and 14, 18, 19) |`

From the second plan report (the zero-budget plan):

23. `| 18 | Global links on stocks, sectors and funds | M | 2 | 13, 15, 16 |`
24. `| 18 | Unchanged | **Routes:** /api/stocks/{SYM}/global, sector and fund routes, plan checks | No |`
25. `| 2. Evidence engine | 13–18 | Cited company exposure; betas, analogs and event studies on Actions; gated AI cards; release flags; sector heat; Global links | Needs Phase 1 data, the gold set and the router |`

(The second report's list item "18 | Futures and world index levels as factors" belongs to a different, numbered list of later upgrades, not to Part 18.)

## Checklist with evidence

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | "show the world drivers and recent Global Desk stories that reach each one, and HOW they reach it" on the stock/company report, sector pages and fund pages (MF and ETF) | Done | `world/links.py`, `links_api.py`, `GlobalLinks.tsx`; stock-*.jpg, sector-*.jpg, fund-*.jpg, x-nodata-etf-*.jpg |
| 2 | The owner's goal: "which sector can be affected, and which shares could be affected" | Done | each driver lists the routes (channel, NSE level, strength, direction) to the page's sector, industry and basic industry; on a fund page the holdings each driver reaches with their share of weight (fund-*.jpg) |
| 3 | Direct stories that name the company | Done | "Names the company" label (entities `co:SYMBOL`); `test_direct_filing_and_rule_links_are_each_labelled...`; stock-*.jpg first story |
| 4 | Indirect stories labelled with the link ("linked through crude-linked raw materials, FY26 annual report p. X") | Done | "Linked through a filing" with "Crude oil: linked through raw materials priced off crude oil, share of raw materials: 38% (Sample report (local test data), FY26, p. 112)"; "Linked through a channel rule" with "US Fed decision reaches Banks (industry) through the investor flows channel (clear link)"; tests above; stock-*.jpg, sector-*.jpg |
| 5 | Cited exposure facts: Part 13/13b facts only `status='verified'`, quoted, with the filing link | Done | `build_stock` and `_GROUP_FACTS` read `status = 'verified'` only; each fact shows its quote, source title, FY and page, linked to the document; "Disclosed exposure" / "Figures its companies disclose" in stock-*.jpg, sector-*.jpg |
| 6 | Drivers the company is exposed to (Part 9 channel rules) | Done | "Drivers that reach ..." with active and quiet drivers, routes and Part 9's company notes; `test_a_rule_on_a_sector_reaches_every_company_in_it_and_a_quiet_driver_says_so` |
| 7 | Part 14a betas and 14b analog/event figures; "Platinum statistics as history once Part 16 clears" | Done | `sector_stats` (14a window 250, 14b horizon 5) for Gold and up; `company_stats` (stock betas, event CARs) for Platinum only and only while `flags.company_stats_shown()`, otherwise `betas_api.HELD`; `test_equity_adds_the_company_part_gold_the_heat_and_sector_figures_platinum_the_company_figures_behind_the_switch`, the route test turns `world_company_stats` on and sees the rows |
| 8 | Part 15 story_events and impact cards, only approved or published | Done | `_cards` reads `impact_v2.reader_view` (published or approved only); `test_card_lines_keep_only_what_reaches_the_page_and_the_company_lines_follow_the_plan` |
| 9 | Part 17 sector heat | Done | "Sector heat for Consumer Durables, last 7 days: 12 of 100 (Exposure map, not a forecast)" read from `sector_heat_api.cached_heat` (the heat page's own Redis copy); Gold and up |
| 10 | Funds roll up through their holdings and say plainly what share of the fund's weight is covered | Done | D115; coverage line "79.1% of the fund's weight is in Indian shares FinLit can place ... 9.4% is in shares listed abroad, 0.0% in shares FinLit cannot place yet, and 11.5% in bonds, cash and other assets ..." with a bar; each driver's share of weight; `test_a_fund_rolls_up_through_its_holdings...` (38/30/5/3/62); fund-*.jpg |
| 11 | Company-level statistics behind `company_stats_shown()`; disclosed exposure quoted from filings is not behind it (D106) | Done | `links_api.stock_links` passes the switch and `HELD` to `L.trim`; facts are never trimmed by the switch (the route test checks both) |
| 12 | Desk content follows `world_desk`: admins always, members see the closed state; the stock block must not break the page when the desk is closed (hide or a short closed line; pick one and record why) | Done | D113: hidden. `GlobalLinksSlot` renders nothing and asks nothing while `useWorldStatus().desk` is false; administrators see it with "Administrators only"; routes answer 403 `desk_closed`; vitest "shows nothing and asks nothing while the desk is closed to the reader"; x-closed-stock-desktop-light.jpg; before-stock-macro-desktop-light.jpg (live, desk closed) |
| 13 | Follow the plan gating (`goliveData.js`); never copy prices | Done | D114: Free and MF + ETF see the sector part; Equity and Combined add the company part; Gold adds heat and sector statistics; Platinum the company statistics; funds MF + ETF, Combined, Gold, Platinum; sector pages Gold (D116, as Sector Pulse). Lock lines from `ent.part_of` (plan names, no price); `test_link_level_reads_each_plan_as_the_plan_checks_do`; x-locked-fund-free-desktop-light.jpg |
| 14 | Describe, never advise; every string through `world/wording.py`; Part 16's walk test keeps passing; `withFixed()`; no buy/sell/hold/target/best/avoid/accumulate, no causal claims; label "Exposure, not a forecast" | Done | `test_every_line_finlit_writes_here_describes_and_never_ranks_advises_or_claims_a_cause` (strict and desk profiles), `test_world_wording.py` walks the new files and passes; vitest strict check of the rendered text; the label heads every block; the disclaimer through `withFixed()` |
| 15 | Guardrails: "Facts and mechanisms only; no 'beneficiary'; never explains a price move" | Done | no figure ranks a driver or a company; METHOD: "Links describe exposure only: they say nothing about where a price goes next, and they never explain a price move." |
| 16 | Every blank shows its reason | Done | NO_CLASS, NO_RULE, NO_FACT, NO_STORY, QUIET, NO_PORTFOLIO, NO_EQUITY, the FinLit-sector reason, HELD, the lock lines, the 404 reason; `test_the_honest_empty_state_and_an_unplaced_company`, `test_a_fund_without_a_portfolio_or_without_placed_shares_says_why`; x-nodata-etf-desktop-light.jpg |
| 17 | Honest empty state: "No world story linked in the last 7 days" | Done | `L.NO_STORY`, shown in x-nodata-etf-desktop-light.jpg; tests above |
| 18 | Speed: lazy, its own `/api/world/...` route, cached in Redis; never slows or breaks first paint; measure before and after | Done | see "Speed" below |
| 19 | FinLit AI and SEO: register route-backed reads in `ask/site_pages.py`; update `TOOLS_SHA256` if the tool list changes; gated page private in `seo.py` | Done | four reads added (sector, company brief, funds, ETFs); `TOOLS_SHA256` moved with a dated note; no new page, so no `seo.py` change; `test_the_pages_that_show_global_links_are_registered_for_finlit_ai`, `test_ask_sectors.py`, `test_ask_614.py`, `test_seo*.py` pass |
| 20 | Migrations only if truly needed (217) | Done (none) | nothing is stored; every part is read from Parts 9, 13, 14, 15 and 17 |
| 21 | Plan Backend: `/api/stocks/{SYM}/global` etc. "with their own plan checks" | Done, moved | D114: `/api/world/links/stock|sector|fund|etf/...` (the brief: "its own `/api/world/...` route"), each with its own plan check |
| 22 | Plan Frontend: "New tab in the company page, sector block, fund block" | Done as a block | D113: the company report's sections follow the final design pack, so the block sits inside section 15 with `id="global"`; a section-list entry is left for when the desk opens (Open) |
| 23 | "from `mf_holdings` and `mf_industry`" | Changed | D115: those tables hold no per-holding NSE place; `disclosure_portfolios` and `company_classification` do |
| 24 | Proof of done: "Tests for direct and indirect link labelling; four views; live on 10 well-known exposures" | Tests and views done; live open | tests above; 4 views of each page; the live check waits for the `world_desk` switch and accepted figures on the live site (Open) |
| 25 | Docs: WORLD.md row 18 Done (task #647), D113-D116, "Part 18: what is in place"; MAINTAINER-MAP row; JOBS.md only if a job is added | Done | `docs/WORLD.md`, `docs/MAINTAINER-MAP.md`; no job, so JOBS.md unchanged |
| 26 | orjson (now `jsonx` since #1416); don't edit MARKETS_HEAD/DESK_HEAD/BRIEF_HEAD/SECTORS_HEAD | Done | `from .. import jsonx` in `links_api.py` and the merged `sector_heat_api.py`; none of the heads touched |

## Speed

Measured on the company report (/stocks/ASIANPAINT, desktop 1280, a Gold member) with this branch's production build. Each state had six
loads; the first warms the caches and the median is of the other five. Every call except the account, the desk and Sector Pulse went to the
live site.

| State | First contentful paint | Largest contentful paint | DOMContentLoaded | Links asked before the reader scrolls |
|---|---|---|---|---|
| Desk closed (the live state today; the slot draws nothing, as before this task) | 184 ms | 1,368 ms | 196 ms | 0 of 6 loads |
| Desk open (the block on) | 184 ms | 1,352 ms | 175 ms | 0 of 6 loads |

- No difference beyond noise. The largest paint ranged from 804 to 2,052 ms between loads, following the live API's answers.
- With the desk open, `/api/world/links/stock/ASIANPAINT` was asked only after a jump to section 15: 2.3 to 2.6 s after the jump, in 5 of 6
  loads (in the sixth, the section had not been drawn within the 5 s wait).
- The route, local, as a Gold member: built cold in 15 to 56 ms, then 3 to 4 ms from the Redis copy (INFY, SUNPHARMA, ferrous-metals, the
  fund 122639).
- Bundle: the slot is a separate 1.6 KB file (0.8 KB gzip). The block is 13.1 KB of JS (3.7 KB gzip) and 8.6 KB of CSS, fetched only when
  the desk is open and the section is drawn.
- `before-stock-macro-desktop-light.jpg` is the live page before this task.

## Tests

- `backend/tests/test_world_links_647.py`: 16 passed.
- Every `tests/test_world_*.py`, plus `test_ask_sectors.py`, `test_ask_614.py`, `test_seo*.py` and `test_wording*.py`, on the task's own
  database `finlit_test_647` after the merge of main (`58a4a2349`, orjson replaced by `jsonx`): 845 passed, 1 skipped. `test_jsonx.py`: 12 passed.
- `bandit -ll` on the new and changed modules: no issues.
- Frontend: `tsc --noEmit` clean; eslint clean on the 8 changed or new files; `globalLinks647.test.tsx` 10 passed; the whole vitest suite
  after the merge: 952 files, 8340 tests passed. That includes the UI build check (task #310): the heat swatch's corner uses
  the token `var(--ui-r-mark)`. `vite build` built: the block and the slot are their own files.

## Shots (`docs/tasks/647-shots/`)

| File | What it shows |
|---|---|
| `stock-desktop-light.jpg`, `stock-desktop-dark.jpg`, `stock-phone-light.jpg`, `stock-phone-dark.jpg` | Asian Paints, Gold member: a story that names the company, stories linked through a filing (crude-linked raw materials, 38%, p. 112), active drivers with heat and routes, quiet drivers, disclosed exposure, statistics with the Platinum lock |
| `sector-desktop-light.jpg`, `sector-desktop-dark.jpg`, `sector-phone-light.jpg`, `sector-phone-dark.jpg` | Banks (industry), Gold member: stories linked through channel rules, drivers with heat, routes and the figure HDFC Bank disclosed |
| `fund-desktop-light.jpg`, `fund-desktop-dark.jpg`, `fund-phone-light.jpg`, `fund-phone-dark.jpg` | Parag Parikh Flexi Cap Fund, Gold member: the coverage bar and line, each story's share of weight, each driver's holdings reached with route and share |
| `x-locked-fund-free-desktop-light.jpg` | Locked: a Free member on the fund page sees the plan lock and "See the plans" |
| `x-nodata-etf-desktop-light.jpg` | No data: Nippon India ETF Gold BeES holds no Indian shares; the coverage line, "No world story linked in the last 7 days" and the reason no rule reaches it |
| `x-closed-stock-desktop-light.jpg` | Closed: with `world_desk` off, section 15 is followed directly by section 16; no block, no request, the page intact |
| `before-stock-macro-desktop-light.jpg`, `before-stock-news-desktop-light.jpg`, `before-fund-holdings-desktop-light.jpg` | The live site before this task (Step 1) |

All views have no sideways scroll. No 5xx came from the links routes; the sector page's own `/api/sectors` board call answered 503 locally
with its "not loaded" reason (the test release holds only three industry pages, not the Sectors view); it does not touch the block.

## Upgrades beyond the brief (Step 5)

- A tiny holding reads "under 0.1%", never a misleading "0.0%" (both sides; tested).
- "Show every route, why and caveat" on each driver: every Part 9 route with the channel's mechanism, the rule's line and caveat.
- Quiet drivers are listed under their own fold with the reason, so a reader sees the full exposure and not only this week's news.
- On a fund page each driver shows the largest holdings it reaches with their route and share, and the share of weight in companies with an
  accepted figure of the kind the driver touches.
- The ETF page gets the same block as the fund page through the ETF's ISIN and its monthly portfolio.
- The frontend fixture is written by the backend assembly itself and a test keeps them equal word for word.

## Open

- The live check on ten well-known exposures (Infosys, Asian Paints, ONGC, Muthoot, Sun Pharma ...) waits for the owner's `world_desk` switch
  and for accepted filing figures on the live site; the team then checks it as a Gold, an Equity, a Mutual Fund + ETF and a Free member.
- A "Global links" entry in the company report's section list, once the desk opens (D113).
- Fund and ETF views show no per-sector heat, and no Part 15 card lines yet.
- A gold, debt or overseas fund shows only its coverage line and the reason (channel rules cover Indian shares).
