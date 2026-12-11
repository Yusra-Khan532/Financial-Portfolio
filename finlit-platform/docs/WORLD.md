# The Global Desk: world news, world markets and how they reach India

The owner asked on 6 Dec 2026 for "a very big and very useful feature" in Markets: world news and world markets at the level of a terminal, showing
where a world event reaches the Indian market, how, and in which sectors. The research and the plan are in two reports on branch
`claude/global-news-research-1796581764`: `reports/Global news and markets intelligence.md` (the design, 22 parts) and
`reports/Global desk zero budget alternatives.md` (the same 22 parts built at zero cash cost, plus five supporting parts). The owner chose the zero-budget
build ("we definitely want all these things... we have not any kind of budget"). This file is the working copy of that plan inside the code: the
parts, the rules every part obeys, the decisions taken, and where each part stands. Keep it current in every Global Desk pull request.

## How it is built

One part per pull request, each a workspace task, each through `docs/TASK-PROMPT.md` (checklist, before and after, 4 views, live check).

Rules every part obeys:

- **Tables** start at migration 173 (172 was taken by task #551 on 6 Dec 2026).
- **Jobs** are declared in `backend/finlit/jobs/registry.py` with an SLA, memory weight and time limit, and show in `/api/jobs/status`. No job is ever
  stopped or weakened (CLAUDE.md).
- **Fetches** go through `netguard.PinnedTransport` with FinLit's named User-Agent, ETag / If-Modified-Since, a modest poll rate and Redis caching.
  Hosts that refuse cloud addresses go through the Cloudflare relay (`deploy/amfi-relay/worker.js`). Bot walls are never bypassed: such sources break
  without warning and get the server's address banned.
- **Sources** are rows of the register (`world_sources`, below). Every value stored records its source; every figure has a fallback group.
- **Routes** live under `/api/world/*` with their own plan checks, cached in Redis, never at Cloudflare.
- **Display**: every news item shows its headline, FinLit's own one-line summary, a link to the source and the source's name; stories from many
  outlets are clustered into one. Computed figures say "Computed by FinLit"; AI text says "AI-assisted · not reviewed".
- **Wording**: describe, never advise. FinLit's own text passes `finlit/wording.py` (`problems`); third-party tip and brokerage-call headlines are
  hidden and counted (`tip_reason`). The fixed disclaimer stays.
- **Models** are chosen in the Console, never named in code.

## The parts

| # | Part | Size | Phase | Depends on | State |
|---|---|---|---|---|---|
| 0 | Foundations: source register, wording rules, this plan | S | 0 | — | **Done** (task #556) |
| 1 | World data store and clean-up of the public tracker | M | 0 | 0, 22, 25 | **Done** (task #576) |
| 2 | Entities, aliases and the driver/event taxonomy | M | 0 | 0 | **Done** (task #569) |
| 3 | Official wire and the news core tables | M | 0 | 0, 2, 22 | **Done** (task #578) |
| 4 | Media lane, advice filter and story clustering | M | 1a | 3, 22 | **Done** (task #587) |
| 5 | GDELT coverage and tone (bulk files plus `lab-global-tone`) | S | 0 | 2 | **Done** (task #579) |
| 6 | Global Desk: feed, filters, reading pane, story pages (6a, 6b) | L | 1a | 3, 4 | **Done** (task #591) |
| 7 | World markets screen | M | 1b | 1, 25, 26 | **Done** (task #588) |
| 8 | Economic calendar and world macro tiles | M | 1b | 1, 2, 25 | **Done** (task #582) |
| 9 | Driver library and channel rule base | M | 1a | 2 | **Done** (task #580) |
| 10 | Story impact cards v1 (rule-based): "how this reaches India" | M | 1a | 4, 9 | **Done** (task #592) |
| 11 | India pre-open brief and evening wrap | M | 1b | 1, 6, 8, 10, 25 | **Done** (task #641) |
| 12 | Quality harness, gold set and freshness monitoring | M | 1b | 3, 10, 24 | **Done** (task #637) |
| 13 | Company exposure data layer (13a, 13b) | L | 2 | 2, 23, 24 | **Done** 13a (task #589), 13b (task #638) |
| 14 | Factor statistics: betas, analogs, event studies (14a, 14b) | L | 2 | 1, 24, 26 | **Done** (task #590: 14a, the betas; task #639: 14b, analogs and event studies) |
| 15 | Impact engine v2: classification, linking, gated reasoning | L | 2 | 10, 12, 13, 14, 23 | **Done** (task #643) |
| 16 | Wording hardening and release flags | S | 2 | 0, 15 | **Done** (task #645) |
| 17 | Sector heat from world events and the analog explorer | M | 2 | 10, 14 | **Done** (task #642) |
| 18 | Global links on stocks, sectors and funds | M | 2 | 13, 15, 16 | **Done** (task #647) |
| 19 | Saved feeds, alerts and exposure digests | M | 3 | 6, 18 | **Done** (task #648) |
| 20 | FinLit AI and MCP integration | M | 3 | 6–18, 23 | **Done** (task #649) |
| 21 | Terminal layout, Hindi and phone polish | M | 3 | 6–18, 23, 24 | **Done** (task #650) |
| 22 | Source adapters: one interface, fallback groups, health | M | 0 | 0 | **Done** (task #567) |
| 23 | Free-quota AI router | M | 1b | 0, 22 | **Done** (task #577) |
| 24 | Offload compute (GitHub Actions, Kaggle, optional Oracle) | M | 0 | 0 | **Done** (task #570) |
| 25 | Widget layer (live FX, crypto, CFD indices, calendar) | S | 0 | 0, 22 | **Done** (task #571) |
| 26 | FinLit-computed gauges (overnight India proxy, dollar gauge, import basket, shipping stress) | M | 1b | 1, 22 | **Done** (task #581) |

Phase 0 (start now, nothing to sign up for): 0, 22, 24, 25, 1, 2, 3, 5, and the Lab ports below. Phase 1a, the feed: 4, 6, 9, 10. Phase 1b, markets
and the brief: 7, 8, 26, 11, 12, 23. Phase 2, the evidence engine: 13–18. Phase 3: 19–21.

## Decisions (recorded 6 Dec 2026; the owner: "Whatever you recommend will be okay")

| # | Decision | Chosen | Unblocks |
|---|---|---|---|
| D1 | Market-data source | The free adapter chain: Yahoo chart, official series, FRED via the relay, then free keys | 1, 7, 11 |
| D2 | News lanes and display | GDELT bulk files, publisher RSS, Google News RSS and Currents; headline, FinLit's own summary, link and source name | 4, 6 |
| D3 | GIFT Nifty | NSE IX market-watch JSON, then the relay or Oracle, then the overnight India proxy | 11 |
| D4 | Plan placement | The earlier report's table; the Live widget strip and computed gauges free for everyone; pre-answered story questions for every plan, free-text questions within the FinLit AI allowances (Combined 60, Gold 100, Platinum 300 a month) | 6–21 |
| D5 | Labels | The fixed disclaimer verbatim; "AI-assisted · not reviewed" on AI text; "Computed by FinLit" on gauges | 0, 16, 26 |
| D6 | PMI, consensus, freight, rate odds, crypto | Brought in now from free sources | 8, 26 |
| D7 | India 10Y | CCIL via the relay, RBI as backup | 1, 7 |
| D8 | Server | Stay on the t3.small in standard credit mode; heavy work offloaded | 24 |
| D9 | AI providers and member data | The router chain; member text only to providers that do not keep or train on it | 15, 20, 23 |
| D10 | Credits | Optional; applied for in the order of the zero-budget report | — |
| D11 | World menu group (Part 0) | Added with Part 6, when the first desk page with content ships, behind the `world_desk` switch; not in Part 0, so no menu entry leads to an empty section and the header rework of task #553 is not touched while it is open The public Sources page is in the Markets menu from 7 Dec 2026 (task #568, the owner: "We want to put the global desk sources here in this market option"): the Markets group's last row, "Global Desk sources" | 6 |
| D12 | "should" in FinLit's own text | Flagged when it is aimed at the reader ("investors should", "you should", "should buy"); a third party's expectation ("the deal should close in March") is description | 0 |
| D13 | Which groups the job serves (Part 22) | Only groups with a source in use (status active) that has an adapter: today `rates-us` and `wire-in-rbi`. A planned source with an adapter can be checked by hand ("Check now") and is shown as "waiting" on the public page until its part ships | 22 |
| D14 | Back-off (Part 22) | A failing source rests 15 minutes after its first failure, doubling after each further one, at most 6 hours; every run starts again from priority 1, so a recovered primary takes back over on the first run that asks it. "Check now" asks a resting source too; a switched-off source is never asked | 22 |
| D15 | Stale answers (Part 22) | A source that answers with items older than its `max_age_h` does not serve its group while a later source has something fresher; if none does, the freshest answer serves and the note says so | 22 |
| D16 | Search feeds (Part 22) | A feed whose address holds a placeholder (Google News `{query}`) is not read by the generic feed adapter; Part 4 reads it with its search terms | 4, 22 |
| D17 | Short and shared names (Part 2) | A name that is also an everyday word or belongs to more than one entity (ITC, L&T, Tata, Titan, IOC, BSE, Siemens, Bosch, "real", "gold") carries context words and "avoid" words in `world/entity_data.py`: it links only when a context word is in the text and no avoid word is. When a name could still be more than one entity, nothing is linked: the candidates are logged as an ambiguous mention for an editor. A missed link is preferred to a wrong one | 2, 3, 5, 10 |
| D18 | Outside names (Part 2) | Wikidata's labels and GDELT's organisation names are alias candidates until an editor approves them, except two kinds that are safe: a label in a non-Latin script (Hindi, Tamil, Arabic ...) that clashes with no other entity, and an entity's main English label of two or more words that clashes with nothing and is not a sector or everyday word. Anything any extractor (the matcher, GDELT, a later NER step) could not place goes to the one unresolved log | 2, 5 |
| D19 | Entity ids and renames (Part 2) | Ids are built from codes, never from names: `co:<NSE symbol>` (or the BSE code when there is no NSE symbol), `xco:` for a foreign company, `cty:<ISO 3166>`, `cur:<ISO 4217>`, `cmd:`, `idx:`, `sec:<NSE code>`, `cb:`, `fac:`, `body:`, `per:`, `place:`. A rename keeps the id; NSE's name-change and symbol-change files (through the relay) add the old name and symbol as aliases, so older stories still link. Wikidata ids are found from codes only, in this order: NSE ticker, ISIN, ISO code, English Wikipedia title; a code that finds two items is not used | 2, 3, 9 |
| D20 | First offloaded task (Part 24) | World betas of Indian companies (each company's daily price against the US 10-year yield, the dollar index, Brent and the rupee, over 60 and 250 sessions), not the 30-minute model benchmark: the betas need only data FinLit already holds and give Parts 7, 13 and 26 a figure to show, while the models to benchmark arrive with Parts 4 and 15. The ledger records each run's compute seconds on the runner and on the server, so the benchmark is a ledger report once a model task exists | 7, 13, 26 |
| D21 | The offload contract (Part 24) | One shared secret, `OFFLOAD_SECRET` (at least 32 characters), on the server and in the runner. The runner signs its own export address (HMAC-SHA256 over task, run id and expiry; at most 6 hours ahead) and signs its results over the task, run id, a timestamp and the SHA-256 of the body as sent; the server takes results only within 5 minutes of that timestamp, once per run id (a repeat answers "duplicate" and changes nothing), after a schema check, in one transaction. A run that covers fewer than half of the companies it was given is refused as partial; an older run's results never replace a newer run's. A runner that fails says so (a failure report), and one that finds tonight's results already in place says "skipped" | 24 |
| D22 | Dispatch and fallback (Part 24) | The server's `offload-dispatch` job (every 30 minutes, works only in the NIGHT window, 23:00 to 05:00 IST) sends each task to its runner once a night with GitHub's workflow_dispatch (`OFFLOAD_GH_TOKEN`), with the run id it recorded and a 3-hour deadline; the workflow's own schedule (03:11 IST) is a backup that stops at once when the results are fresh. A run past its deadline, a refused dispatch or no key means the server computes the reduced version itself (the 100 largest companies by market value) and the job finishes degraded; the public status names no key, Console names it | 24 |
| D23 | Widget format and placement (Part 25) | TradingView's Web Component widgets (`tv-ticker-tape`, `tv-market-overview`, `tv-economic-calendar`, one shared loader from `widgets.tradingview-widget.com`), not the older iframe scripts; until Part 7 ships they sit on Markets today (`/markets`), whose World markets section becomes three tabs: Prices (the Live strip above FinLit's tiles), Live board, Calendar | 7, 8, 25 |
| D24 | Loading and consent (Part 25) | Desktop: a widget's script loads when its place comes within 200 px of the screen. Phones and touch screens: only after a tap on "Show live prices", remembered for the visit (sessionStorage), after which the page's other widgets load as they come on screen. A widget that has not started in 12 s, or whose script errors or is blocked, shows FinLit's own figures with the reason and "Try again" | 7, 8, 25 |
| D25 | Content-Security-Policy (Part 25) | Exactly the hosts a browser was seen to need on 6 Dec 2026: script-src `widgets.tradingview-widget.com`; frame-src that host and `www.tradingview-widget.com` (the calendar's frame); connect-src `snowplow-pixel.tradingview.com` (the widgets' usage count; blocked, it leaves a console error on every load); the symbol logos are images, already allowed | 25 |
| D26 | Morning reserve (Part 23) | 20% of each provider's calls a day (rounded up) are kept for the brief until the brief has run in that provider's day; if no brief has run by 09:00 IST (the brief window is 06:30-08:00), the reserve is released for the rest of that day, so a missed brief never leaves quota unused | 11, 23 |
| D27 | Provider addresses and keys (Part 23) | Fixed per provider kind in `ai/providers.py`; the Console edits only the model id, caps, clock, data class, places, on/off and note, so no Console edit can send a key to another address. Key names: `GROQ_API_KEY`, `WORLD_GEMINI_API_KEY` (the desk's own Gemini project, as in the register), `CLOUDFLARE_AI_TOKEN` with `CLOUDFLARE_ACCOUNT_ID`, `SAMBANOVA_API_KEY`, `OPENROUTER_API_KEY`, `ANTHROPIC_API_KEY` (already set). FinLit AI's own engine, with no model id in its row, uses the model chosen in Console > FinLit AI | 23 |
| D28 | Canary set and demotion (Part 23) | Until Part 12's gold set exists: five fixed headlines (oil, the repo rate, the rupee, gold, the Nifty) in one call per provider at 14:10 IST, after Gemini's day has turned. Demoted below 60% or on a drop of 40 points; back in place at 80%. A provider that does not answer keeps its standing | 12, 23 |
| D29 | Card cache (Part 23) | One stored answer per story, version and task (`ai_cards`); a facts-only card is asked again after an hour, an AI card only when the story's version changes | 10, 23 |
| D30 | Which source feeds which row (Part 1) | Index levels: S&P 500, Nasdaq Composite, Dow Jones and Nikkei 225 from FRED's index series (end of day); FTSE 100, DAX, CAC 40, Hang Seng and Shanghai Composite from Twelve Data (`TWELVEDATA_API_KEY`), else EODHD (`EODHD_API_KEY`), both end of day; the FTSE 100 from EODHD through a tracker fund (ISF, then VUKE), priced in pence or pounds and labelled "via ISF fund" with its note. World gold (US$/oz): Twelve Data XAU/USD, else EODHD XAUUSD, end of day. Brent and WTI: EIA (end of day, published weekly). The rupee: FBIL's reference rate (13:30 IST), FRED's DEXINUS second. Dollar index and euro: Federal Reserve H.10. US 10-year and 2-year yields: Federal Reserve H.15, then the US Treasury's file, FRED last. Every row shows "source · delay · as of date", the delay as its source gives it ("End of day", "Delayed 15 min") | 1, 7 |
| D31 | When a row shows a dash (Part 1) | Only when its data is missing: no key set on the server for every source in its chain ("Not connected yet: this series needs a market-data key on the server (EODHD or Twelve Data)."), the fetch failed (the job's reason, kept in `macro_meta` `world.quotes`), the source is paused in the Console, or the newest close is older than its limit (10 days; weekly sources 21, monthly 50, EIA 16). The reason is shown beside the dash, one line per reason | 1 |
| D32 | The store and its job (Part 1) | `world_quotes_daily` keeps each day under the register id that gave it (key symbol, date, source), so a row's figure always names the source that gave it, and each day of a row comes from one source with one symbol (an index and its tracker fund never mix). The `world-markets` job runs every hour: it asks an official series not fetched in the last 3 hours (the Lab's global-cues job often has) and a market series not fetched in the last 45 minutes, both at once, keeps EODHD's answers 12 hours, copies about 430 days back, and clears the shared copy of `/api/global-markets` | 1 |
| D33 | Who reads the wire groups (Part 3) | The `world-wire` job reads every active source of a wire group (`wire-in-rbi`, `wire-in-sebi`, `wire-in-pib`, `wire-in-exchange`, `wire-us-fed`, `wire-us-trade`, `wire-us-sec`, `wire-energy`, `wire-eu`, `wire-uk`, `wire-jp`, `wire-multilateral`, `wire-world-policy`, `wire-press-release`), each at its own pace (its register refresh, never under 5 minutes; every 15 minutes or more between 00:00 and 06:00 IST), one request at a time per host. The Part 22 resolver skips the wire groups: a wire is many publishers side by side, not one figure from a first choice and its backups | 3, 22 |
| D34 | robots.txt (Part 3) | A source read as a web page (OFAC's recent actions, PIB's release pages, the PBoC) is read only where the host's robots.txt lets FinLit's reader in: robots.txt is read once a day per host; a 4xx answer means the host sets no rule; a 5xx or no answer means the page is not read that run. Feeds (RSS, Atom, JSON APIs) are published for readers and are read as they are. The PBoC's robots.txt turns away every reader but one search engine, so `pboc-news` stays planned | 3, 22 |
| D35 | One item once (Part 3) | `news_items.dedup_hash` is SHA-256 of the publisher's own number where the address does not carry it (`fr:<document number>` for the Federal Register, whose two lists name one document twice; `pib:<PRID>`), or else of the item's address with its tracking parameters and fragment removed; a second answer with the same hash and a new headline from the same source updates the headline. Precision: `minute` where the publisher gives a time, `day` where it gives a date only (shown as the date, never a made-up time); PIB's feed has no dates, so its time comes from each release page ("Posted On"), at most 8 new pages a run. A time in the future is held at the moment it was read. SimHash of the headline is kept for Part 4's clustering. Items are kept 180 days, except one that leads or anchors a story | 3, 4 |
| D36 | What the public route shows (Part 3) | `GET /api/world/wire`: the headline, the link to the publisher's page, the source's name and credit line, the time, the kind and the linked names; FinLit's own one-line summary only where the AI router (`ai.router.card`, task "card", story id `wire:<id>`) gave one that passed its checks and FinLit's word check, labelled "AI-assisted · not reviewed"; otherwise the facts-only line ("Official release from <source>. Names: …"). At most 6 summaries are asked a run, for items of the last 24 hours, each at most 3 times. At most 3 items from one source in an unfiltered list; headlines flagged as tips are never listed. Open to everyone once the `world_desk` switch is on, to administrators always (404 for anyone else); cached in Redis for a minute under a generation the job moves on when it stores items | 3, 6, 23 |
| D37 | Where coverage is counted (Part 5) | From GDELT's own 15-minute Global Knowledge Graph files (`lastupdate.txt` for English, `lastupdate-translation.txt` for the 65 machine-translated languages), streamed: each zip goes to a temporary file (1 MB in memory, then disk) and is read line by line, so a 2.5 MB or 8 MB file never sits whole in memory. One GKG row is one article: its outlet (domain), title, themes, places, organisations and tone. The events export is not used for counts (it lists events, many per article, and has no tone spread); its row is in the register as planned for Part 4. The DOC API is not the count source: it answers one query every 5 seconds and refuses often from a shared address | 5 |
| D38 | How an article is linked (Part 5) | To an entity: a name in its English title found by Part 2's matcher (exact and normalised steps only, no fuzzy step, so a translated title never links by a near spelling); a GDELT organisation name that is an exact or normalised alias of exactly one entity without context or avoid words; and its main country (the most named place, FIPS to ISO, `cty:<ISO>`). To a driver: through a title entity of kind company, central bank, body or factor that Part 2 links to the driver (a country never makes a driver link); a phrase from the driver's rule in an English title (a "strict" driver also needs its place among the article's places); or one of the driver's GDELT themes named at least 3 times in the article, in its place. Tuned on 7 Dec 2026's files: "Brent Venables", the Gold Cup, "gas pedal", a basketball "Border War" and Italian "ai" no longer link | 5, 9 |
| D39 | The DOC API and the Lab's `lab-global-tone` (Part 5) | Ported as enrichment only: the Lab's queries become one per driver (27, English-language sources), its pacer (one call every 7 s, one 30 s pause after a 429 or a dropped connection, then the rest wait), its percentile (ties count half) and its 90-day context. Each driver's `timelinetone` and `timelinevolraw` are asked once a UTC day, at most 2 drivers a run, and kept in `world_tone_doc`. They stand in only while FinLit's own file counts have fewer than 7 complete days, are labelled with the DOC API's own credit line, and the two counts are never added together. The Lab branch itself was never merged, so this is its only copy on main (its Redis key `lab:gtone` and its page `WorldTone.tsx` were not brought over) | 5 |
| D40 | Days, comparisons and the register (Part 5) | A day is the IST day of each 15-minute file (IST midnight is 18:30 UTC, a file boundary). A day counts as complete when at least 90 of its 96 English files were read; today is shown as "so far" with its files read. The comparison is the latest complete day against the mean of the complete days in the 30 days before it (a complete day with no article counts as 0), only with at least 7 such days; the tone percentile uses the last 90 complete days. Outlets are distinct domains a day (kept for the two open days, then only the count). The GKG rows move in the register from "World events" to their own topic "How widely a story is covered" (English first, translingual second, the DOC API third, BigQuery fourth), and the events export is listed under "World events" for Part 4 | 4, 5 |
| D41 | Rule shape and direction words (Part 9) | One rule is a driver, a channel, one NSE target (sector, industry or basic industry, stored by NSE code and level, so a rename in NSE's list never orphans it), a direction (tailwind, headwind or mixed: the words the site's macro backdrop already uses, each shown with its own mark, so colour is never the only signal), "tends to ..." and a one-line why, a strength (direct, clear or indirect link) and an optional "keep in mind" line. The page reads it as one sentence, "When {the driver's move}, companies in {target} tend to {...}", always for the driver's rise, with the note that a fall tends to work the other way. Twelve channels in six mechanisms (input cost, realisation, export demand, domestic demand, flows and rates, regulation) | 9, 10 |
| D42 | Sources, the publish check, seed and editor (Part 9) | Every driver card has at least two dated https sources; a rule cites the card's sources unless it carries its own; a company note always carries its own. A rule is published only when its sentence passes `finlit.wording.problems`, its target exists in NSE's lists at its level, and its channel and driver exist; anything else can be kept as a draft. The reviewed seed (`world/channel_data.py`) is written on every start only when it changed; a row an editor touched is never overwritten; every change keeps an immutable version (`driver_rule_versions`) and an audit entry | 9 |
| D43 | Company notes and the reading (Part 9) | Company-level notes only where FinLit holds the fact (an importer, an exporter, a plant overseas, a business tied to the driver), eight to start, each with its own dated source; no stock-level statistics (world betas stay with Parts 14 and 16). A driver with a market series shows its latest close from `world_quotes_daily` (Part 1) with the change over about a month, the source, the delay and the as-of date | 9, 13, 14 |
| D44 | Who sees it and how it is served (Part 9) | `/world/drivers` behind the `world_desk` switch for members (403 `desk_closed` and a plain "not open yet" card until the owner turns it on), always for administrators; no menu entry until Part 6 adds the World group (D11). The public routes are one library copy in Redis for 10 minutes, served private with a 60-second browser cache; a Console edit clears it at once. A card not reviewed for 180 days raises an admin bell; readers see "the FinLit team", never a reviewer's address | 6, 9 |
| D45 | The overnight India signal (Part 26) | The move of the India funds (INDA, EPI) and five Indian ADRs (HDB, IBN, INFY, WIT, RDY) from the US open to the US close, or their latest price while New York trades, put in rupees with the rupee's move over the same hours: (close ÷ open) × (rupee at the close ÷ rupee at the open) − 1. The instruments are grouped by the Nifty 50 sector they stand for, and each group's average is weighted by that sector's share in NSE Indices' Nifty 50 factsheet of 30 Nov 2026 (financial services 39.18, IT 7.91, healthcare 4.52, the rest of the market 48.39, read by INDA and EPI); the weights are scaled to 100 over the groups that have a price. A day needs the broad group and at least 75% of the weight, else a dash with the reason. SMIN (smaller companies) is shown beside the figure, not in it. Worked out every hour while New York trades; it describes these prices, and the GIFT Nifty comparison joins when the GIFT Nifty source (D3) is read | 11, 26 |
| D46 | The India import basket (Part 26) | Each good's monthly Pink Sheet price ÷ its 2025 average × 100, weighted by India's 2025 import bill for that good in UN Comtrade's public preview (US$ million, HS codes): crude 2709 (Brent, 138,860), gold 7108 (58,902), coal 2701 (the Australian price, 26,819), palm oil 1511 (8,309), DAP and mixed fertilisers 3105 (7,147), soybean oil 1507 (6,495), urea and nitrogen fertilisers 3102 (5,074), sunflower oil 1512 (3,460), potash 3104 (1,320). 2025 = 100; a base needs all twelve months of 2025; the weights stay fixed until a new version. The Pink Sheet is read at most every 20 hours (it is monthly) | 26 |
| D47 | Shipping-lane stress (Part 26) | The average, over Hormuz, Bab el-Mandeb, Suez and Malacca, of how many fewer ships a day passed in the last seven days of IMF PortWatch than on an average day of 2025 (a lane needs five of the seven days; a 2025 base needs 330 days). Drewry's World Container Index (the freight price of a 40 ft box) and GDELT's shipping coverage (when Part 5 stores it) are shown beside the figure, not in it, as they measure prices and news, not ships | 5, 26 |
| D48 | The dollar gauge, the ADR premium, realised volatility and storage (Part 26) | The dollar gauge's headline is the average US rate lead: the effective Fed funds rate minus the ECB deposit rate, the Bank of England Bank Rate and the Bank of Japan's overnight call rate, each the latest on or before the day; the Fed's broad dollar index (H.10) and its one-month change are shown beside it. The ADR premium is the average of (ADR price × rupee ÷ shares per ADR) ÷ NSE close − 1, with the ratios INFY 1, WIT 1, HDB 3, IBN 2, RDY 1 (checked against both prices on 4 Dec 2026), at least three of five. The India VIX stand-in is the Nifty 50's realised volatility: the sample standard deviation of the last 20 daily log returns × √252, labelled realised, not implied. Every gauge is stored in `world_gauges` (gauge, date, version) with its inputs and sources, so any day can be worked out again by hand; a new formula version is saved beside the old one, never over it; `world_quotes_daily` gains the class `stock` for the ADRs | 7, 11, 14, 26 |
| D49 | Where the calendar comes from and how rows merge (Part 8) | The official meeting pages, read by the job once a week: the FOMC calendar (federalreserve.gov), the ECB's meeting calendar and the Bank of Japan's schedule; each meeting is stored at its decision time (14:00 New York, 14:15 Frankfurt, around noon Tokyo with a "no fixed time" note), in UTC, shown in IST. Dates no page gives in a form a script can read (the RBI's MPC, MoSPI, BLS, the global peers' results) are entered by FinLit's editors in Console > World calendar from the official page, one at a time or as a yearly list, each with its source and link. Nasdaq's public economic-calendar JSON gives yesterday and the next 14 days with time, actual, consensus and previous; its Time column is New York time (seen 6 Dec 2026), "24H" means the day with no time. A Nasdaq row for a meeting already held from an official page or an editor fills that row's figures (one row, not two). A value an editor entered is never replaced by a job. Every request names FinLit's reader: "FinLit/1.0 (+https://finlitventures.com; market data)". Official meetings older than 60 days are not stored | 8, 11 |
| D50 | Importance, category and India angle (Part 8) | FinLit's own catalogue (`world/calendar_data.py`), not the source's star rating: each known release (matched by country and title) carries its importance for India (3 high, 2 medium, 1 low), category, Part 2 driver, event type and a one-line India angle that describes how it reaches India. A release the catalogue does not know is stored at importance 1 with the line "No India angle written for this release yet"; the page shows importance 2 and up by default. The countries in focus are India, the US, the euro area, the UK, Japan and China; the rest sit under "Other countries" | 8, 9, 10 |
| D51 | The forecast cell and the surprise (Part 8) | In this order: Nasdaq's consensus; else the Cleveland Fed's inflation nowcast (US CPI and PCE); else a survey median an editor entered with its source (the RBI's Survey of Professional Forecasters for Indian rows, the Philadelphia Fed's for US ones); else a dash with its reason. Every figure shows its source and when it was read. Blank actuals and priors show a dash with the reason ("Not released yet", "A speech: no figure", "Due at 18:00 IST; Nasdaq has not shown the figure yet", "Nasdaq gave no figure for this release"). The surprise is the actual against the consensus, or against the prior when there is none, only when both are numbers in the same unit; it is described, never judged | 8, 11 |
| D52 | The job's rhythm and the macro tiles (Part 8) | `world-calendar` makes a full read in MORNING and AFTER_CLOSE (Nasdaq's 15 days, the meeting pages once a week, the nowcast file once a day); between them its probe wakes it only while a scheduled release is in its 35-minute window with no figure yet, at most every 5 minutes, one small request for that day. A Nasdaq day that does not answer ends the Nasdaq step for that run (partial, never failed). The world macro tiles (US 10-year yield, broad dollar, Fed funds, Brent, gold, rupee) are read from Part 1's store with its sources and reasons, not fetched again. The PMI tile is built from the PMI releases Nasdaq lists (S&P Global's HSBC India, HCOB, RatingDog and US PMIs; ISM; China's NBS), its history kept from the day FinLit began reading. Fed rate odds: a link to the Atlanta Fed's Market Probability Tracker for now; the figures come with Part 26's gauges | 8, 11, 26 |
| D53 | Where the media lane reads from (Part 4) | The `world-news` job reads every active source of the media groups (`news-india-media`: The Economic Times, Mint, The Hindu, BusinessLine, NDTV Profit; `news-global-media`: the BBC, the FT, Bloomberg, the South China Morning Post, Al Jazeera; `news-discovery`: Google News's search feeds and Currents) each at its own pace, as the wire job does (D33); the Part 22 resolver skips them. Google News (D16): 16 searches (`world/media_data.py`), India and US editions, every 30 minutes; each item names its outlet from Google's own `<source>`. Currents only when `CURRENTS_API_KEY` is set. GDELT's articles (English and translingual) come from the rows Part 5's `world-gdelt` job already streams, never a second download: a row is kept only from one of the 389 outlets FinLit lists, with a title of 20 characters or more, naming a company, central bank, public body, commodity, index or currency or one of Part 2's drivers; at most 60 English and 30 translingual rows a file, the most strongly linked first. Every request names itself with FinLit's reader (`FinLit/1.0 (+https://finlitventures.com; Global Desk)`). Stored: the headline, the address, the time, the outlet and its domain, the language; never an article's text. An address is made canonical (https, no www./m./amp., the AMP page mapped to the article, no fragment, tracking parameters dropped, query sorted, no trailing slash) and is one row; the same headline from the same outlet within 72 hours is one row. Items older than 72 hours are not stored; media items are kept 30 days unless they lead or anchor a story. A translingual item is marked translated and shows "In <language>, found through GDELT's machine translation" | 4, 5, 22 |
| D54 | The advice filter on third-party headlines (Part 4) | Every media headline is checked when it is stored (`world/advice.py`), first match wins: Part 0's tip list (`wording.tip_reason`), the desk's own list of what Indian business feeds carry (broker's calls, "'Buy' these stocks", stock recommendations, "% upside", "is bullish on", penny and festival stocks, "maintains reduce on <company>"), then FinLit's word check (`wording.problems`) counting only the phrases that make a call or a forecast. A flagged headline is stored with `tip_flag`, its reason and its rule, never deleted on that account and never shown; it may join a story it names (to be counted) but never starts one, and the story says how many were held back ("1 tip or brokerage-call headline held back under FinLit's no-advice rule"). Tuned on the feeds of 7 Dec 2026: "upgraded missiles could reduce US bases", "retains neutral stance on rates" and "Walmart offers to buy" stay news | 4, 16 |
| D55 | How a story is formed (Part 4) | FinLit's own clustering on the server (`world/cluster.py`, job `world-cluster` every 10 minutes), no outside service. Blocking by a 32-value MinHash of the headline words in 8 bands of 4 and by shared named entities; then, in order: near-duplicate (SimHash within 3 bits or word Jaccard 0.6); entity agreement (two shared entities: Jaccard 0.2 or headline cosine 0.80; one: Jaccard 0.34 or cosine 0.82; a commodity, index or currency counts half; a headline in another language joins on two shared entities); embedding alone (cosine 0.88 and Jaccard 0.2; bge-small, int8 ONNX, made at image build, read with onnxruntime on one thread; without it the cosine checks are skipped and the job says so). Guards: two items naming companies with none in common never join; headlines naming different calendar days never join; an item joins only within 48 hours of the story's last item and 72 of its first. An official item that joins becomes the anchor and lead; otherwise the earliest item leads. Company filings and tip headlines join only. Stories with nothing new for 72 hours are closed. Measured on the recorded feeds of 7 Dec 2026: 431 items in 2.9 s with the model | 4, 6, 10 |
| D56 | What the stories route shows (Part 4) | `GET /api/world/stories` (filters `region`, `hours` 1-72, `min_outlets` 1-20, `limit` up to 50) and `GET /api/world/stories/{id}` (its reports, up to 30): the lead headline linked to its publisher, the outlet, how many outlets and when first reported ("7 outlets · first reported 05:30 IST"), the official mark, the languages, how many tip headlines were held back, and FinLit's one-line summary only where the AI router (`ai.router.card`, story id `story:<id>`, one answer per story version) gave one from the headlines and outlet names that passed its checks, labelled "AI-assisted · not reviewed"; otherwise the facts line ("Reported by N outlets since HH:MM IST. Official release from X. Names: ..."). At most 6 summaries a run, for stories with two outlets or an official anchor, asked again at most every 2 hours as a story grows. Never an article's text. Open like the wire (D36): everyone once the `world_desk` switch is on, administrators always, 404 for anyone else; `Cache-Control: private`, Redis a minute under a generation the jobs move on | 4, 6, 23 |
| D57 | Tiles and their sources (Part 7) | One screen of 63 tiles in eight tabs (world indices, US index futures, funds and ADRs, currencies, rates, commodities, crypto, volatility) plus GIFT Nifty, FinLit's computed gauges and India beside sixteen emerging economies. Each tile has a chain of sources, first choice first, and shows the first one FinLit has not paused that has a fresh figure: a live price read within 30 minutes, else a daily close within its limit (10 days; the Pink Sheet's monthly prices 75 days; the EIA's weekly posting 16). Prices from Yahoo Finance's chart data (delayed 15 min, about 64 symbols in 4 spark calls every 10 minutes; its second host when the first answers 429), the official closes behind them (FRED, the Federal Reserve's H.15 and H.10, the US Treasury, the New York Fed, the EIA, FBIL, Twelve Data, EODHD); GIFT Nifty from NSE IX's market watch, then its daily settlement (bhavcopy); bitcoin and ether from Coinbase (the 24-hour move), their week and month from Yahoo's daily closes; the US VIX from Yahoo with Cboe's official close behind it; India's 10-year from CCIL (the central government bond of the 9 to 10 year bucket, never a state bond); the World Bank's WDI for the emerging-market figures. A future and its spot price are two store symbols (brent_f and brent); the ICE dollar index (DXY) and the Fed's broad dollar index (H.10) are two tiles, each named for what it is. Each tile says what its figure is (index, future, fund, ADR, currency, rate, commodity, crypto, volatility index); `world_quotes_daily` keeps its seven classes (an index future and GIFT Nifty as index, a commodity future or crypto price as commodity), so no stored class changes | 7, 11 |
| D58 | The India line (Part 7) | Every tile, blank or not, carries one fixed line written by FinLit on how that market reaches India (the import bill, foreign money, peers of Indian companies, input costs), at most 240 characters, linked to the Part 9 driver behind it where there is one (27 codes checked against the driver library); the link shows only while the driver pages are open (`world_desk`, D44), the line always. The lines describe a channel and never what to do: `finlit.wording.problems` runs over every line, label and note in the tests. GIFT Nifty's line calls its price a market-implied level for the Nifty, not a forecast of its open | 7, 9, 10 |
| D59 | Freshness, open or closed, and GIFT Nifty's 15-minute rule (Part 7) | A Yahoo price is "trading" when the time is inside its market's regular hours and the price is under an hour old; inside the hours with an older price (a holiday, or a weekend for crypto's peers) it is "closed", and a session's price becomes a stored close only once that session is over (a later session has a price, the next trading period has begun, or its own has ended). GIFT Nifty: a last trade more than 15 minutes old, a settlement only, or no figure shows "Overnight India proxies" beside it: FinLit's overnight India signal (compact gauge, D45) and the last price and move of INDA, EPI, SMIN and the five ADRs; the gap to the Nifty 50's last close in FinLit's index store is shown with the caveat that a futures price carries the cost of carry (only against a close at most 5 days old; otherwise the reason is shown). The job `world-screen` (`refresh-world-screen --max-minutes 2`, every 5 minutes, SLA 1 hour, 70 MB, limit 5): NSE IX and Coinbase every run, Yahoo every 10 minutes, NSE IX's bhavcopy when a recent trading day is missing (at most 2 files), Cboe and CCIL every 6 hours, the World Bank weekly; a feed that gives nothing is asked again within half an hour; a source paused in the Console is not asked and its reason is shown. NSE IX's firewall drops a User-Agent that carries a web address, so its requests send FinLit's product/version name without the scheme (`series.UA_PLAIN`); every other request goes through the adapters' paced `Http`, which sends FinLit's User-Agent (`adapters/http.py`) | 7, 11 |
| D60 | Who sees it and how it is served (Part 7) | `/world/markets` is public for every plan and signed-out readers, and indexed (seo.py): market figures with their sources, like Markets today's World markets section and the gauges (D4), not part of the members' desk behind `world_desk`. `GET /api/world/markets` is one cached answer for everyone (a minute in the process, 5 minutes in Redis, cleared by the job; `Cache-Control: public, max-age=60`) with every tile, GIFT Nifty, the ADR table (each ADR in rupees per Indian share beside its NSE close, from the ADR premium gauge's stored inputs; when the gauge calls its latest day too old, the table gives the same reason), the gauges without their worked inputs (on `/world/gauges`) and the emerging-markets table. Latest prices live in `world_quotes_live` (migration 207: one row per symbol and source, overwritten); daily closes stay in `world_quotes_daily`. Above the tiles, the Live strip of TradingView widgets for real-time currencies, crypto and index CFDs through Part 25's one wrapper (loaded only when seen or tapped, FinLit's own figures when it cannot load, D23); in the side column, the dashboard's globe (each market where it is, coloured by its last day's move, open or closed now). Linked from Markets today ("All world markets", beside Sources) and the Markets menu | 7 |
| D61 | The company exposure table and the fact rule (Part 13) | One table, `company_exposure` (migration 200), for both kinds of row: a company's disclosed figure (basis `disclosed`: symbol, financial year ending March, type, metric, value or words, unit, the report's https address, page, the quoted text, who extracted it and when, the extraction confidence, who verified it and when, status and reason) and an industry default (basis `industry default`: no symbol, no document). Eight types, each with its own metrics and units (`world/exposure.py` `TYPES`): revenue by region (any region, Ind AS 108's entity-wide disclosure), exports, customer concentration, imported inputs, currency hedging, US FDA sites, foreign-currency debt and how prices are set. Units: %, ₹ crore, US$ million, count and words. A figure is a company fact only when its quoted text is found on that page of a report FinLit stores and an administrator accepted it; the database refuses a verified row without the address, page, quote, a found quote check, the reviewer and the time. A value with no quoted span stays waiting; FinLit never fills a company figure from anything but the company's own words | 13, 15, 18 |
| D62 | The industry defaults (Part 13) | Seeded on every start from the Stress Lab's own table (`finlit_technicals/data/industry_exposure.json`): its all-companies defaults and every sector, industry and basic-industry row, for the five settings that are exposure facts (export revenue as exports; imported and crude-linked materials as imported inputs; crude-linked revenue and cost pass-through as how prices are set), in % (the file's 0-1 shares x 100), with the row's note. A level that sets any share of a Stress Lab mix sets the whole mix, so the seed writes the shares it leaves out as 0 at that level, and "the most specific level with the metric" gives exactly the Stress Lab's value (checked for every NSE sector, industry and basic industry). Always labelled "Industry default" with the line "the FinLit team's judgement ... not a figure the company disclosed", shown apart from company facts and never in their place; banks, NBFCs and insurers, which the table leaves out, get no default and say so. The seed is written only when the file changed (a stamp in `world_meta`), each change kept in the change log | 13, 15 |
| D63 | The quote check, the review queue and the audit (Part 13) | The check reads the one stored page from `document_pages` and looks for the quote character for character, with runs of spaces and line breaks counted as one space (no fuzzy match, so "12%" never matches a page that says "14%"); it reports found, not found, report not stored, no such page or no quote, and whether the figure itself is written in the quote (when not, the note gives the working). Console > Company exposure (administrators: role, sign-in code, Origin, CSRF): the waiting figures with the quote marked inside the page text around it; Accept only when the quote is found; Correct (any field, checked again, with a reason) and Reject (with a reason); a figure that is accepted replaces the earlier accepted figure for the same company, year, type and metric (kept as "replaced" with the reason). Every change writes a row to `company_exposure_changes` (who, when, the old and the new row, the reason; a trigger refuses any edit or delete) and an audit entry (`world_exposure_*`) | 13 |
| D64 | The Stress Lab and the read route (Part 13) | The Stress Lab reads a company's newest accepted % figures first (exports, else revenue from outside India; imported and crude-linked materials; crude-linked revenue), then its table's company, basic-industry, industry, sector and default rows as before. A company figure replaces only its own setting: the other shares of its mix keep the industry's values, scaled down together if they no longer fit; figures of one mix over 100% are not used and a note says so. "The assumptions behind it" names the figure's source as "This company (annual report, FY26, page 212)"; the company's stored page is rebuilt on its next visit after a change. `GET /api/world/exposure/{symbol}`: the accepted facts and the company's industry defaults with their labels, never a waiting, rejected or replaced figure; behind `world_desk` like Part 9 (D44: administrators always; while the switch is off everyone else gets 403 `desk_closed`; once it is on, members only, 401 for a visitor not signed in); one copy per company in Redis for 10 minutes under a generation key that every review moves on, served private with a 60-second browser cache | 13, 15, 18 |
| D65 | Where factor statistics live and how they are read (Part 14a) | Migration 201: `factor_beta_snapshots` (one row per snapshot: id, as-of date, method version, scope full or reduced, status writing or complete, run id, inputs hash, counts, each factor's source and sample) and `factor_betas` (entity type sector or stock, entity, factor, window 250 or 750, status ok or n_too_small, beta, Newey-West standard error, t, R squared, sign stability and the blocks it came from, the Newey-West lag, N, sample start and end, as of, snapshot id). Snapshots are immutable: the snapshot id is `fb-<as-of date>-<first 12 hex of the SHA-256 of the canonical inputs>`, so the same inputs give the same id and the same rows (a second run with them writes nothing); a trigger refuses any UPDATE of a figure, and of a snapshot except writing to complete. Readers take the newest complete snapshot that holds the entity. The newest 15 snapshots are kept, and always the newest full one; older ones are removed whole. `GET /api/world/betas` (overview) and `?entity=sector:<code>` or `stock:<SYMBOL>` (`&factor`, `&window`): behind the `world_desk` switch like Part 9 (403 `desk_closed` for members until the switch is on; administrators always), Redis 10 minutes under the newest snapshot's id, `Cache-Control: private` | 14b, 17, 18 |
| D66 | How the sessions are paired (Part 14a) | Each Indian session's move (100 x log of close over the previous session's close, from `daily_candles`) is paired with the factor's move over the observations known by India's 15:30 IST close: a series that closes after India (New York, London, the Federal Reserve's H.15 and H.10, EIA, FinLit's gauges built on them) is taken up to the day before the session (lag 1); one that closes before (Tokyo, Hong Kong, FBIL's rupee rate at 13:30 IST) up to the same day (lag 0). It reuses Part 24's `betas.factor_steps`. A step in which the factor has no new observation (a holiday there) is left out, never counted as no change; a step spanning an Indian holiday spans the factor's moves over the same days. A company's move beyond 35 log points in a session (a rise of about 42% or a fall of about 30%) is a split or bonus and is left out | 14b, 17 |
| D67 | Look-ahead: only what was published by the as-of date (Part 14a) | `known_series(as_of)` reads each factor up to the as-of date less its publication lag, and `factors.known` keeps an observation dated d only when d + the lag (days) <= as of. The lags: FBIL rupee 0; the market quotes stored at the end of each day (gold, Hang Seng, FTSE, DAX) and the overnight India gauge 1; FRED-fed index series (S&P 500, Nasdaq, Nikkei) and the Fed's H.15 yields 4 (the next US business day, plus a weekend); the Fed's broad dollar index (H.10) and the dollar gauge 8 (weekly); Brent from EIA 12 (posted weekly, up to a week late); shipping stress 10 (its weekly inputs). An export for a past as-of date does not change when later data arrives | 14b |
| D68 | Sectors, thresholds and the job (Part 14a) | Sectors are the 35 macro-outlook sectors (`sector_master`, the open primary `company_sector_mapping`), each the equal-weighted average of its members' simple daily returns among the 1,000 largest companies by market value (Sector Pulse's method: at least 6 members with a move that day, the split guard), worked out in SQL in the export; stocks are the 500 largest by market value. Windows 250 and 750 sessions; "N too small" below half the window (125 and 375 pairs): the row keeps its N and sample, and no figure. Newey-West with the Bartlett kernel, lag floor(4 (N/100)^(2/9)); sign stability over 5 equal blocks of at least 20 pairs (at least 3 needed). The compute runs on Part 24's path (task `factor-betas`, workflow `offload-factor-betas.yml`, deadline 150 minutes); its own registry job `impact-stats` sends it on weekday nights only (Monday to Friday, 23:00 to 03:30 IST: the sector job keeps the mornings and the weekend nights), every 30 minutes, SLA one snapshot per trading session (16 h); freshness counts weekday hours (fresh 30 h, stale 54 h). The reduced server fallback is the 35 sectors and the 100 largest companies, measured at 164 MB and 7.2 s (registry weight 200 MB) | 14b, 17, 18 |
| D69 | Importance v1 (Part 6; superseded by D111, task #646, 10 Dec 2026) | Worked out by FinLit on the server (`world/desk.py`), out of 100, from four parts, each shown to the reader: an official release anchors the story, 25; coverage, 30 × ln(1 + outlets) ÷ ln(13), full at 12 outlets (1 outlet 8.1, 3 outlets 16.2, 6 outlets 22.8); India relevance, capped at 30: 10 for each Indian name in it (a company, sector, the RBI, SEBI ...; at most two), 5 when India itself is named (or an Indian outlet leads a story that names no place), 10 when it touches a world driver of the library (each driver is there for how it reaches India); recency, 15 × 0.5^(hours since its latest report ÷ 6). High from 55, medium from 30, low below. Ranked India-first: the score, then the latest report, then the newest story. The score is recomputed when the feed is read, so recency follows the clock; it is a measure of attention for India, not a call on any market | 6, 10, 11 |
| D70 | Regions, tabs and countries (Part 6) | A story's places are the countries of the names in it (a company's, a central bank's, a named country; "EU" for the euro area); only when it names none, the home country of the outlet that leads it. Tabs: World (every story), US, Europe (the EU members FinLit lists, the UK, Switzerland and Norway), China (with Hong Kong), Japan, Middle East (the Gulf, Iran, Iraq, Israel, Jordan, Lebanon, Syria, Yemen, Egypt), Emerging markets (MSCI's emerging-market countries without China and India, plus Vietnam, Pakistan, Bangladesh, Sri Lanka, Nigeria, Kenya and Argentina) and India; a story can sit under several tabs. The Country filter's "Top 20 economies" is the IMF's World Economic Outlook list of April 2025 by GDP in US dollars | 6, 21 |
| D71 | Who sees the desk and how it is served (Part 6) | `/world`, `/world/story/:id` and all four desk routes (`/api/world/wire`, `/stories`, `/stories/{id}`, `/counts`) follow the driver library (D44): members get 403 `desk_closed` and a plain "not open yet" card until the owner turns on the `world_desk` switch; administrators always, marked "Administrators only". This replaces D36's and D56's 404. Once open, a shared view of the stories and the counts is sent with `Cache-Control: public, max-age=60` (one copy per address for everyone); a view with a member's watchlist symbols is `private, max-age=60` with `Vary: Cookie`; an administrator's answer is `private, no-store` while the switch is off, so a closed desk never sits in a shared cache. The wire keeps D36's private cache. The base every view filters is read once into Redis for a minute under the clusterer's and the wire's generations and the hour. The pages stay out of search (`seo.py` PRIVATE) until the desk opens, and carry no NewsArticle markup | 6, 19, 21 |
| D72 | Filters, tags and the menu (Part 6) | Every filter is a comma list in the page's address (any value within a filter, all filters together), checked against what the desk knows on the server: Market (shares, currencies, commodities, rates and bonds, economy; from the kinds of names and the drivers), Corporate activity (results, deals and stakes, IPOs and listings, dividends and buybacks, orders and contracts, management changes; whole words of the headlines, only for a story that names a company), Country, Provider (outlet), Driver (Part 2's drivers reached through a name, then Part 5's rule phrases in an English headline; the first is the row's driver tag), Indian sector (NSE's sector, read up from each Indian company's NSE industry), Importance, Official only, Language and the time window (6, 24, 48 or 72 hours). Each chip shows how many stories it would leave, counted with its own filter left out. Instrument: an NSE symbol, open to everyone; Watchlist: a signed-in member's own watchlists, sent as symbols only when the member turns the chip on. A holdings filter waits for the portfolio's own route. No menu entry while the switch is off (as Part 9): the Markets group's row comes when the owner opens the desk; until then the "Stories in the news" block on `/world/sources` links to the desk for anyone who can see it | 6, 18, 19 |
| D73 | How a story is matched to a driver (Part 10) | By rules only (`world/tag_data.py`, versioned), on four kinds of evidence from each report of the story (tips and company filings never read): the headline's words (a sure phrase, or a cue word with its context: a context phrase other than the cue itself, an Indian outlet, the driver's own publisher, or a name of the driver that weighs at least 0.3), the names Part 2 linked (by weight: a market factor, commodity, index or strait matches alone; a central bank, company, person or body only supports; a country only adds context and never makes a match), GDELT's article themes (Part 5's rule: the driver's themes named at least 3 times, in its places) and the publisher's own topic (USTR on trade, OFAC on sanctions, the RBI's policy releases). An avoid phrase or name cancels a driver's cue and name evidence in that headline (and its sure phrases for crude oil, India CPI and India GDP): "crude palm oil" is not crude oil, a gold medal is not gold, a US CPI print is not India's, a Pakistani rupee is not the rupee. A story's score is its strongest evidence, plus 0.1 for each further kind at 0.5 or more and 0.03 for each further report that matched, below 1; the card shows a driver at 0.6 or more, at most three. Measured on a hand-labelled set of 188 headlines (`backend/tests/fixtures/world/impact_gold_592.txt`, about 123 recorded from the feeds of 6-7 Dec 2026 and 65 written with the traps): precision 0.986, recall 0.928 | 10, 12, 15 |
| D74 | The job and its inputs (Part 10) | `world-tag` (`refresh-world-tag --max-minutes 2`, every 10 minutes, light, limit 5 minutes): the stories of the last 7 days whose version moved since they were last read, or that older rules read, newest first, at most 600 a run, 50 to a batch, each batch rewritten in `story_drivers` (migration 203) in one transaction with what matched; `news_stories.tagged_version`, `tagged_rules` and `tagged_at` say what read them. The rules' version is their date and a hash of every rule, weight and theme, so any edit reads the open stories again. GDELT's theme counts (only the themes the drivers name) and places are kept on each GDELT media item by `world/media.py` `gkg_tags`, so no second download. No outside request and no AI: the zero-budget plan's rule-only tagger | 4, 5, 10 |
| D75 | What the card shows (Part 10) | "How this reaches India": for each matched driver, its name (linked to its library card), how strong the match is (strong, clear, some) and "Matched because" (the headline words, the names, GDELT's themes or the publisher, at most six each), then each channel and the NSE sectors, industries and basic industries Part 9's rules name, with the rule's line, why, caveat, strength, listed-company count and Sector Pulse link. The names of the companies classified in a sector (company_classification, largest by market value first, at most 8) are shown to signed-in members only; a visitor reads the count and a sign-in note. Part 9's company notes are never shown here, so the card carries no company-level direction. Nothing matched: "No India link found" with the reason; not read yet: "Not read yet". Always the caveats (the rules can miss or misread; each line reads for the driver's rise; the reverse note), the as-of (when the rules read it and their version) and the library's disclaimer. One reusable component, `components/world/ImpactCard.tsx` (a story id or the payload), for Parts 6, 11, 17 and 18 | 6, 10, 11, 17, 18 |
| D76 | Who sees it and how it is served (Part 10) | `GET /api/world/stories/{id}/impact` is gated like the driver library (D44): 403 `desk_closed` for everyone but administrators until the owner turns the `world_desk` switch on; 404 for an unknown story or one whose lead is a held-back tip. Cached in Redis for a minute under the tag job's generation and the reader's signed-in state; `Cache-Control: private, max-age=60` once the desk is open, `private, no-store` for an administrator before; `Vary: Cookie`. Shown today under each story of "Stories in the news" on `/world/sources` behind "How this reaches India", asked only when opened | 6, 9, 10 |
| D77 | The gold set, its versions and the floors CI holds (Part 12) | `backend/finlit/world/gold_set.txt`, version 2026-12-10.1: 300 headlines, each labelled for the world drivers it reports (Part 10's 27 drivers), the entity ids a careful reader links (Part 2's dictionary) and India relevance (yes when a driver applies or the story is about India), with who wrote each part. 188 come from Part 10's set (drivers by task #592's session; names and India added for #637), 83 from Part 2's held-out set (names by #569's session; drivers and India added), 29 new from the recorded feeds. Every first label was machine-written by an AI coding session (labeller ids auto-569, auto-592, auto-637), not by a person, and the file says so; where the name labels differ from the matcher (26 rows) the written rules decide. The set is versioned with the taxonomy (`gold.taxonomy_version()`, 27:c25da8d5: the driver count and a hash of the codes) and scored against the rules' version (`impact.rules_version()`). `tests/test_world_gold.py` fails the build under the floors (`gold.FLOORS`): driver tags precision 0.93 and recall 0.86, entity links 0.93 and 0.95, India relevance 0.96 and 0.87, set on 10 Dec 2026 a little under what that test measured with the offline dictionary and rules 2026-12-07.1 (`gold.MEASURED`: drivers 0.951 / 0.887 on 182 tags and 195 labels, entities 0.952 / 0.980, India 0.983 / 0.897, N = 300); the test checks the record against a fresh run while the rules' version is the same. The nightly `world-gold` job scores the live dictionary and rules into `world_gold_runs` and rings the admin bell (`world-gold`) under a floor | 2, 10, 12 |
| D78 | Second labels and agreement (Part 12) | `world_gold_labels` (migration 204): one row per gold-set version, story, part and person. An administrator labels in Console > World health, blind: a story's first label of a part is shown only once that person's own label for it is saved, and a new save replaces their own row. The agreement with the file's first label is worked out per part (`gold.agreement`): the share of stories where the two match exactly, the mean overlap (shared labels over all labels, 1 when both are empty) and, for India relevance, Cohen's kappa. The Console shows it with N; the methodology page shows the counts and the exact-match shares, never who labelled | 12 |
| D79 | Freshness per lane, never "unknown" while data exists (Part 12) | `jobs/freshness.py` `WORLD_LANES`: official wire late after 30 minutes and behind (stale) after 2 hours; media 1 h / 3 h; GDELT tone 3 h / 6 h (the GKG files decide, not the DOC API); markets end of day 30 h / 54 h (the world-markets job's own notes, `glob.sources` and `world.quotes`); the calendar daily, 24 h / 30 h (Nasdaq's figures decide); story clusters and driver tags 1 h / 3 h; FinLit gauges 3 h / 6 h. A lane's age is its last good read; its detail names every source of the lane that is failing or behind (register health) and every series not read on the last try, with addresses cut to their host and key names hidden. A lane whose deciding source never answered while the lane holds data is stale and names the source (the `world_calendar` line read "unknown" on 10 Dec 2026 while Nasdaq's calendar had never answered); a fresh lane whose deciding source failed on its last try is late. An offloaded task with no results is stale after a failed run (the supervisor then forces its job, whose server fallback computes the reduced results) and late before its first run, never unknown. Part 7's screen lane is added when Part 7 exists | 3, 5, 8, 12, 24, 26 |
| D80 | Corrections, the AI counts and the methodology page (Part 12) | `world_corrections` (migration 204): what was wrong, what changed, when it was wrong from, when corrected, by whom (a name shown publicly) and what it concerns (story, item, driver, rule, gauge, calendar, market, source, page, other; a reference and a FinLit path or https link). A trigger refuses an edit or a delete; an entry added in error is withdrawn with the reason, which takes it off the public page. Administrators add and withdraw in Console > World health (audited, words through the no-advice check). The Console's AI part reads the router's Redis counters (Part 23) for each provider's own day: calls, fallbacks (quota, error and refused answers) and calls left, plus the calls that ended on the facts-only result per task (`ai:fo:<IST day>`); counts only, no key name, key state or model id. `/world/methodology` is public and indexed (seo.py): how stories are formed, tagged and linked to India, the lanes with their promises and states, the gold set's size, versions, scores with their time and N, and the corrections. It shows no market hit rate and no performance claim: tagging accuracy is a method figure. Calibration against returns is Part 15's | 12, 15, 23 |
| D81 | The extraction job and its rhythm (Part 13b) | `exposure-extract` (`exposure-extract --max-minutes 10`, light, priority 27, limit 15 minutes, 150 MB, SLA 96 h) every 30 minutes on weekday nights only (time rule `WEEKDAY_NIGHTS`, as impact-stats: Monday to Friday, 23:00 to 03:30 IST; the sector job keeps the mornings and the weekend nights). It reads the annual reports FinLit already stores (`document_pages`, kind "Annual report", filled by doc-history for the 500 largest companies: the two newest reports, the first 120 pages of each): first each report stored in the last 30 days, newest first, so a new report is read within a month; then the rest by market value (`listing_quotes.market_cap`), largest first. At most 40 reports a run, no new report after 10 minutes. It never stops: a used-up free quota, a provider with no key or no model id, or a rate limit makes the run stop and wait for the next window (run status `waiting`, the job's own status ok), never a failed run. No offload runner exists for extraction (Part 24 has none), and the status says so | Part 13b |
| D82 | Page pre-selection and units (Part 13b) | No model chooses the pages. Each page is scored for the eight types by cue phrases (`world/exposure_extract.py` CUES: a key phrase of the disclosure itself, 8 points; a strong phrase, 3; up to 3 weak words, 1 each; whole words only), times 1.5 for a table of figures (at least 12 numbers, a year heading and a unit) and 0.3 for a table of contents. The best 2 pages of each type are taken round-robin (each type's best page first), at most 12 pages and 60,000 characters (6,000 a page). The chosen pages, their score, types and cues are stored with the pass (`exposure_extract_reports.selection`) and shown to the reviewer as "Chosen for ...". The cues come from the standards and forms (Ind AS 108 entity-wide and major-customer disclosures, the BRSR's export share, Schedule III / CARO imported and indigenous materials and CIF value of imports, Ind AS 107 currency risk, US FDA, ECB and foreign-currency loans, DPCO/NLEM and pass-through) and were tuned on the evaluation set (D84): 25 of the 27 pages its figures are on are chosen. A figure is stored in the unit the page prints, never converted: two units are added (`inr_mn` ₹ million, `inr_lakh` ₹ lakh; migration 205 widens the unit check) and money metrics take ₹ crore, ₹ million, ₹ lakh or US$ million; a new customer metric, revenue from the largest customer (Ind AS 108 para 34) | Part 13b |
| D83 | The router call, the quote rules and idempotence (Part 13b) | One call per report through Part 23's router, task `extract` (seeded order: Gemini's light model, Workers AI, Groq), JSON only, temperature 0, at most 2,000 tokens out; the pages are sent inside `<page n="N">` tags that a page cannot close. The answer must match a strict schema (each figure: type, metric, value, unit, fy, page, quote of 8 to 600 characters, confidence; optional statement; and the types not disclosed); a failed answer moves to the next provider once (the router's rule), then the pass is `failed` and asked again after a day, three times in all. The extraction takes only spare calls: a provider with a quarter of its day or less left (after the brief's reserve) is passed over (`ExtractRouter`). Each figure is then judged by Part 13a's quote check on the page it names: a quote not on that page (or a page not sent, or a year other than the report's or the one before, or a figure that fails 13a's checks) is rejected and logged with the reason in `exposure_extract_items`; a figure not written in its quote is held: stored waiting with a note "Held: ... Check the working"; the rest is proposed. Proposed and held figures go into `company_exposure` as waiting rows (extracted_by "AI extraction: " + the provider's label, with the confidence) and never become facts until an administrator accepts them (D61/D63). A pass is keyed by (report link, SHA-256 of the chosen pages' text, prompt version, rule version): the same pages are never sent twice for the same versions; a report stored again with the same text is not sent again, and one with new text is. Each run, pass and figure is recorded with the provider, calls, tokens (the provider's own count, else characters / 4, marked estimated) and the outcome | Part 13b |
| D84 | The hand-checked evaluation set (Part 13b) | `backend/tests/fixtures/world/exposure_eval/`: 16 real annual reports of FY25 (NSE's own archive, read with pypdf as the server reads them), 44 figures hand-checked against the pages in 14 of them (exports, forex earnings, revenue within and outside India, revenue from the largest customer, in %, ₹ crore, ₹ million and ₹ lakh) and 2 with none of the figures asked, 16 types marked not disclosed; each with its page and exact quote. Only the pages needed are kept (the figures' pages and the pages the selection reads). The harness (`exposure_extract.evaluate`) runs selection, prompt, judging and scoring without the database: accuracy on the figures kept (proposed or held) and on the proposed alone, recall, and correct rejection of what is not disclosed. The plan's 50 companies and its 95% bar are measured with a live provider key, which the owner sets; until then the tests prove the pipeline with a stubbed model | Part 13b |
| D85 | Analog triggers and the cooling-off (Part 14b) | Eight rule-based triggers on four series as known on the as-of date (D67's `known`, with Brent's 12-day, the US 10-year's 4-day, the FBIL rupee's 0-day and the broad dollar's 8-day publication lag): Brent up or down 5% or more in a week, the US 10-year yield up or down 25 bp or more in a week, the rupee down or up 2% or more in a month (rupees per dollar up or down 2%) and the broad dollar index up or down 2% or more in a month. A week is 7 calendar days and a month 30, each move measured from the last observation on or before that many days earlier (at most 4 days older, so a gap in a series is never read as one move). An episode is a new crossing: a run of observations that pass the threshold, begun after the cooling-off; it ends on the run's last observation and stores its trigger, start, end, base, peak, size, first move and the series' source. One still passing on the last known observation is open and never used. Cooling-off: the next episode of the same trigger may start only after the later of 30 calendar days and the 20th Indian session after the end (none while that session is not held), so the 20 sessions measured after one episode never reach the next and episodes never overlap; the results route refuses a payload whose episodes break it | 14 |
| D86 | What the analog statistics measure (Part 14b) | Per trigger, sector (the 35, Part 14a's equal-weighted returns) and horizon (1, 5 and 20 sessions): the sector's compounded return from the close of the last Indian session on or before the episode's end to the close of the h-th session after it (the end-date session never counted), less the Nifty 500's return over the same sessions, in per cent; N (closed episodes with every session held), the median, the quartiles (the inclusive method), the mean and the share above zero, with the first and last episode end as the sample. Below 8 episodes the row is `n_too_small`: N and the sample are kept, no figure. One more row per trigger and horizon gives the Nifty 500's own return. The Nifty 500 is its daily close from FinLit's index store (Redis `idx:px:NIF500`, else the long copy `idx:long:NIF500`, else `presets.history.ensure_bench` makes the copy with one FinEdge call); without it every figure is `n_too_small` and the snapshot says why | 14 |
| D87 | Event studies (Part 14b) | Events come from the stored items by token rules (no regex search), versioned (`RULE_VERSION`) and logged once in `world_event_log` (migration 206), which keeps them after the items are pruned at 180 days: US FDA warning letters and import alerts in a headline whose item Part 2's matcher linked to an Indian company of the Pharma sector (a letter or alert lifted, resolved, removed or closed out left out); tariff announcements in an official wire (USTR's releases, the White House's and USTR's Federal Register documents, the other official wires; anti-dumping and countervailing notices, OFAC and SEC filings left out); and guidance cuts by a global peer (a cut verb, then guidance, forecast or outlook with only words that describe it between them) linked by the matcher to an `xco:` company mapped to an Indian sector (`analogs.PEER_SECTORS`). The peer rule's precision is not yet checked against a hand-read set, so its figures carry that note (identification `unverified`; open). Day 0: the first Indian session whose 15:30 IST close is at or after the item's time (a date-only item: the session on or after its date). Abnormal return: the return less beta times the Nifty 500's, beta over the 120 sessions ending 10 before day 0 (at least 60). CAR over [0,+1], [0,+5] and [-1,+5]. Events of a kind on one entity within 5 sessions count once. Measured on: the named company and its sector (US FDA), every sector (tariffs), the mapped sector (peers). Per kind, entity and window: N, mean and median CAR, share positive, the exact two-sided sign test, and 200 placebo draws (100 in the server's reduced run) of one random non-event session per event (more than 6 sessions from any event of the kind on that series, so no placebo window overlaps an event's), seeded from the inputs hash, kind and entity; where fewer than 100 such sessions are left (events so frequent that little time lies away from them) no placebo share is given and the line says so. Below 8 events: `n_too_small`. Only items published and stored by the end of the as-of date (IST) count | 14 |
| D88 | Snapshots, the job and the read routes (Part 14b) | Migration 206: `analog_snapshots` (id `an-<as of>-<12 hex of the inputs hash>`, scope, status writing or complete, run id, inputs hash, counts, the series' and benchmark's sources), `analog_triggers`, `analog_stats`, `event_study_stats`, `event_study_events`; an UPDATE trigger refuses any change to their rows and to a complete snapshot; the same inputs give the same id, so a second run writes nothing new; the newest 15 are kept (always the newest full one); readers take the newest complete one. The task `analog-stats` runs on Part 24's offload path (`.github/workflows/offload-analog-stats.yml`), sent by the same weekday-night job as factor-betas, `impact-stats`, after it; when the runner does not deliver, the server computes the 35 sectors (no single companies, 100 placebo draws). Read routes `GET /api/world/analogs` and `GET /api/world/events`, gated exactly like `/api/world/betas` (403 `desk_closed` until the `world_desk` switch is on; administrators always), cached 10 minutes under the newest snapshot; every figure carries N, its sample, the snapshot's as-of date and the method, and one plain line: past co-movement, not a forecast, no causal words | 14, 24 |
| D89 | The brief's job and its times (Part 11) | One light job, `world-brief` (`refresh-world-brief --max-minutes 3`; priority 24, limit 8 minutes, 170 MB: the whole worker process peaked at 161 MB and 7.1 s on a local copy, the brief itself 0.34 s). Two editions a day, every day: the pre-open brief from 07:50 IST (MORNING window, `not_before` 07:50: after the sector job's last start at 07:30 and before NSE's 09:00 pre-open) and the evening wrap from 20:30 IST (AFTER_CLOSE window, `not_before` 20:30: after the flows job's evening run from 19:10 and the day's candles). The probe `world-brief` owes a morning edition until 15:30 IST (a busy or restarted server; built after 09:00 it is marked late) and an evening one until midnight; an edition already stored is kept unless the command is given `--force`. SLA 14 hours; freshness dataset `world_brief` (14 h, 30 h late). After the morning edition the job calls Part 23's `brief_done`, which releases the AI router's 20% reserve for the rest of each provider's day (D26). No outside request: FinLit's own tables only, plus at most one AI call per provider through the router. No other job's schedule, limit or retries changed | 11, 23 |
| D90 | What the brief says and where each figure comes from (Part 11) | FinLit's template (version `2026-12-10.1`, labelled "Automated brief"), every figure read by SQL with its source, delay and as-of time or day: GIFT Nifty as a market-implied level only while NSE IX's last trade is at most 15 minutes old (Part 7's rule, D59), with its gap to the Nifty 50's last close; otherwise FinLit's overnight India signal (Part 26) in its place, said plainly; the US close (a missing US session is named: a US holiday in the economic calendar, or "no US close stored for <day>"); India's funds and ADRs in New York; Asia (Part 7's screen); Brent, the rupee from FBIL's reference rate (series `usdinr_fbil`, at most 7 days old) and the US 10-year; FPI and DII net flows of the prior session (`flows_daily`, at most 5 days old, the source named: NSDL, NSE's same-day report or entered by the team); at most 5 stories of the last 12 hours (13 for the evening) ranked by Part 6's importance, each with its "how it reaches India" lines from Part 10's card; today's calendar (medium and high importance, Part 8) with its India angles; shipping-lane stress and the dollar gauge (Part 26); the Fed path odds as a dash with the reason and the Atlanta Fed's link (not stored in FinLit yet). The evening wrap: the Nifty 50 close from FinLit's index store, the advance-decline count and each NSE sector's median move from the day's candles (at least 5 companies a sector), Europe, Asia and the US, the flows, the day's stories and the calendar to the next weekday. A figure not held, or too old, is a dash with its reason, never a guess. Every line of FinLit's text passes Part 0's word check plus the brief's own: no opening call ("set to open higher", "gap-up", "positive start"), no forecast, no "will rise"; a line that fails is left out and recorded with the edition. Optional prose through the AI router's `brief` task (two or three sentences from the headline lines only, every number checked against them, then the same word check); anything refused or unanswered leaves the template edition complete; shown text is labelled "AI-assisted · Not reviewed" | 11, 0, 6, 7, 8, 10, 23, 26 |
| D91 | Weekends and NSE holidays (Part 11) | Both editions are built every day, so the brief never goes missing. A Saturday or Sunday edition is labelled a weekend edition and says India's market is closed; an NSE holiday is read from the economic calendar's India rows that name a holiday (entered by FinLit's editors from NSE's circular, or listed by Nasdaq), never guessed, and labelled the same way. On such a day the evening wrap says India's market was closed and shows no sector moves for it; GIFT Nifty falls back to the overnight signal when NSE IX is shut; the evening's calendar runs to the next weekday | 11, 8 |
| D92 | Who sees what (Part 11) | `GET /api/world/brief` (the newest edition) and `?date=&edition=` (a stored one) sit behind the `world_desk` switch like the rest of the Global Desk: 403 `desk_closed` while it is off, administrators always, 401 for a visitor. Every signed-in member gets the headline version: one line per part with its sources and as-of, the edition's day and label, and the last 14 editions. Gold and Platinum (tier gold) and administrators get the full edition: every figure, the stories with how each reaches India, the calendar's India angles and the AI-assisted summary. The rest is cut on the server, never sent. Cached in Redis per version for 10 minutes (private, Vary Cookie); the page is kept out of search (`world/brief` in `seo.PRIVATE`). The Dashboard card "India pre-open brief" (step 3, The market) shows the newest edition's first four lines with their sources and links to `/world/brief`; it is left out while the desk is closed to the reader and gives the reason in one line when no edition is stored yet | 11, 6 |
| D93 | Which sectors the heat map uses (Part 17) | NSE's 22 sectors (Part 9's channel sectors), in NSE's code order and grouped under their macro sectors, not the 35 FinLit sectors of 14a and 14b: every input of a cell already speaks NSE's taxonomy (Part 9's rules are written on NSE sectors, industries and basic industries, and an industry's or basic industry's rule counts for the sector above it; Part 6's desk filters stories by NSE sector; Sector Pulse's Sectors view keeps one group per NSE sector), so the grid needs no mapping for its coverage, its mechanism lines or its breadth. 14a's factor statistics are on the 35 FinLit sectors; each NSE sector reads them through the FinLit sector that holds most of its classified companies (`company_classification` x the open primary `company_sector_mapping`, worked out on request; ties to the lower code), named in the cell's data. The analog explorer stays on 14b's 35 FinLit sectors (its figures exist only there), ordered by `sector_master.sort_order`, the Nifty 500's own row first. Columns: the drivers active in the window, in the driver library's order. Neither rows nor columns are ever ordered by a figure | 17 |
| D94 | What a cell's intensity is (Part 17) | 0 to 100, attention and movement, never direction, two parts shown separately. Coverage, up to 70: the stories Part 10 matched to the driver in the window (`story_drivers` at the card's 0.6), each weighted by its Part 6 importance (out of 100) x its match score x the strongest linking rule (direct 1, clear 0.75, indirect 0.5) x 1.5 when the story itself names that NSE sector; 70 x (1 - exp(-sum / K)), K 1 for 24 hours and 3 for 7 days, so a few strong stories fill it and more add less. Market move, up to 30: the driver's 14a series (crude oil and OPEC: Brent; gold; US yields: the 10-year; the Fed: the 2-year; the broad dollar; the rupee; shipping chokepoints: the shipping-lane stress gauge), its latest figure against the one before (24 h) or the last on or before 7 days earlier (7 d), as a multiple of the median such move over the past year (at least 20 moves), 30 x min(1, size / 2), counted in full when 14a's 250-session figure for the crosswalked FinLit sector has a t of 2 or more, at half below that, not at all without a figure; a figure older than the window (4 days for 24 h, 7 for 7 d) adds nothing and says so. A cell exists only where an active Part 9 rule links the driver to the sector; a blank says there is no rule. A driver is active with at least one matched story in the window or a fresh move of at least 1.5 times its usual size. The legend: five steps of 20, one blue hue light to dark, chosen per theme and validated | 17 |
| D95 | A cell opens the desk on its stories (Part 17) | Two desk filters in the address and on `/api/world/stories` and `/counts`: `tagged=` (Part 10's matched drivers, at 0.6) and `reach=` (the NSE sector codes a story's matched drivers reach through Part 9's active rules), each a comma list like the other filters, with their chips and counts. A cell links to `/world?tagged=<driver>&reach=<sector>&hours=24`, which lists exactly the cell's stories; the 7-day map links with `hours=72`, the most the desk holds (the cell's own list shows the older stories). The desk's shared base copy now carries the tag job's generation too (`world:desk:base:v2`), so a new tag run reaches the filter within the minute | 17, 6, 10 |
| D96 | Serving, gating and the explorer (Part 17) | `GET /api/world/sector-heat?window=24h|7d`: first the Global Desk gate (403 `desk_closed` while the `world_desk` switch is off; administrators always), then the Gold tier like Sector Pulse and Sector Rotation (403 `plan_required`, plan gold: the Gold and Platinum plans, administrators); the page shows Sector Pulse's lock card (`SectorLocked`) and never asks for the readings below Gold. Computed on request, no job and no migration; one Redis copy per window for 5 minutes under the tag job's and the clusterer's generations (each run that stores tags or stories retires it), the newest 14a snapshot and the hour; sent privately (a minute in the browser once the desk is open, never stored for an administrator while it is closed). The explorer reuses 14b's `/api/world/analogs` and `/api/world/events`, extended with each row's `order` (sector_master) and, for a trigger, `coverage`: GDELT's daily article counts for its driver (Part 5's `world_coverage_daily`) over each episode's dates where FinLit holds them, or why not (cache key v2). Chokepoint analogs are open: 14b has no chokepoint trigger yet | 17, 14, 5 |
| D97 | Event types by rules first (Part 15) | `world/classify_data.py` (version 2026-12-10.1) holds FinLit's own rules for about 60 of Part 2's 74 event types: per type a "sure" pattern (the headline reports that event) and a "cue" pattern (it may), an order of precedence when two types match (central-bank guidance before the rate decision, earnings before the order win, and so on), and patterns for previews and explainers ("how the Fed's hike will affect..."), routine price lists (today's gold rate), sport and other non-market uses of a word ("gold medal", "Asian Games"). A sure match settles the story (method `rules`); a cue, a preview, a market-move headline with another sure type, or no match at all goes to the router (D98). Linked names pass Part 2's matcher and then `keep_links`, which drops the currency read from a ₹, Rs or $ amount, gold in sport, "oil firm" as crude oil, "power grid" as the company and "Khelo India" as the country. On the gold set the rules decide 215 of 300 stories, all 215 right; they were written while reading this set, so that figure is in-sample (the router's 85 are measured as recorded, D103) | 15 |
| D98 | The router's `classify` task and entity candidates (Part 15) | The stories the rules leave go to Part 23's router, task `classify`, 25 to a call, temperature 0, JSON only, under a strict schema: each story's type must be one of the 74 codes or "none", its entities a list of ids, its confidence high, medium or low; an answer that breaks the schema is refused and the router tries the next provider (twice at most, then facts only). The prompt lists, for each story, only the ids Part 2's matcher found in that headline (its candidates, with names); any other id in an answer is dropped, counted in `story_events.dropped` and in the run, and never stored as a link. When the router cannot be asked (no provider, the kill switch, the cap, Redis down) the story keeps the rules' best reading as `rules-only`, is tried again on the next runs (at most 3 tries) and the run says why | 15, 2, 23 |
| D99 | The fields and the importance gate (Part 15) | `story_events` (migration 216), one row per story: type and family, actors (companies, central banks, bodies, people), places, subjects (commodities, currencies, factors, sectors), the driver's factor, magnitude (the figure in the headline, and the factor's last move in standard deviations of its previous 250 sessions from FinLit's own series through Part 14's `known_series`, none when stale beyond 5 days or under 60 observations), scheduled (the types that come from a calendar), novelty (new, follow-up: the same type and actor in the last 72 hours, preview) and India relevance (0.7 with an Indian company named, 0.6 with India named, else Part 10's driver score). The gate: relevance at least 0.6, and (a factor move of at least 1.5 standard deviations, or a priority event type of Part 2, or a listed company named). Top tier, reviewed before readers see it (D102): a move of at least 2 standard deviations or a desk importance (Part 6's score) of at least 55. The thresholds are recorded with each row (`gate`), so a later change never rewrites an old reading | 15, 6, 14 |
| D100 | The card's evidence and its checks (Part 15) | Only a gated story gets a card, at most 6 a run, a new one only when its type changes or its story changes after 12 hours. The evidence (ids R, S, X): up to 6 channel rules of Part 9 for its tagged drivers, strongest first, each with the direction this move gives it (from the factor's own sign, else the headline's words, else the rule's own move); for each rule's sector Part 14's co-movement (250 sessions), the analog for the matching trigger and the event study for the event's kind, each as Part 14's own line; and up to 6 disclosed facts of Part 13 (the companies the story names, then the largest of each sector with a fact of the driver's kinds). Through the router's `impact_card` task, each sentence must cite its rule (a company line its fact and its rule), use only ids offered, keep the rule's direction for this move, carry no figure (names with digits allowed) and no causal or forecast word, and pass Part 0's advice-word check; a line that fails is dropped. A direction against the rule, or no line left, makes the card "Insufficient evidence" and readers keep the v1 card. Figures on the card come only from the evidence lines (SQL), never from the model; the linter runs on every string of the finished card | 15, 9, 13, 14 |
| D101 | Confidence tiers and their criteria (Part 15) | Per sector line: High, a direct link in FinLit's rules and the sector moved with the driver's series in the rule's direction over the last 250 sessions (t of at least 2) with that sign in at least 4 of 5 blocks; Medium, the rule plus one agreeing figure (that co-movement, at least 8 past episodes with a median in the rule's direction, or a disclosed fact of a company in the sector); Low, the rule alone. A figure against the rule never raises a tier; a mixed rule agrees with no figure. The card's tier is its lowest line's. The criteria are printed on every card | 15, 14 |
| D102 | The audit table, statuses and review (Part 15) | `impact_cards` (migration 216): story and version, engine version, provider, prompt hash (16 hex), evidence ids and the evidence itself, the answer, the output, the linter's result, tier, status and reason, reviewer, review time and reason, calls and tokens. Statuses: published (shown, "AI-assisted · not reviewed"), review (top tier, waiting; readers see v1), approved ("AI-assisted · reviewed"), rejected (never shown; a reason of at least a few words required), insufficient (the notice above v1), lint_failed (never shown). A trigger keeps the content unchanged, lets a waiting card be approved or rejected once and refuses deletes younger than 400 days. Console > Impact cards holds the queue (top tier first, oldest first), each card as a reader would see it with its ids, provider, prompt hash and linter result; every approve, reject and kill-switch change is in the audit log | 15 |
| D103 | Spend, the kill switch and who sees what (Part 15) | The engine's own guard on top of the router's quotas: at most 40 classify calls and 60 card calls a day (IST; `WORLD_V2_CLASSIFY_CAP`, `WORLD_V2_CARD_CAP` in the server's environment), 2 and 6 a run, counted in Redis before each call; the kill switch (`world:v2:kill`, Console > Impact cards) stops every call at once; Redis down means no call (fail closed). The job carries on by rules and is `waiting` with the reason, never failed. Readers: v2 rides in `v2` of `GET /api/world/stories/{id}/impact`, gated like every world route (403 `desk_closed` until `world_desk` is on; administrators always). Free and Mutual Fund + ETF see the event, the sector lines, tiers and criteria; Equity Portfolio and Combined add the company rows (the disclosed fact and its filing link); Gold and Platinum add the evidence detail (the figures each line cites and the full evidence list). A locked part names the plans that open it. No v2 card: the v1 card exactly as before | 15, 10 |
| D104 | Proof on the gold set, migration 216 and the job (Part 15) | CI holds, with recorded answers and no live call: `gold_events.txt` labels the event type of all 300 gold-set stories; `gold_classify.json` records the classify answers for the 85 the rules send on (written by the building session, not by a live provider: 8 disagree with the label, 4 carry an id that was not offered); `tests/fixtures/world/impact_v2/cards.json.gz` holds 200 card cases with faults planted on purpose. Measured: event-type accuracy 0.977 (293 of 300; the router's share 78 of 85), entity-link precision 0.993 and recall 0.980, 200 cards with zero uncited claims and zero linter escapes, every planted fault caught. Floors in `gold.FLOORS` (and the nightly world-gold run): events 0.95, links 0.97, cards 1.0 and 1.0; the plan's own bar is 0.85 and 0.95. Migration 216 (the number the coordinator assigned). The job `world-classify` (`refresh-world-classify --max-minutes 4`, every 30 minutes, light, priority 26, limit 8 minutes, 180 MB, SLA 2 h, freshness lane `world_events`). `python -m finlit.worker world-classify-record` replaces the recorded classify answers with a live provider's through the router | 15, 12 |
| D105 | One wording checker for the whole desk (Part 16) | `backend/finlit/world/wording.py` holds every wording rule of the Global Desk, each moved word for word from the part that wrote it, so no rule is looser than before (the union is the floor): Part 0's advice words and allowances and its tip list (`finlit/wording.py` is now a shim over it), Part 4's desk tip list, Part 11's opening calls, forecasts and its "not a forecast" mask, Parts 14a/14b/17's causal words, Part 15's model-sentence causal words, Part 17's ranking words, and the frontend's bare-word list (`frontend/src/lib/worldWording.ts`, held equal by the test). New for every desk string: ranking words ("most impacted", "best placed", "winners", "losers", top sectors, expected gain or return) and the opening-call and "will rise" forms, with a mask for the desk's own caveats ("does not say the event will move any price"); calls to act ("act now", "don't miss") for Part 19's alerts. Profiles pick the rules per surface: desk, brief (Part 11's rule exactly, plus ranking), stats, sector_heat, model, alert, strict. The AI router checks AI text with the profile its task names (`Spec.wording_profile`; the brief's is "brief"). D5's labels are fixed in one place ("AI-assisted · not reviewed", "AI-assisted · reviewed", "Computed by FinLit", "Automated brief"); rows stored with "AI-assisted · Not reviewed" are shown with the fixed label. `tests/test_world_wording.py` walks every string constant and template of `finlit/world/` and every string and JSX text of the world pages, components and libraries (and the Console's world tabs, and the Dashboard's world card) and fails on any hit; two AI instructions that name the forbidden words, and one tagger phrase, are listed as exempt with the reason. The fixed disclaimer "Information only, not investment advice." has one source on each side (`FIXED_DISCLAIMER` in `frontend/src/lib/pageDisclaimer.ts`, `DISCLAIMER` in `world/wording.py`); every world page prints its own line through `withFixed()`, which ends it with the fixed sentence once. No new legal wording | 0, 4, 11, 14, 15, 17 |
| D106 | `world_company_stats` and what it gates (Part 16) | Off by default (migration 214); while off, company-level statistics are left out for members and visitors, administrators still see them: Part 14a's per-company betas (`/api/world/betas?entity=stock:...` answers with no rows and the reason), Part 14b's pooled "named companies" rows and each company's own event figures in `/api/world/events` (the event's date, headline and source stay; its beta and CARs are blank with the reason), and the company rows of the statistics parts still to come (Part 18 calls `flags.company_stats_shown()`). Sector figures are never behind it. Part 15's "companies with disclosed exposure" and Part 13's exposure page are not gated: they quote a figure the company itself disclosed, with the filing link, which is a cited fact and not a statistic FinLit estimated; holding them back would hide the source of a card's company line. Part 17's sector heat has no company rows | 14, 14b, 13, 15, 17, 18 |
| D107 | `world_public_metrics` and `world_alerts` (Part 16) | Both off by default. `world_public_metrics` covers new public figures about the desk itself: today Part 15's impact engine v2 scores on the gold set (event types, entity links after v2, impact cards: the parts of `gold.FLOORS` beyond Part 12's three), left out of `/api/world/methodology` and `/world/methodology` while off (an administrator's answer carries them, marked, with `private, no-store`); it never hides what was public before: the world markets screen, the gauges, Part 12's three gold-set scores and the sources. `world_alerts` is Part 19's: `flags.alerts_released()` is the check before an alert is sent or shown, `flags.alert_problems()` its wording check (the "alert" profile). Every switch is in Console > Data health > Feature switches and Console > World health > Release switches, with a plain line of what it releases; their state is in `/api/jobs/status` (`worldFlags`) and `/api/world/status` (`flags`, as this caller sees them) | 12, 15, 19 |
| D108 | How long the desk keeps its records (Part 16) | Audit rows 400 days: `impact_cards` (the period its trigger already allows), the AI router's stored answers for world tasks (`ai_cards` rows keyed `story:` or `wire:`), `world_gold_runs`, `world_briefs`. Run logs 90 days: `world_classify_runs`, `ai_canary_runs`. Never deleted, whatever the age: the card a story shows now (its newest published or approved card) and every card waiting for review; the stored answer of a story's current version and of a wire item still held; the newest gold and classify run, each provider's newest canary run and the newest morning and evening brief. Enforced in the world-gold job's housekeeping step (21:40 IST, rules only, outside the sector job's 03:30-07:30 morning hours and before its Saturday 23:00 start), 5,000 rows a batch, at most 4 batches a table a night, every statement under 30 seconds; one table's failure is reported and the rest go on, and the job's own status stays the gold check's. The per-run deletes in world-classify and world-gold moved into it. Last night's result is in Console > World health and the job's run record | 11, 12, 15, 23 |
| D109 | The market gate and the government filter (task #646) | The owner, 10 Dec 2026: "We only want that the news that affects the market ... most of the government portal related news is there ... that should be not be there." A story is on the desk only when it moves a market FinLit can name AND reaches at least one Indian sector or listed share. `world/market_gate.py` `decide()` gives every story one decision with its reason in plain words, read in this order (rules in `world/gate_data.py`, versioned, `VERSION` 2026-12-11.2): (1) a routine notice read from the lead headline (31 kinds: a visit, a ceremony, an award, an appointment, a greeting, a speech, a scheme or MoU without a money figure, culture and sport, enforcement paperwork, a press release or 8-K of a company that is not a global peer, crypto, explainers, opinion pieces, analyst calls, stock lists, quote pages, chart-reading notes, consumer items ...) is left out; 21 of them always, the others unless the story also reports a market event; (2) kept when it matches a world driver of Part 10 that has a Part 9 channel rule into Indian sectors (the geopolitical and AI capex drivers only beside a market or spending word, `GEO_MARKET_WORDS`, `AI_MARKET_WORDS`); (3) kept when it reports one of 30 market events (a rate decision, inflation, growth, jobs or trade data, a budget step, a tariff or trade measure, sanctions, OPEC+, a supply shock or commodity move, a market move, an Indian regulator's rule, a drug-regulator action, a default, a currency intervention, an Indian listing or index change, an Indian sector's share move or a rotation between Indian sectors, a conflict where oil, trade or defence is at stake, China's economic policy, AI spending ...) whose drivers or sector words reach Indian sectors; (4) kept when it names an Indian listed company, or one of 80 global peers mapped to Indian sectors with a result, guidance, output or a sized share move in the headline (a deal, a stake, a contract, a bid, deliveries or a plant only beside a figure or a move word); (5) otherwise left out: "no market link". The decision is worked out when the desk's shared copy is built (`stories_view.collect`, a minute in Redis), so a rule change applies at the next read: no job, no migration. It is applied everywhere the desk shows stories: `/api/world/stories`, `/counts` and its facets, `/api/world/wire` (each item on its own headline, with its story's drivers), Part 11's brief (its top stories), Part 17's sector heat (only kept stories add to a cell), the FinLit AI page reader (it reads `/api/world/stories`), and Console > World sources > "Not market-moving (last 48 h)" (`GET /api/world/admin/gate`: kept and left out by lead source and by reason, each left-out story with its reason). A left-out story keeps its page (`/api/world/stories/{id}` answers with the reason), so an old link still works. **How it relates to Part 15's gate (D97-D99):** this gate decides what the desk SHOWS; Part 15's `classify.gate` decides which shown stories get an AI impact card. They share one notion of importance: Part 15 reads the desk's v2 score (`classify.desk_reading`, D111; its top-tier line of 55 is the desk's High) and never gates a story the market gate left out (reason "not on the desk: ..."). Twenty of the gate's 30 event codes are Part 15's own types; the other ten map to Part 15's nearest type (`gate_data.PART15_TYPE`), carried as `event.type` on the decision. Measured on the real 48 hours of 10 Dec 2026 (`docs/tasks/646-sample.md`): kept precision 0.935 (N=108) and wrongly left out 0.036 (N=112) on the tuned sample; gold recall 1.000 (161 driver-labelled India stories) | 6, 3, 4, 10, 11, 15, 17 |
| D110 | Narrowing the catch-all sources at the source (task #646) | Where a source says what an item is, the wire stores only the kinds that move markets (`world/narrow.py`, applied in `wire.store_items`); the others are counted per day and reason in Redis (`world:narrow:{day}`) and named in the job's detail line ("N left out by the source rule"), never stored. PIB: the economic ministries, the Cabinet and NITI Aayog (whole-word match on the ministry the release page names; a release whose ministry is unknown is stored and the gate judges it). EU Press Corner: trade, customs, competition (mergers, State aid), the economy and finance, industry, energy and climate, tax, digital and transport, from the policy areas the RSS gives (`feeds.parse` keeps them). SEC 8-K and the press wires (PR Newswire, GlobeNewswire, Business Wire): only filings and releases of a mapped global peer. GOV.UK (HM Treasury and the Department for Business and Trade) and the Federal Register (the White House, USTR, Commerce BIS and ITA, the ITC and OFAC) were already narrowed in their addresses and are unchanged: FDA and Energy were not added (the FDA's Federal Register documents are guidance and comment notices, not the import alerts that reach Indian pharma; Energy's are mostly efficiency rules), and "significant documents only" was not applied, because it would also cut US anti-dumping notices on Indian goods, which the gate keeps. Headline wording is judged on read by D109, never here, so nothing a later rule wants is lost for good. The register rows say what each source now stores | 3, 22 |
| D111 | Importance v2 (task #646; supersedes D69) | Out of 100, worked out on read by `desk.importance`, five parts each shown to the reader: India reach, up to 35: 35 x (1 - e^(-sum / 2.75)), where the sum is each reached sector's link weight (a driver's rule strength 1, 0.75 or 0.5; an event's sector 0.75; a named company's sector 1; a global peer's sector 0.75) plus 0.5 for each named listed share (at most 3): one direct sector 10.7, three 23.2, six 31.1; market move, up to 20: the event's power (`gate_data.MOVE_POWER`, 0.6 to 1.0; a driver alone 0.6 x its match score; a company's own news 0.5), plus 0.2 when the headline sizes the move, capped at 1; coverage, up to 25: 25 x ln(1 + outlets) / ln(13) (1 outlet 6.8, 3 outlets 13.5, 6 outlets 19.0, 12 or more 25); recency, up to 10, halving every 6 hours; official, 10, only for an official release that itself reports a market event (a rate decision, data, a tariff, a rule), never for being official. High from 55, Medium from 30, Low below (the labels and dots unchanged). The weights are held by `tests/test_world_market_gate.py` (one direct sector, a 0.6 move, 2 outlets, 6 hours old: reach 10.7, move 12.0, coverage 10.7, recency 5.0, official 0, Medium). A story the gate left out has no score on the feed. Open: on the 48 hours of 10 Dec, 123 of the 360 kept stories (34%) were High, single-outlet stories included; the High line is to be calibrated on live data once the desk is open | 6, 15 |
| D112 | Global first, and the sectors and shares on every row (task #646) | "In the global [desk] there should be the global news ... by which we can understand which sector can be affected ... which shares could be affected." Each story carries `scope`: "domestic" when India is the only place it is about, else "global". On the World tab the feed ranks by level, then a global story before a domestic one of the same level, then the score; the India tab and every filter keep level then score. Every row shows the Indian sectors and listed shares the story reaches (`Reaches` in `components/world/ReadingPane.tsx`: 3 of each on a row with "+N more"), each a link: a sector to its Sector Pulse page where FinLit has one, else the desk filtered on that sector (`reach=`); a share to its company page. The reading pane lists all of them under "Reaches in India", each with how it is reached ("through the world driver Crude oil", "through the event: tariff or trade measure", "named company ...", "through the global peer Nvidia"), and "Why it is on the desk" with the gate's reason. A story that reaches nothing is not on the feed. The footer's note says how importance is worked out and that only market-moving world news is on the desk. Open: the desk's one-line `DESK_LINE` still says "official releases first" (left as the brief asked; the PageHeader lines were not edited) | 6 |
| D113 | Where Global links sit and what a closed desk shows (Part 18) | A block, not a new tab or section: on the company report inside section 15 (Economy and sector), after the macro outlook, so the report's section list (the final design pack's) is unchanged; on an industry or sector page before its disclaimer; on a fund page under its holdings (Portfolio tab); on an ETF page under its holdings. While the Global Desk is closed to the reader (members until the owner turns `world_desk` on) the block is hidden entirely, not replaced by a closed line: the page shows nothing it cannot fill, and the closed state is already explained on the desk itself and on the Dashboard card, which hides the same way (D92). Administrators see it with an "Administrators only" chip. `components/world/GlobalLinksSlot.tsx` reads the desk status (already cached by every page that shows the menu) and only then loads the block's own code (React.lazy, a separate 13 KB file) and asks its route; on the company report it sits inside the section's Defer, so nothing is asked until the reader reaches section 15, and an error stays inside its own ErrorBoundary | 6, 16, 17 |
| D114 | The routes, the cache and the plan cuts (Part 18) | `GET /api/world/links/stock/{symbol}`, `/links/sector/{slug}?show=sectors`, `/links/fund/{code}`, `/links/etf/{symbol}` (the plan's `/api/stocks/{SYM}/global` names moved under `/api/world/` so every Global Desk read keeps one gate, one header rule and one cache family): `desk_gate` first (403 `desk_closed`), then the page's own plan check, then 404 for an unknown name. One full view per page is built and kept in Redis for 5 minutes under the tag job's, the clusterer's and the exposure store's generations, the newest 14a and 14b snapshots and the hour, and cut per reader: Free and the Mutual Fund + ETF plan see the sector part (rules, active and quiet drivers, stories reaching the company's sector, industry or basic industry, industry defaults); the Equity Portfolio and Combined plans add stories that name the company, links through its accepted filing figures and the figures themselves; Gold adds Part 17's 7-day sector heat and FinLit's sector statistics (14a co-movement, 14b analogs); Platinum adds company statistics (14a stock betas, 14b event CARs) only while `flags.company_stats_shown()` is on, otherwise the held reason (D106). Every cut part is replaced by its lock line with "See the plans"; prices are never copied (the lines come from `ent.part_of`, which reads the plan names) | 6, 13, 14, 14b, 15, 16, 17 |
| D115 | How a fund is linked (Part 18) | Through its latest monthly portfolio in `disclosure_portfolios` (the plan named `mf_holdings` and `mf_industry`, which hold no per-holding NSE place): each equity holding is placed by its sector and industry and, for a listed Indian share, its basic industry from `company_classification`; a channel rule on any of those reaches it. Each active driver shows the share of the fund's weight it reaches, the largest holdings it reaches with their route, and the share in companies with an accepted figure of the kind the driver touches. The coverage line says plainly what share is covered: placed Indian shares, shares listed abroad, shares FinLit cannot place yet, and bonds, cash and other assets (which channel rules do not cover). Drivers stay in the library's order, never sorted by a figure. Gate: the Mutual Fund + ETF area (MF + ETF, Combined, Gold, Platinum) and administrators; others get 403 `plan_required` with the plans | 9, 15 |
| D116 | Sector pages and how stories are linked (Part 18) | A Sector Pulse group (industry view, or the Sectors view with `show=sectors`) is reached by a rule on its sector, any industry or basic industry inside it, or the sector above it; its figures are the accepted filing figures of its companies, largest companies first. Gate: the Gold tier, as Sector Pulse itself. A story is linked in one of three ways, each labelled: "Names the company" (the story's matched entities hold `co:SYMBOL`), "Linked through a filing" (an accepted figure of a type that the story's driver touches, quoted with its source, year and page) and "Linked through a channel rule" (a Part 9 rule reaches the page's place), only from the last 7 days, newest first. Part 15's impact card lines are added only from approved or published cards. No price move is ever explained; "Exposure, not a forecast" heads every block | 9, 10, 13, 15, 17 |
| D117 | Saved feeds and the plan's number (Part 19) | A saved feed is the desk's own address under a name the member gives (1 to 60 characters, one name once per member, any case): every Part 6 filter (market, corporate activity, country, outlet, driver, Indian sector, language, matched driver and reach, importance, official only, search, the time window, an instrument), plus "My watchlists" (`wl=1`) and the new "My holdings" (`hold=1`), which carry no symbols: the desk sends the member's own symbols when it shows the feed, and the job reads them from the member's lists when it matches. `alerts.normalize_feed()` keeps only what `desk.parse()` accepts. The Save button and the saved-feed picker sit in the desk's tools row (members only); `/world/alerts` lists, renames, deletes (a second press confirms) and switches each feed's alerts. How many a member keeps follows the placement table: Free 1, Mutual Fund + ETF 3, Equity Portfolio 3, the combined plan 5, Gold 10, Platinum 25 (`entitlements.WORLD_FEEDS_BY_PLAN`); a full plan answers 403 `feeds_full` with the line "Your plan keeps n saved feeds. Delete one to save another, or see the plans." Feeds saved before a plan change are kept and keep working; only a new save is counted. This also closes D72's "a holdings filter waits for the portfolio's own route": the holdings chip reads the shares still held in the equity portfolio (first in, first out, as `swot/data.py open_lots`) | 6, 18 |
| D118 | What sends an alert, and how often (Part 19) | Only a new story (first reported in the last 6 hours, so switching alerts on sends no backlog) that the market gate keeps: `alerts.story_is_market_moving()` reads the gate's own decision on the story (`market.kept`, task #646) and, on a base without the gate, the desk's measure (Part 6 importance medium or high, scored at the story's own latest report, and a reach to India: a driver tag, a Part 10 reach, an NSE sector or a company it names). Then `flags.alerts_released()` (switch `world_alerts`, off by default) and `flags.alert_problems()` (the "alert" wording profile) on the title and the text; a text that fails is stored as withheld with the reason and never shown. What it reaches, in Part 18's labelled ways: a saved feed with its alerts on (every plan), when the story passes the feed's filters; a holding or watchlist stock during the day on Gold and Platinum (the placement table's "Intraday") when the story's reports name the company, its driver touches a figure the company states in its own report (Part 13, accepted figures only) or a Part 9 channel rule of direct strength reaches its basic industry, industry or sector; weaker rule links and the other plans' holdings wait for the digest. One alert a story a member, however often the story is updated (unique `(user_id, story_id)`); quiet hours in IST (22:00 to 07:00 by default, the member's choice): an alert is queued and sent when they end, or left to the digest once the story is 12 hours old; a daily number (3, 5 or 10; 5 by default) after which alerts are kept as "capped" for the digest. Each alert is a fixed template filled from the story and the link ("A medium-importance story about Crude oil touches 2 of your holdings. Asian Paints Ltd, crude oil: linked through raw materials priced off crude oil, share of raw materials: 38% (... p. 112). ... Exposure, not a forecast."); no AI writes it. Delivery: the in-site bell (`notifications`, kind `world`) and `/world/alerts`; e-mail only when the member turns it on, at most one bundled mail a member a run, through the designed mail and the e-mail check, to a confirmed address with an active contact. The plan's `world_alert_rules` table is `world_alert_prefs` (one row a member) plus each feed's own alert switch | 6, 13, 16, 18 |
| D119 | The exposure digest (Part 19) | Daily, the 24 hours to 21:00 IST, built from 21:00 once Part 11's evening wrap of the day is stored, or from 21:45 without it; weekly on Sunday, the 7 days to 21:00. Each edition lists the period's market-moving stories that reached the member's holdings and watchlist stocks (the Equity Portfolio area: Equity Portfolio, the combined plan, Gold, Platinum), funds (the Mutual Fund + ETF area: through the fund's latest monthly portfolio, Part 18's roll-up, with the share of weight reached) and saved feeds (every plan), grouped by holding, watchlist stock, fund and feed (alphabetical, newest story first, at most 6 a group, 40 an edition), then by driver with the driver's "How this reaches India" line, the method and the disclaimer. Stored once a member and period (`world_digests`, unique `(user_id, period, period_start)`) for each member who turned that edition on (both are off until the member chooses them, under Preferences or on the account page's card); an edition with stories sends a bell notice, and an e-mail when the member turns that on too; an edition with no story is kept with its plain line ("No market-moving world story reached ...") and sends nothing. `/world/digest` shows the stored editions and a live view of the last 24 hours or 7 days (`/api/world/digest/preview`); the page and each plan's missing part say what the plan opens, never "locked" without the reason | 11, 18 |
| D120 | The world-alerts job, the routes and the gates (Part 19) | Job `world-alerts` (`refresh-world-alerts --max-minutes 3`): every 10 minutes, all day, limit 6 minutes, priority 28, about 170 MB, SLA 1 hour, no catch-up. It runs and completes every run whatever the switches: while `world_desk` or `world_alerts` is off it records a held run ("held: world_alerts off") and does its own housekeeping only (run rows 90 days, alerts and digests 400 days). Its last run is in `/api/jobs/status` (`worldAlerts`; counts for administrators only). Routes, all `private, no-store`: `GET/POST /api/world/feeds`, `PATCH/DELETE /api/world/feeds/{id}` (signed in, then the desk gate); `GET /api/world/alerts`, `GET/PUT /api/world/alerts/prefs`, `GET /api/world/digests`, `/digests/{id}`, `/digest/preview` (signed in, the desk gate, then 403 `alerts_closed` while `world_alerts` is off; administrators preview). Pages `/world/alerts` (Alerts, Saved feeds, Preferences) and `/world/digest`, both in `seo.py` PRIVATE; the account page shows a Global Desk alerts card only while both switches are on. Migration 225 (`world_saved_feeds`, `world_alert_prefs`, `world_member_alerts`, `world_digests`, `world_alert_runs`) | 6, 16 |
| D121 | The desk's tools in FinLit AI, and a closed desk (Part 20) | Seven read-only tools in `ask/world.py`, each over a desk route the site already serves, read in-process as the member (FinLit AI) or as a visitor (MCP), so every plan gate, cache and switch is the route's own: `get_world_stories`, `get_world_story` (with its impact card), `get_world_driver`, `get_sector_heat`, `get_world_analogs`, `get_world_brief`, `get_global_links`. No outside call at answer time. They are offered only while the desk is open to the reader (`world_desk` on, or an administrator): the closed tool list is byte for byte the earlier one (its `TOOLS_SHA256` and the provider's prompt cache are unchanged), the open list adds the seven in a fixed order. A desk tool called by name while the desk is closed answers the desk's own closed line. A question asked on a desk page, or one naming a desk subject, has the right tool read first, as page questions already are | 20 |
| D122 | Pre-answered story questions (Part 20) | `GET /api/world/stories/{id}/questions`: up to five questions about one story (how it reaches India, which sectors and through which channel, the driver behind it, the evidence behind the card, who reported it and when), answered at once from the story and its Part 10/15 card, with the desk page each answer comes from. No AI writes them and none is counted (D4: every plan, visitors too once the desk is open). Each line passes Part 16's desk checker or is left out; a line from Part 15's AI text keeps "AI-assisted · not reviewed". Open like the story itself (desk gate, administrators always), Redis 60 s, `Cache-Control: private` | 20 |
| D123 | FinLit AI opened from a desk page (Part 20) | The reading pane and the story page show "Ask FinLit AI about this story" (its pre-answered questions and "Ask your own question"); sector heat, a driver card and the Global links block show "Ask FinLit AI about ...". The panel then names its subject, lists its questions, and sends the subject's page with a written question, so the server reads the desk first. The subject is kept only while the reader stays on the page it was opened from. A written question is an ordinary FinLit AI question: the same quota and the same plan allowances (D4), no new counter | 20 |
| D124 | Labels, the checker and MCP (Part 20) | A written answer that read the desk carries "AI-assisted · not reviewed" (D5) in its done event, in its cached copy and as a chip under the answer; it is checked whole with Part 16's desk profile and the label check, and a failing answer is withheld (the stream ends `withheld`, the desk's links stay). Figures in the answer that none of the reads hold are found by the grounding check (tested on the question set). FinLit's MCP server lists the same seven tools, marked read-only, only while the desk is open (and names them in `/.well-known/mcp.json` only then); same envelope, per-key rate limits and call counter; a closed desk answers the closed line as an error result | 20 |
| D125 | The desktop workspace (Part 21) | `/world` on a desktop is one workspace: the markets strip on top, then the feed, the reading pane and a rail with the calendar, sector heat, the tone sparkline and the brief. Each panel reuses its own component and hook (`components/world/*`, `Sparkline.tsx`) and keeps its own gate and plan check: markets and tone are public, the calendar, drivers and brief follow the desk gate, sector heat answers `plan_required` below Gold as before; a refused panel says why in its own box. Every plan sees the same layout; no gate is widened and no `world_*` switch changes. The feed and the rail can be resized by dragging or with the arrow keys (Home or a double-click puts them back); the sizes and the density (comfortable or compact) are kept in the reader's browser (`localStorage`, every read and write in try/catch, a blocked store falls back to the defaults). Dark mode is the site's own theme, switched from the workspace bar too | 21 |
| D126 | The phone World hub (Part 21) | At 768 px or narrower `/world` is a hub with five bottom tabs: Desk, Markets, Calendar, Drivers, Brief (`?panel=` keeps the tab in the address, so back and a shared link work). Every panel is one column; no two-column grid is squeezed onto a phone. The tab bar sits above the site's own bottom bar (`--ui-bar-h`) and the safe area, stops at the end of the hub (it never covers the disclaimer or the footer), and the Tools button moves up above it | 21 |
| D127 | Keyboard shortcuts (Part 21) | `?` opens the shortcut list (a dialog, Esc closes it and focus stays inside). j/k move through the stories, o or Enter opens one, / goes to the desk's search, g then m, c, d or b jumps to markets, calendar, the desk or the brief (within 1.5 s). Keys are ignored while the reader types in a field, and while the list is open. The desk listens first and stops `/` there, so the site's own search box (`/` elsewhere, Ctrl or Cmd K everywhere) does not open on top of it; no other site shortcut is taken | 21 |
| D128 | The `world_i18n` table (Part 21) | Migration 232 (231 was the highest on main): `world_i18n(key, lang, text, source, updated_at)`, key and language checked, `hi` only for now, seeded by hand with Hindi for every one of FinLit's own desk words (187 keys: driver names and descriptions, channel names and lines, mechanisms, the impact card's levels, effects, strengths, families and fixed sentences, and the desk's labels). The English is in code (`world/i18n.py` `english()`, from the driver library, the channel library and the card's own labels) and is the fallback for any key without a row | 21 |
| D129 | What is translated (Part 21) | Only FinLit's own fixed words. Never a source's name, a headline, a country or company name, a figure or a date: those stay exactly as reported. Each Hindi row is checked: no advice word (the desk's English list plus a Hindi list), every number and every code (RBI, OPEC, CPI and the like) of the English kept, Western digits only, not empty. A missing row shows the English for that one key; the language choice is kept in the reader's browser, and the page says FinLit's own words are in Hindi while sources and figures stay as reported | 21 |
| D130 | The route (Part 21) | `GET /api/world/i18n?lang=hi` returns the labels, the English, the keys that fell back and the counts; any other language answers English. Gated like the driver library (the desk gate; administrators always), Redis 10 minutes, `Cache-Control: private, max-age=600`, `Vary: Cookie`. It is read only after a reader picks Hindi; English needs no call | 21 |
| D131 | Lazy panels and the phone budget (Part 21) | The rail's panels mount only when within 200 px of the screen (IntersectionObserver), from one lazily loaded chunk (`WorkspacePanels`); on the phone hub a panel loads only when its tab is opened, so the phone's Desk tab loads no panel code at all. Measured with 4x CPU slowdown on a 390 px phone: the same 41 script files as main, +5.5 KB gzip (302.9 against 297.4 KB), the table in about the same time (the PR has the runs) | 21 |
| D132 | Machine-translated headlines (Part 21) | Not built. The spec makes them optional; a headline is the source's own words, and a free nightly translator with a per-headline "machine-translated" label can be added later on the same table (a new `source` value) without touching the route's shape | 21 |

## Part 0: what is in place

- `backend/finlit/wording.py`: `problems(text)` / `reads_like_advice(text)` for FinLit's own words, built from `company_brief.core.ADVICE` and
  `ask.service.ADVICE` plus the desk's phrases (reader-directed should, buying opportunity, stop-loss, a target in rupees, likely to rally or crash,
  multibagger, top picks, stocks to buy or watch, ranking phrases), with the allowlist for central-bank and company language (inflation target,
  best-known, held rates, cut the repo rate, to avoid a recession, sell-off, buyback). `tip_reason(headline)` for third-party tips and brokerage
  calls. Test corpus: `backend/tests/test_wording.py`.
- **The source register**: migration 173 (`world_sources`), the seed `backend/finlit/world/register_data.py` (one entry per source: fetch method,
  refresh, limits, fallback group and priority, staleness threshold, credit line, where the facts were checked, the part that first uses it),
  `world/register.py` (validates the seed in CI and keeps the table in step on every start; health columns and an administrator's off switch are
  never overwritten). Add a source by adding an entry to the seed; the test fails until every field is right.
- **Routes**: `GET /api/world/sources` (public; fetch addresses and key names are not listed) and `GET /api/world/status` (the desk switch).
- **The switch**: `world_desk` in `feature_flags` (off), labelled in Console > Features. Administrators always see the desk.
- **The Sources page**: `/world/sources` (`frontend/src/pages/WorldSources.tsx`, pieces in `components/world/SourcesParts.tsx`,
  `styles/world.css`, prefix `wd-`; rebuilt by task #572 on 7 Dec 2026, plan in `docs/tasks/572-checklist.md`). In order: at a glance (live,
  coming, topics, regions; each tile filters; the last read), how the desk reads the world (Read, Check, Show), the coverage map (six areas by
  five regions; a square filters), and the explorer, by topic (each topic with its first choice and backups; a source opens in place with its
  use, limits, credit and last read) or as one sortable table. Filters (state, area, region, search, view) live in the address. One set of states
  with a legend: Serving now, Standing by, Read today, Behind schedule, Not answering, Paused, Coming. Side column: the legend, "How FinLit uses
  AI", "Report a problem" (contact@finlitventures.com).
- **Topics and areas**: `world/topics.py` names every fallback group of the register in plain words (46 topics, for example "US 2-year and
  10-year yields") and places it in one of six areas. `/api/world/sources` carries `topics` (name, line, area, the source serving it now, its
  sources by priority), `areas`, and on each source its `topic` and `priority`. `tests/test_world_topics.py` fails when a group in the register
  has no name, so a new source never reaches the page under a code. Console > World sources shows the same names, with the code beside them.

## Part 1: what is in place

- **One set of fetchers**: `backend/finlit/world/series.py` holds the official series fetchers moved out of `lab/global_cues.py` (Fed H.15 and
  H.10, US Treasury, New York Fed, EIA, then FRED), unchanged; the Trading Lab, its job and `world/adapters/us_rates.py` import them from there. The
  `macro_points` `glob.*` keys and the `glob.sources` note stay (the note now also records when each series was fetched). `series.REGISTER` maps each
  publisher to its register row.
- **The market feeds**: `backend/finlit/world/quotes.py` holds the fetches that fed the public tracker before Part 1, moved out of
  `global_markets.py`: FRED's index series (SP500, NASDAQCOM, DJIA, NIKKEI225) and the rupee (DEXINUS), Twelve Data (indices and XAU/USD) and
  EODHD (index codes, XAUUSD and the FTSE 100 tracker funds ISF and VUKE). Keys: `TWELVEDATA_API_KEY`, `EODHD_API_KEY` in `/opt/finlit/.env.aws`.
- **The store**: migration 183 adds `world_quotes_daily` (symbol, date, close, prev, source, class; key symbol, date, source; class index, fund,
  commodity, fx or rate). `backend/finlit/world/markets.py` fills it and reads it back: `pick` takes the first source in a row's chain that has
  figures (D30), skips a source paused or retired in the Console, and gives the row's source, delay ("End of day", "Delayed 15 min", from the
  register) and as-of date, or a dash and the reason (D31).
- **The job**: `world-markets` (`refresh-world-markets --max-minutes 2`, `jobs/registry.py`: priority 21, 60 MB, limit 5 minutes, every hour,
  SLA 3 hours; docs/JOBS.md; D32). Freshness datasets `world_indices` (S&P 500), `world_rates` (US 10-year) and `world_crude` (Brent) in
  `jobs/freshness.py`.
- **The public tracker**: `backend/finlit/global_markets.py` reads only the store and the register (no fetch, no key); every row carries `source`,
  `sourceId`, `sourceName`, `delay`, `as_of` and `class`, or `why`; the FTSE 100 also its `tracker`. The Live strip's fallback keys are these rows.
- **On the pages**: the Dashboard's Global markets card, Markets today's World markets tiles and the Live strip's fallback tiles show each row's
  "source · delay · as of date" (`frontend/src/lib/worldRows.ts`); rows with no figure show a dash and the reason, one line per reason. The
  Dashboard's default US region shows the S&P 500, Nasdaq Composite and Dow Jones with "FRED · End of day · as of <date>".
- **Proof**: `backend/tests/test_world_markets.py` (every public row maps to a register row and carries its source, delay and as_of; the no-key
  dash; the chain, the switch to the next source and the age limit; the job; freshness; the job and the endpoint against a fake network),
  `test_global_markets_294.py`, `frontend/src/components/world/worldRows576.test.tsx`, `components/dashboard/ftseTracker.test.tsx`;
  `docs/tasks/576-checklist.md` and its shots.
- **The User-Agent (fix of 7 Dec 2026, after Part 1 went live)**: the first live run left the S&P 500, Nasdaq, Dow and Nikkei 225 rows with a dash
  ("FRED could not be reached (no answer within 15 s)") although FRED had their closes. FRED drops a request whose User-Agent has no
  product/version token, and the shared fetcher sent "FinLit (finlitventures.com) market data" (the tracker before Part 1 sent httpx's own name, so
  it worked). `series.UA` and the adapters' `UA` are now "FinLit/1.0 (+https://finlitventures.com; ...)", which FRED, the Federal Reserve, the US
  Treasury, the New York Fed and EIA all answered in under a second; `backend/tests/test_world_user_agent.py` keeps that form and checks the FRED
  request carries it. The Lab's global-cues job imports the same name, so its FRED fallback is fixed too.

## Part 3: what is in place

- **The tables**: migration 189 (`backend/finlit/migrations/189_news_core.sql`; 186 was taken on main by task #564 before this part merged, and
  187-188 are held by the parts in flight) adds `news_items` (one row per item: `source_id` (a register row), `title`, `url`, `published_at` and
  `time_precision` (minute or day), `fetched_at`, `kind` (official, filing, press-release, news), `language`, `country`, `region`, `dedup_hash`
  (unique, D35), `dedup_key`, `title_simhash`, `display_class`, `tip_flag` and `tip_reason`, `story_id`, `summary` with its label, and `extra`),
  `news_item_entities` (item, entity, method, confidence; from `matcher.link_and_log`, plus the publisher's own entity) and `news_stories` (the
  table Part 4 fills; an item that leads or anchors a story is never pruned).
- **The sources**: every official source in the register with an adapter is in use: the RBI, SEBI, PIB, NSE (announcements and the new
  `nse-circulars`), BSE (through the exchange relay), the Fed, the Federal Register (public inspection and documents, filtered to the trade
  agencies), USTR, OFAC (its recent-actions page; the old RSS file stopped in 2023), the SEC (8-K filings; routine items dropped), EIA, the ECB,
  the European Commission press corner, the Bank of England, GOV.UK (HM Treasury and the Department for Business and Trade), the Bank of Japan, the
  WTO and PR Newswire (press releases, kept apart by kind). New adapters in `world/adapters/official.py`; robots.txt in `world/adapters/robots.py`
  (D34); the feed reader now reads NSE's dates and marks date-only items. Still planned: `imf-news` (the IMF answers 403 to the server; the relay
  carries only the exchange hosts) and `pboc-news` (D34).
- **The job**: `world-wire` (`refresh-world-wire --max-minutes 3`; `jobs/registry.py`: priority 23, 150 MB, limit 8 minutes, every 5 minutes, SLA
  1 hour; docs/JOBS.md; `backend/finlit/world/wire.py`). Each run reads the sources that are due (D33), stores new items (D35), links names
  through Part 2's matcher (at most 400 a run), asks the AI router for summaries (D36), and once a day removes items older than 180 days. A source
  that fails is rested by Part 22's back-off and the run is "partial", never failed; the other sources carry on. Console > World sources'
  "Check now" on a wire group reads that group's sources at once. Freshness dataset `world_wire` (1 hour, 3 hours late).
- **Route**: `GET /api/world/wire` (`world/wire_view.py`, D36), filters `region`, `kind`, `source`, `limit`.
- **On the page**: "Latest from official sources" on `/world/sources` (`frontend/src/components/world/WireLatest.tsx`, styles `wd-wire-*` in
  `styles/world.css`): the newest 8 items, each with its source, time, kind, the headline linked to the publisher's page and the summary or the
  facts line. Shown while the desk is open to the reader (administrators see it marked "Administrators only"); nobody else asks the route. Part 6
  builds the real desk on the same route.
- **Not yet**: tone is not scored (the news-sentiment job scores only article text; Part 4 and Part 5 add it); the BSE feed's live shape is read
  through the relay and was not seen from the build machine (BSE turns it away); `SEC_CONTACT_EMAIL` (optional) sets the contact address the SEC
  asks for, otherwise FinLit's own.
- **Proof**: `backend/tests/test_world_wire.py` (recorded answers in `tests/fixtures/world/`: every adapter, dates and precision, robots.txt, the
  de-duplication, the job end to end with the per-host gap and each source's pace, failing sources, summaries through a stand-in router, the route,
  prune, Check now, the job's declaration and freshness), `frontend/src/components/world/wireLatest578.test.tsx`; `docs/tasks/578-checklist.md`
  and `docs/tasks/578-shots/`.

## Part 4: what is in place

- **The table changes**: migration 193 (`backend/finlit/migrations/193_news_media.sql`) adds the kind `media` to `news_items`, with `outlet`,
  `outlet_domain`, `translated`, `title_norm`, `clustered_at`, `cluster_how` and `cluster_score`; fills out `news_stories` (`outlets`,
  `hidden_tips`, `official`, `entities`, `languages`, the summary's columns); and adds `news_item_vectors` (each headline's 384-value vector,
  kept 4 days).
- **The media lane** (`backend/finlit/world/media.py`, D53): publisher feeds, Google News's searches (`world/adapters/media.py`, D16) and
  Currents, read by the `world-news` job (`refresh-world-news --max-minutes 3`; every 10 minutes, priority 24, 120 MB, limit 8 minutes, SLA 1
  hour); GDELT's articles from Part 5's streamed reader (`world/coverage.py` hands each file's picked rows to `media.store_gkg` after the file is
  counted), so Part 5's open item is closed. The outlet list (`world/media_data.py`, 389 outlets with their country) names each item's
  outlet and keeps one row per outlet and headline. Console > World sources' "Check now" on a media group reads that group at once.
- **The advice filter** (`backend/finlit/world/advice.py`, D54); `wording.py`'s rating rule no longer reads "reduce" or "add" as a call unless
  "to/at/with/as" comes before it.
- **Stories** (`backend/finlit/world/cluster.py`, D55; embeddings `world/embed.py`, built by `backend/scripts/export_embed_model.py` in the
  Dockerfile's model stage, fail-soft): the `world-cluster` job (`refresh-world-cluster --max-minutes 4`; every 10 minutes, priority 26, 250 MB,
  limit 9 minutes, SLA 1 hour) places every new item of the wire and the media lane, fills `news_stories` (lead, members, outlets, first and
  last seen, the official anchor, entities, languages, region, importance, held-back count), closes quiet stories and asks the summaries (D56).
  Freshness datasets `world_news` and `world_stories` (1 hour, 3 hours late).
- **Routes**: `GET /api/world/stories` and `GET /api/world/stories/{id}` (`world/stories_view.py`, D56). The wire's route now lists the official
  wire only (media items are kept off it).
- **On the page**: "Stories in the news" on `/world/sources` under the wire (`frontend/src/components/world/StoriesLatest.tsx`, styles
  `wd-story-*`): six stories, each with its outlet, outlets and first-seen line, the official mark, the summary or the facts line and the
  held-back count; "Show the N reports" lists each outlet's headline, link and time, with the machine-translation line where it applies. Shown
  only while the desk is open to the reader, like the wire. Part 6 builds the real desk on the same routes.
- **Not yet**: Currents needs `CURRENTS_API_KEY` (optional); the publisher feeds' live shapes were read from recorded copies; tone per story
  (GDELT's tone is kept in each GDELT item's `extra`) waits for Parts 6 and 10.
- **Proof**: `backend/tests/test_world_media.py` (the adapters on recorded feeds, canonical addresses, outlets, languages, a corpus of tips and
  news headlines, de-duplication, the job end to end with failing sources, prune, the GDELT hand-off, the jobs and freshness, wording) and
  `backend/tests/test_world_cluster.py` (the guards, entity agreement, embedding, tips and anchors, the stored story, vectors, summaries
  through a stand-in router, the route and its gate, the model when present), `frontend/src/components/world/storiesLatest587.test.tsx`;
  `docs/tasks/587-checklist.md` and `docs/tasks/587-shots/`.

## Part 6: what is in place

- **The feed** (`backend/finlit/world/desk.py`, D69-D72): what each story is about (countries, region tabs, drivers and the driver tag, NSE
  sectors, markets, corporate activity, outlets, India relevance), importance with its parts (v1 until task #646, now v2, D111), the filters,
  the ranking and the chip counts. Since task #646 only stories the market gate keeps are listed and counted (D109), global before domestic
  on the World tab (D112), each row with the Indian sectors and shares it reaches.
  `world/stories_view.py` builds the shared base (every story of the last 72 hours, at most 1500, one Redis copy for a minute) and serves the
  list, the counts and one story with its importance parts, every report's stored details (an official release's agency, SEC form and items)
  and its timeline ("First reported by X (press release)", "Filing from X", "X reports it (N outlets)"). No migration, no new job:
  everything is read from Part 4's `news_stories` and `news_items`.
- **Routes** (`world/api.py`): `GET /api/world/stories` with the desk's filters and `offset`, the new `GET /api/world/counts`, and
  `GET /api/world/stories/{id}` (404 for a story not on the desk); 403 `desk_closed` on all four desk routes while the desk is closed to the
  caller (D71); the wire's items carry their `storyId`.
- **The desk** `/world` (`frontend/src/pages/WorldDesk.tsx`, `lib/worldDesk.ts`, `styles/world-desk.css`, prefix `wdk-`): "Updated HH:MM IST"
  and the held-back counter, the search box, the breaking strip from the official wire (an item that joined a story opens it in the pane), the
  region tabs with counts, the filters with counts and the chips in use, and one dense table: Time (IST, with how long ago), Story (its names, the
  lead headline, FinLit's one-line summary where there is one, the lead outlet), Outlets (with the official mark), Driver and Importance (a word
  and dots, the parts on hover). Keys: `/` search, `j` and `k` move, Enter opens, Alt+Shift+F filters, Esc closes. From 900 px the reading pane
  sits beside the table; on a phone the table is one column of story cards and the pane a full-screen sheet.
- **The reading pane and the story page** `/world/story/:id` (`components/world/ReadingPane.tsx`, `pages/WorldStory.tsx`): FinLit's one-line
  summary first (labelled "AI-assisted · Not reviewed"), or the line of facts ("Facts only"); then the lead headline, its source and time and
  "Read at <outlet>", the names, drivers (linked to the driver library) and sectors, the held-back count, the official release (its stored
  details and "Read the full release at <source>"), **the slot for Part 10** (the `impact` prop, marked
  `{/* Part 10: How this reaches India ... */}`, between the official release and Coverage; it renders nothing until Part 10 passes
  `components/world/ImpactCard.tsx`), every outlet's report (its own headline as a link, its name and time; never an article's text, never a
  picture), the story's timeline, and the media note, the AI note where a summary came from the router, and the disclaimer.
- **Elsewhere**: `seo.py` keeps `/world` and `/world/story/*` PRIVATE (D71); "Stories in the news" on `/world/sources` links to the desk.
- **Not yet**: an official release's full text (Part 3 keeps its headline, time, address and stored details; the reader for release bodies is
  a later step), a holdings filter (D72), the Markets menu row (D72, with the desk's opening), and the live check of the desk, which waits for
  the owner's switch (administrators can check it now).
- **Proof**: `backend/tests/test_world_desk.py` (importance and its weights, regions, drivers, sectors, markets, corporate words, filter
  parsing, the timeline and official details, the feed's order and every filter on seeded stories, one story, the routes' gate and cache headers,
  SEO, wording); `test_world_cluster.py` and `test_world_wire.py` updated for 403 `desk_closed`; `frontend/src/lib/worldDesk.test.ts` and
  `frontend/src/pages/WorldDesk.test.tsx` (the table, tabs, filters, pane, keys, phone sheet, watchlist sign-in, closed card, story page and the
  empty Part 10 slot); `docs/tasks/591-checklist.md` and `docs/tasks/591-shots/`.

## Part 22: what is in place

- **One interface**, `backend/finlit/world/adapters/`: `base.py` (`Adapter`: `fetch`, `normalise`, `health`, and `collect`, which turns an empty
  answer or a parser crash into a `BadAnswer`; `Item`, the canonical row: source_id, kind, key, title, value, unit, as_of, delay, attribution,
  url), `http.py` (one client and User-Agent; per host one request at a time, at least 1 s apart, at most 20 a run; ETag / Last-Modified kept in
  Redis with the answer, so an unchanged feed answers 304; the relay for sources marked relay, via `AMFI_RELAY_URL` `/fetch?u=`, direct when the
  relay is not set or refuses the host). Adapters: `feeds.py` (every RSS / Atom source with a fixed address: 26 in the register), `us_rates.py`
  (`fed-h15` and `treasury-yield-curve`, with the Lab's parsers). `adapter_for(row)` picks the adapter; add a source's adapter there.
- **Settings and health**, migration 174: `world_sources` gains `backoff_s` (900), `fail_after` (1), `fail_count`, `retry_at`,
  `last_attempt_at`, `items_last`; `world_groups` holds, per group, the source serving it and since when, the items it gave (each with its
  source_id), what the last check tried and a note.
- **The resolver**, `world/resolver.py`: `resolve_group` (first healthy source of the group, D14, D15), `due_groups` and `run_due`, the
  `world-sources` job (`refresh-world-sources --max-minutes 3`, every 15 minutes, limit 8; a failing source makes the run "partial", never failed).
- **Console > World sources** (`components/admin/WorldSourcesAdmin.tsx`): each group with the source in use, last check, newest items, and per
  source its state, last success, newest item, last error, rest and adapter, a switch (audit log) and "Check now". Routes `GET
  /api/world/admin/sources`, `PUT /api/world/admin/sources/{id}`, `POST /api/world/admin/groups/{grp}/check` (admin, sign-in code, Origin,
  CSRF). The public Sources page marks the source serving its topic "Serving now".
- **Contract tests** replay recorded answers through each adapter (`tests/fixtures/world/`: RBI, Fed, ECB, Bank of England, SEBI, GOV.UK Atom;
  `tests/fixtures/global/` for H.15 and the Treasury): `backend/tests/test_world_adapters.py`. **Weekly drift check**:
  `.github/workflows/world-drift.yml` runs `python -m finlit.world.drift --all` every Monday from GitHub's machines; a source in use that can no
  longer be read fails the run.
- **First live drift check (6 Dec 2026, from a cloud machine)**: 22 of 28 sources with an adapter read. For their parts: `sec-8k` answers 403
  (SEC asks for a contact address in the User-Agent: Part 3); `imf-news` 403 (a relay source: Part 3 with the relay); `pib-rss` redirects to the
  Hindi feed and gives no dates (Part 3 reads it its own way); `nse-announcements` answers an empty feed and has moved to nsearchives.nseindia.in
  (Part 3); `ofac-recent`'s newest item is from March 2023 (the feed looks retired: Part 3 to replace it with OFAC's recent-actions page).

## Part 2: what is in place

- **Tables**, migration 180: `entities` (id, kind, name, codes such as NSE / BSE / ISIN / ISO, sector, country, drivers, Wikidata id and how far
  its lookup got), `entity_aliases` (alias, its normalised form, language, case rule, context and avoid words, source, confidence, status
  active / candidate / rejected, who reviewed it), `world_drivers` (27), `event_types` (74, in 16 families, each with its CAMEO and ACLED codes and
  the drivers it moves), `unresolved_mentions` (the names nothing matched or that were ambiguous, from any extractor, with a count and the latest
  text) and `world_meta` (NSE's rename files as last read).
- **Where the rows come from** (`backend/finlit/world/entities.py`, the curated file `world/entity_data.py`): listed companies from `companies`,
  `company_classification` and `dhan_instruments` (ISINs); NSE sectors and industries; MCX commodities; Indian and world indices; and, by hand,
  ADRs (INFY, WIT, HDB, IBN, RDY), PSU abbreviations (HAL, BEL, BDL ...), brands mapped to their listed parent, foreign parents, countries (FinLit
  AI's table), currencies, international commodities, central banks, factors, people and bodies. On a local copy, 6 Dec 2026: 6,321 entities
  (5,825 companies, 193 indices, 80 sectors, 67 countries, 41 commodities, 31 bodies, 25 currencies, 19 people, 16 central banks, 12 factors,
  12 places) and 15,114 aliases (6,457 from Wikidata, 1,881 of them candidates). The curated part is written on every start (`sync_seed`, only
  when it changed); an alias an editor reviewed is never changed by a refresh.
- **The matcher**, `world/matcher.py`: exact, then normalised, then a bounded fuzzy step, longest name first; context and avoid words (D17);
  ambiguous names link nothing and are logged. `link_and_log(pool, text)` links a text and logs what it could not place; `lookup(name)` places
  one organisation name. **The guardrail** for every later model call: `only_candidates(chosen, result)` keeps only ids the matcher offered for
  that text.
- **The `world-entities` job** (`world/entities_job.py`, `refresh-world-entities --max-minutes 12`, nightly, limit 18; docs/JOBS.md): NSE's
  rename files through the relay, the rebuild, Wikidata (`world/wikidata.py`: items from codes, D19, then labels in 16 languages, D18; at least
  5 s between requests, continuing next night where it stopped) and GDELT's newest GKG file (organisation names in India stories: a near spelling
  of a known name becomes a candidate, the rest go to the unresolved log).
- **Console > World names** (`frontend/src/components/admin/WorldNamesAdmin.tsx`): counts, "Try the matcher" on any text, entities with their
  aliases (add an alias with its case rule and context words), alias candidates to approve or reject, the unresolved log (link a name to an
  entity, which adds the alias, or dismiss it), and the drivers and event types. Routes under `/api/world/admin` (`entities`, `aliases`,
  `mentions`, `entities/match`, `taxonomy`; admin, sign-in code, Origin, CSRF; every change in the audit log).
- **Proof**, `backend/tests/test_world_entities.py`: a 300-headline fixture (`tests/fixtures/world/headlines_300.txt`; exact-match precision at
  least 0.95, overall precision 0.95 and recall 0.9 required, 1.0 measured), a held-out set written after the rules
  (`headlines_heldout.txt`: 0.935 precision and 0.886 recall on first sight, 1.0 after the fixes), the ambiguity cases (ITC, L&T, Tata, Titan
  and more link only with context words), the guardrail, renames, Wikidata and GDELT parsing on recorded answers, the job end to end with mocked
  sources, and the Console routes.
- **First live run (6 Dec 2026, from a cloud machine)**: 45 s, 131 MB; NSE gave 2,349 renames and 1,089 symbol changes; Wikidata found 345
  items (143 companies) and 6,457 names; GDELT's file had 55 organisation names in India stories (3 known, 52 logged). Later runs from the same
  shared address got 429 from Wikidata (the step ends for that run and continues next night).

## Part 23: what is in place

- **The package** `backend/finlit/ai/` (task #577). `router.py`: `Router.call(task, prompt, spec, member_data=...)` walks the order for the task
  (Console priority, demoted providers last), skips a row that is off, has no key, no model id or no client, or is public-only on a member call, takes
  one call from the quota, asks the provider and checks the answer. Tasks: `card`, `classify`, `brief`, `extract`, `ask` (member text). The result
  carries "AI-assisted · not reviewed", or is the facts-only result ("Summary unavailable right now; the facts below are complete") with every
  provider tried and why. `card(router, story_id, version, ...)` keeps one answer per story version in `ai_cards`; a facts-only card is asked again
  after an hour (D29). `brief_done()` is what Part 11 calls once the morning brief has run (it releases the reserve).
- **The provider table**, migration 185 (`ai_providers`): provider kind, label, model id (Console data only; empty in the seed), calls a day and a
  minute, reset clock (midnight Pacific, midnight UTC = 05:30 IST, midnight IST, or the provider's response headers), data class (public only, or
  member data too), a place per task, on/off, a note, the canary score and demotion, who changed it last. Seeded rows: Groq, Gemini (a light model
  and a card model, separate quotas), Cloudflare Workers AI, SambaNova, OpenRouter, FinLit AI's own engine (off) and Amazon Bedrock (off; its client
  is not built yet). Each kind's address and key names are fixed in `ai/providers.py` (D27); member data needs both the kind and the row to allow it:
  Gemini, OpenRouter, Workers AI and SambaNova never get member text (D9).
- **Quota**, `ai/quota.py`: one Redis counter per provider per provider-day (`ai:q:{id}:{day}`) and per minute, the outcomes of the day (ok, quota,
  error, failed a check), the provider's own `x-ratelimit-*` headers, a "day's calls used" mark on a daily quota error and a short rest on a minute
  limit. The morning reserve: 20% of each provider's calls a day are kept for the `brief` task until the brief has run in that provider day, or until
  09:00 IST has passed in it (D26).
- **Failures and checks**: a 429, a 402 or a quota message (Gemini's `QuotaFailure`, `quotaValue` and `retryDelay` are read) moves the call to the next
  provider and is never retried on the same one. `ai/validators.py` checks every answer: the JSON schema, entities only from the candidate list
  (`only_candidates`, Part 2's guardrail from `world/matcher.py`), every number against the given facts, the direction against
  FinLit's rule, and `finlit.wording.problems`. A failed check retries once on the next provider, then the facts-only result.
- **Canary**, `ai/canary.py`, job `ai-canary` (daily 14:10 IST, `run-ai-canary --max-minutes 4`, limit 8): five fixed headlines in one call per ready
  provider, scored on the schema, the candidates, the direction and the wording; demoted below 60% or on a drop of 40 points, back at 80% (D28). No
  provider ready: the run records "no provider configured" and completes. Table `ai_canary_runs`.
- **Console > AI quotas** (`components/admin/AiQuotasAdmin.tsx`, `styles/ai-quotas.css`, prefix `aqp-`): the keys set on the server (names only),
  calls used and left per provider in its own day (the reserve shown apart), the minute, the next reset in IST, the order per task with the provider in
  use, the canary runs, and the editor per provider (audited as `ai_provider_edit`, with a reason). Routes `GET /api/admin/ai-router`, `PUT
  /api/admin/ai-router/providers/{id}`, `POST /api/admin/ai-router/canary` (admin, sign-in code, Origin, CSRF).
- **Proof**: `backend/tests/test_world_ai_router.py` (no real provider is called), `frontend/src/components/admin/AiQuotasAdmin.test.tsx`, shots in
  `docs/tasks/577-checklist.md`.

## Part 24: what is in place

Heavy batch work runs on free machines (GitHub Actions first; Kaggle and an optional Oracle VM on the same contract) and comes back through one
guarded upload route. The runner never connects to the database and never sees a database password; it holds only the shared secret.

- **The contract**, `backend/finlit/world/offload/contract.py` (standard library only, shared by the server and every runner): signed, expiring
  export addresses and signed results (D21). `client.py` is the runner side: `python -m finlit.world.offload.client <task> --runner
  github|kaggle|oracle|manual [--run-id] [--skip-if-fresh-hours 20]`. It fetches the export, computes, gzips and posts the results (four tries on
  a network error or a 5xx), and on a compute error posts a failure report. Its only output is counts and timings ("export symbols=2140
  days=251", "stored rows=17120"): never a row, a figure, an address or the secret. Exit 0 stored / duplicate / skipped, 1 failed, 2 not set up.
- **The first task, world betas** (D20), `world/offload/betas.py`: log returns of each company against the world series' moves: the US 10-year
  yield (change in points), the broad dollar index and Brent (log moves) from FRED, taken from the US session before the Indian one (lag 1), and
  FBIL's rupee rate the same day (lag 0). A world holiday is left out, not counted as no change. Windows of 60 and 250 sessions, beta,
  correlation and the number of pairs. The export (`world/offload/tasks.py`) is the last 251 full sessions of every company with at least 31
  closes, largest first, and the four series from `macro_points`. Results go to migration 181's `world_betas` (symbol, factor, window, beta,
  corr, n, as_of, run_id, scope); a full run replaces every row, a reduced run only its own companies.
- **Routes** (`world/offload/api.py`): `GET /api/world/offload/export/{task}?run&exp&fmt=json|csv&sig` (gzip, no-store; 403 tampered, 410
  expired, 503 no secret on the server) and `POST /api/world/offload/results/{task}` (headers `X-Offload-Run`, `X-Offload-Time`,
  `X-Offload-Signature`; gzip body up to 8 MB, inflated at most 64 MB; 401 unsigned, stale or replayed, 400 a body for another task or run,
  422 refused by the schema or partial, 409 older than results in place, 200 stored / duplicate / recorded). Admin: `GET
  /api/world/admin/offload` and `POST /api/world/admin/offload/{task}/dispatch|fallback` (admin, sign-in code, Origin, CSRF; audit log).
- **The run ledger**, migration 181's `offload_runs` (`world/offload/ledger.py`): one row per run id (runner, scope full or reduced, status,
  dispatched, deadline, exported, inputs, finished, rows, compute seconds, error, note). It feeds `/api/jobs/status` (each task is a row there
  with `class: "offload"`, the same states, SLA (30 h), late and overdue as every job, and `offloaded: [...]`), the freshness report (dataset
  `offload_world_betas`: late after a failed or reduced run, stale after 54 h) and the admin bell (a failed, refused, expired or unsent run
  while no full results came since; it says the previous results stay in place).
- **The job**, `offload-dispatch` (`worker.py offload-dispatch --max-minutes 3`, every 30 minutes, limit 8, docs/JOBS.md): D22. Statuses: ok,
  partial (a reduced version was computed: degraded, the last good figures stay in use), failed (only when even the reduced version failed).
- **The workflow**, `.github/workflows/offload-world-betas.yml`: workflow_dispatch with `run_id`, backup schedule 03:11 IST, `permissions:
  contents: read`, a sparse checkout of the offload folder only, pinned actions, 30-minute limit. Its first step, `python -m
  finlit.world.offload.lint`, fails the run when any `offload-*.yml` could print rows: only the client, the lint and `pip install -r` may run;
  no `${{ }}` inside a command, secrets only as single environment entries, no artifact upload, no debug logging, read-only permissions; the
  client must have no `print` and one output line; the Kaggle and Oracle runners no `print`, `echo`, `cat` or `set -x`.
- **Kaggle and Oracle**, `world/offload/runners/`: `kaggle_notebook.py` (one cell; reads `OFFLOAD_SECRET` from Kaggle's secrets, sparse-clones
  the repository and runs the client with `--runner kaggle`; for the annual-report task of Part 15, not run yet) and `oracle_helper.sh` (a cron
  line on an Always Free VM, `--runner oracle`, after the NIGHT dispatch; never load-bearing).
- **Console > Data health > Offloaded work** (`components/admin/OffloadAdmin.tsx`, `styles/world.css` `wd-off-`): whether the secret and the
  dispatch key are set, and per task where it runs, its state (the jobs row), the results held, every run with its reason, a look at the
  results, and two buttons: send it to its runner now, or run the reduced version on the server now.
- **Switching it on** (the owner, once): (1) make a random secret of at least 32 characters; put it in `/opt/finlit/.env.aws` as
  `OFFLOAD_SECRET=...` and in the repository's Settings > Secrets and variables > Actions as the secret `OFFLOAD_SECRET`. (2) Make a
  fine-grained GitHub token for `Yusra-Khan532/Financial-Portfolio` with "Actions: Read and write" only and put it in `/opt/finlit/.env.aws` as
  `OFFLOAD_GH_TOKEN=...` (optional: `OFFLOAD_GH_REPO`, `OFFLOAD_GH_REF`, default `main`). (3) Optional: the Actions variable `FINLIT_SITE_URL`
  (default https://finlitventures.com). (4) In the day, outside the NIGHT window, recreate both containers so they read the keys: `bash
  /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh compose up -d app jobs` (`deploy/aws/.env.aws.example` lists the keys). Console > Data health > Offloaded work shows both as set; the
  first run goes out at 23:00 IST, or press "Send to GitHub Actions now". Without the token the server computes the reduced version every
  night; without the secret nothing is offloaded and the routes answer 503. Kaggle: add `OFFLOAD_SECRET` as a Kaggle secret and paste the
  notebook. Oracle: the steps at the top of `oracle_helper.sh`.
- **Tests**: `backend/tests/test_world_offload.py` (signing, expiry and tampering; the five-minute window; the betas recovering known values
  and the lag; holidays; the lint on the real workflow and ten bad ones; counts-only output; the export; idempotency; schema and partial
  refusals; an atomic write that fails half-way; the NIGHT window, no key and the deadline fallback; workflow_dispatch against a fake GitHub;
  the ledger in jobs status, freshness and alerts; the Console view), `frontend/src/components/admin/OffloadAdmin.test.tsx`.

## Part 25: what is in place

- **The symbol map in the register**: migration 182 adds `world_sources.widget`; the seed's three widget rows (`tv-ticker-tape`, `tv-market-overview`,
  `tv-economic-calendar`, now in use) carry their slot (strip, board, calendar), element, fixed attributes, symbols with FinLit's own labels (each seen
  to show in the widget on 6 Dec 2026) and the keys of FinLit's own `/api/global-markets` rows for the fallback tile. `register.validate_widget`
  checks them in CI. Widgets have no adapter, so the `world-sources` job never fetches them.
- **Route**: `GET /api/world/widgets` (public, Redis 5 minutes; `world/widgets.py`): the widgets by slot with their delay label and credit line,
  the script host and locale, and the partner referral id from `TRADINGVIEW_REFERRAL_ID` (unset: TradingView's own links; set: every symbol link
  carries `aff_id`). Switching a widget off in Console > World sources serves it as off with its reason at once.
- **One wrapper**, `components/world/LiveWidget.tsx` (helpers in `lib/liveWidgets.ts`): loads on screen (desktop) or on tap (phones), passes the
  site theme and redraws on a switch, the symbols and the referral link; falls back to `components/world/LiveFallback.tsx` (world rows from
  `/api/global-markets`; for the calendar, India's latest releases from `/api/macro`) with the as-of date and a one-line reason. Part 7 and Part 8
  drop it in as it is.
- **On the page**: Markets today's World markets section, tabs Prices (the Live strip above the tiles), Live board, Calendar; styles
  `styles/live-widgets.css` (prefix `lw-`). CSP in `backend/finlit/web.py` (D25), pinned by `tests/test_world_widgets.py`.
- **Proof**: `backend/tests/test_world_widgets.py`, `frontend/src/components/world/liveWidget571.test.tsx`, screenshots and the page-weight check
  in `docs/tasks/571-checklist.md`.

## Part 5: what is in place

- **Tables**, migration 187: `world_coverage_daily` (kind entity or driver, key, IST day: articles, translated articles, outlets, the tone's sum
  and sum of squares, with the average and the spread (population standard deviation) as generated columns, so every added file keeps them
  exact), `world_coverage_domains` (the outlets of the two open days), `world_gdelt_slices` (each 15-minute file read once per lane: rows,
  linked rows, bytes, milliseconds; it is written in the same transaction as the counts, so a file is never counted twice) and
  `world_tone_doc` (the DOC API's daily counts and tone per driver, D39).
- **The shared reader**, `backend/finlit/world/gdelt.py`: GDELT's two manifests, the file names, a streamed download (`Http.download`, 64 KB
  chunks, a size cap, one request at a time to a host), the line reader and the GKG row parser (outlet, title, language, tone, themes, places,
  organisations). Part 2's `world-entities` job now uses it too.
- **The `world-gdelt` job** (`world/coverage.py`, `refresh-world-gdelt --max-minutes 5`, every 15 minutes, light, limit 10, SLA 2 hours;
  docs/JOBS.md): per lane, the manifest, then the files of the last 12 hours not read yet, newest first, at most 4 a lane a run, never one newer
  than the manifest names (a translingual file GDELT names before it is up answers 404 and is asked again next run); each file is counted and
  linked (D38) and added in one transaction; then the DOC API for 2 drivers (D39). Health goes on the register rows `gdelt-gkg-en`,
  `gdelt-gkg-translingual` and `gdelt-doc-api` (a source's newest item is the newest file read so far, so filling an older gap never makes it
  look behind), and the job records the topic's serving source in `world_groups` as Part 22's resolver does (English first, translingual when
  only it answered), so the Sources page says "Read from ... last read ... ago". Rows older than 400 days are removed. On 7 Dec 2026 a run read
  4 English and 3 translingual files in about 1.5 minutes, most of it the DOC API's pauses; the whole worker process peaked at 107 MB.
- **Part 2 reads the same files, not a second copy**: each file's India-story organisation names are added to a Redis hash for its IST day
  (`world:gdelt:orgs:<day>`, 4 days); the nightly `world-entities` job takes yesterday's whole day once (about 96 files instead of the newest
  one) and downloads the newest file itself only when the hash is missing.
- **Route**: `GET /api/world/tone` (public, Redis 5 minutes, `Cache-Control: public, max-age=300`; the job clears it): every driver with today
  so far, the latest complete day (articles, outlets, translated articles, average tone, spread), the 30-day comparison and its basis, the tone
  percentile and a 30-day line, plus the files read today, the credit line, what the figures mean and the describe-only line;
  `?entity=<id>` gives one entity (400 for a malformed id, 404 for an unknown one).
- **Proof view**: on `/world/sources`, the topic "How widely a story is covered" spans its row and holds the coverage-and-tone strip
  (`frontend/src/components/world/CoverageStrip.tsx`, data `lib/world.ts` `useWorldTone`; `useEntityTone` is ready for later parts): a driver
  choice (opening on the driver furthest above its usual coverage), four figures, the comparison or why there is none yet, today so far, a 30-day
  bar line with a label for screen readers, the credit line and the describe-only line. The bar line is its own component,
  `components/world/Sparkline.tsx`, for the side rail (Part 6), driver pages (Part 9) and the terminal layout (Part 21).
- **Measured** on 6 and 7 Dec 2026's files (a local copy): an English file is about 2 MB zipped with 300 to 800 articles and takes about
  0.3 s with its download, a translingual one about 4 MB with about 1,000 articles and 1.5 s; counting and linking alone is 0.2 s and 0.3 s.
  Reading 6.7 MB of rows peaks under 1.5 MB of Python memory (a test pins it).
- **Proof**: `backend/tests/test_world_coverage.py` (24 tests: the rules for every driver, the reader on trimmed real files
  `tests/fixtures/world/gdelt_gkg_*_sample.tsv.gz`, linking and its false hits, exact sums, the pacer (at least 5 s between calls), the
  comparisons, the job end to end with a late file and a gap, the serving source, Part 2's hand-over, the route and its cache),
  `frontend/src/components/world/coverageStrip579.test.tsx` (7 tests), and the screenshots in `docs/tasks/579-checklist.md`.
- **Open**: Part 4 reads the same GKG rows for its news lane and should take them from this job's reader rather than download them again
  (zero.md: "from the GKG rows Part 4 already downloads"); the side rail and driver pages that show the strip come with Parts 6 and 9; the
  BigQuery history (`gdelt-history`) is for Parts 9, 14 and 17.

## Part 9: what is in place

- **Tables**, migration 190: `world_channels` (12 channels, each in one of six mechanisms), `driver_library` (one card per world driver: the move
  the rules read from, a note, the market series it shows, two or more dated sources, version, reviewer and review date), `driver_sector_rules`
  (driver, channel, level, NSE code, direction, tends, why, strength, caveat, own sources, status active / draft / retired, version, seed or
  editor; one rule per driver, channel and target), `driver_company_rules` (the same for an NSE symbol, with its basis: importer, exporter, overseas
  plant or business) and `driver_rule_versions` (every version of every rule and card; a trigger refuses any change or delete).
- **The reviewed seed**, `backend/finlit/world/channel_data.py` (version 2026-12-07.2): 27 driver cards with 54 sources, 116 rules and 8 company
  notes (Tata Motors and Hindalco on the rupee through their overseas plants, Muthoot and Manappuram on gold, Reliance on crude as an exporter,
  Welspun Living on US tariffs, Divi's on China API supply, Tata Steel on the EU CBAM). Every source answered on 7 Dec 2026. Written on every
  start by `world/channels.py` `sync_seed` when it changed (D42).
- **Routes** (`world/channels_api.py`): public `GET /api/world/drivers` (the drivers with counts, sectors and their reading), `/api/world/drivers/{code}`
  (one driver's flow: channels, rules, company notes, sources, related event types), `/api/world/channels`, `/api/world/sectors` (the reverse
  index: every rule that reaches each NSE sector); behind `world_desk` (D44). Admin (role, sign-in code, Origin, CSRF; audited):
  `/api/world/admin/rules` (cards, rules, company notes, channels, NSE targets), `rules/check` (the sentence and its problems as you type), `rules`
  and `company-rules` (POST, PUT), `drivers/{code}/card` (PUT), `drivers/{code}/reviewed` (POST), `versions`.
- **The page**, `/world/drivers` and `/world/drivers/:code` (`frontend/src/pages/WorldDrivers.tsx`, `lib/worldDrivers.ts`, styles
  `styles/world-drivers.css`, prefix `wdl-`): the library at a glance; a driver picker (a select on phones, family chips from 720 px); the driver
  card with its market reading; the flow, driver -> channel -> sector cards (direction, "tends to", why, strength, listed companies, the Sector
  Pulse group when the live board has one, own sources) and company notes; a direction filter kept in the address; "By sector" (every driver that
  reaches one NSE sector); the card's sources, the events that move it and its review date; how to read it and the disclaimer.
- **Console > Driver rules** (`components/admin/DriverRulesAdmin.tsx`): pick a driver; edit its card and mark it reviewed; list its rules and
  company notes by status with any problem; add or edit with the NSE target picker, the sources editor, the live check and a reason; the version
  history of each rule and card.
- **The review reminder**: `world/channels.py` `alerts()` in the admin bell (`jobs/cli.py`), for cards not reviewed in 180 days. No new job.
- **Proof**: `backend/tests/test_world_channels.py` (every driver has a channel; every named target exists at its level; every line passes the
  wording check; sources dated https; sync once and keeps edits; versions immutable; the reading; the switch and the cache; the editor end to end
  with its audit entries), `frontend/src/pages/WorldDrivers.test.tsx`, `frontend/src/components/admin/DriverRulesAdmin.test.tsx`, screenshots
  in `docs/tasks/580-checklist.md`.
- **Open**: dated episodes per driver (from GDELT history through BigQuery, Part 5 and the zero-budget report), the calendar dates of related
  events (Part 8), freight and chokepoint readings (PortWatch, Part 26), stock-level evidence (Parts 14 and 16), the menu entry (Part 6) and the
  story cards that use these rules (Part 10).

## Part 10: what is in place

- **The rules**, `backend/finlit/world/tag_data.py` (version 2026-12-07.1): one rule for each of the 27 drivers (sure phrases, cue words and their
  context, avoid phrases and names, the weight of each name, which driver gives way to which), the publishers with their own topic, and the
  weights (D73). The tagger, `backend/finlit/world/impact.py`: each report's evidence, the story's sum, what matched, the rules' version.
- **The table**, migration 203: `story_drivers` (story, driver, strongest method and every method, the phrases, names, themes and publishers that
  matched, score, reports matched, rules' version, story version, time), and `news_stories.tagged_version`, `tagged_rules`, `tagged_at`.
- **The job** `world-tag` every 10 minutes (D74; `docs/JOBS.md`; freshness dataset `world_tags` from world_meta `world_tag_run`). GDELT items now
  keep their driver themes and places (`world/media.py` `gkg_tags`).
- **The route** `GET /api/world/stories/{id}/impact` (`backend/finlit/world/impact_api.py`; D75, D76).
- **The card**, `frontend/src/components/world/ImpactCard.tsx` (`lib/worldImpact.ts`, styles `styles/world-impact.css`, prefix `wim-`): reusable
  from a story id or a payload; on `/world/sources` under each story of "Stories in the news" (`StoriesLatest.tsx`), one open at a time. Part 6's
  reading pane renders it with `<ImpactCard storyId={story.id} />`.
- **Proof**: `backend/tests/test_world_impact.py` (the gold set's precision and recall, palm oil against crude and the other traps, each kind of
  evidence, the rules' version, the job reading only new or changed stories and stopping on time, the route's gate, no-match, pending, 404,
  companies only for signed-in members, no company notes, every line through the wording check), `frontend/src/components/world/impactCard592.test.tsx`,
  screenshots in `docs/tasks/592-checklist.md`.
- **Open**: the gold set grows with Part 12's quality harness; Part 15 replaces the rules with classification and gated reasoning; a story-level
  "which way did the driver move" (the lines read for the driver's rise, with the reverse note) waits for Part 15.

## Part 26: what is in place

- **The formulas** (`backend/finlit/world/gauges.py`, decisions D45-D48): six pure, versioned formulas, each a function of the inputs stored with
  it, in order of value: the overnight India signal (`overnight_india`), the Indian ADR premium in rupees (`adr_premium`), the dollar gauge
  (`dollar`: the US rate lead over the ECB, the Bank of England and the Bank of Japan, the H.10 broad dollar index beside it), the India import
  basket (`import_basket`, 2025 = 100), shipping-lane stress (`shipping_stress`, PortWatch against 2025, the Drewry WCI and GDELT beside it) and
  the India VIX stand-in, the Nifty 50's realised volatility (`nifty_realised_vol`, stated as realised, not implied). A formula never fills a
  value in: a missing or too-old input gives a dash and the reason ("Only 2 of the five ADRs have both an ADR price and an NSE close ...").
- **The store**: migration 191 adds `world_gauges` (gauge, date, version, value, inputs as JSON, sources, computed_at); each row is enough to work
  the day out again by hand. It also widens `world_quotes_daily`'s class to `stock` (the ADRs).
- **The readers** (`backend/finlit/world/gauge_feeds.py`, through the adapters' paced `Http`): Yahoo's chart data for INDA, EPI, SMIN and the five
  ADRs (daily bars, the rupee every 30 minutes for its rate at the US open and close); the ECB's deposit rate (data-api.ecb.europa.eu), the Bank
  of England's Bank Rate (IADB), the Bank of Japan's overnight call rate (its time-series API); IMF PortWatch's daily chokepoint counts (ArcGIS);
  the Drewry WCI headline; the World Bank Pink Sheet (monthly xlsx, unit-checked columns). The prices go into `world_quotes_daily` under the
  source that gave them. The Nifty 50 closes come from FinLit's own `flows_index`, the NSE closes from `daily_candles`, EFFR and the H.10 index
  from the `world-markets` job's rows.
- **The register**: `boj-api`, `finlit-overnight-proxy`, `imf-portwatch` and `drewry-wci` are now in use; new rows `ecb-policy-rates` and
  `boe-bank-rate` (group `rates-world-policy`, "Central bank rates abroad") and the two weight references `nse-indices-factsheet` and
  `un-comtrade-preview` (group `reference-weights`, "Weights behind FinLit's gauges"); `topics.py` names both groups.
- **The job** `world-gauges` (`refresh-world-gauges --max-minutes 3`; every hour, SLA 3 hours, 150 MB, priority 25; docs/JOBS.md): reads only the
  feeds that are due (Yahoo each hour, the rates, PortWatch and Drewry twice a day, the Pink Sheet every 20 hours), skips a source switched off in
  Console > World sources with the reason, works every gauge out for every day it has inputs for (the last 400 days) and writes only rows that
  changed. Measured on a local copy with live sources: 9.4 s, 131 MB.
- **Routes** (`backend/finlit/world/gauges_api.py`, public for every plan, D4): `GET /api/world/gauges` (every gauge: figure, unit, change from the
  figure before, as-of date, "Computed by FinLit from <sources>", the method, the latest day's inputs worked through, or the reason it is blank;
  plus the gauges not built yet; cached like `/api/global-markets`: a minute in the process, 5 minutes in Redis, cleared by the job) and
  `GET /api/world/gauges/{id}?date=YYYY-MM-DD` (its history and one day's inputs with the sum written out).
- **The page** `/world/gauges` ("FinLit gauges", `frontend/src/pages/WorldGauges.tsx`): one tile per gauge, two a row from 760 px. The tile
  (`components/world/GaugeTile.tsx`, reusable; `compact` keeps the figure, as-of, credit line and method link for Part 7) shows the label, the
  figure and its change, the as-of date, the credit line, and "How it is computed" with the latest day's sum; opened, each input, the method, the
  sources with their credit lines and the history, where any stored day can be picked and worked out again. `/world/gauges#<id>` opens that
  gauge's method. Linked from the Sources page's side column and the Markets menu (next to Global Desk sources, New for 14 days). Styles
  `styles/world.css` (`wd-g-`).
- **Not built yet, with the reason on the page**: the policy path (the Atlanta Fed tracker, FOMC projections, a T-bill path and RBI's T-bill
  auctions have no reader yet; Part 8 brings them) and the India activity pulse (only IIP is stored; GST, power demand and vehicle sales have no
  reader yet; Part 8).
- **Lab branches**: nothing was ported. The import weights are the 2025 figures read from UN Comtrade's public preview by hand and fixed in the
  formula (D46), so `lab/trade.py` is not needed for them; the GIFT Nifty functions in lab-global-nonus are left for D3.
- **Proof**: `backend/tests/test_world_gauges.py` (gold tests with at least three hand-worked dates for each formula, the blanks and their
  reasons, the parsers on saved answers in `tests/fixtures/world/gauges/`, the job against fake sources, a silent and a switched-off source, the
  routes, staleness, the register and the wording), `frontend/src/pages/WorldGauges.test.tsx`, screenshots in `docs/tasks/581-checklist.md`.
- **Open**: the GIFT Nifty comparison for the overnight signal (D3); the rupee rate from Yahoo barely moves in US hours, so the rupee part of the
  overnight move is small; GDELT shipping coverage waits for Part 5; the policy path and the activity pulse wait for Part 8.

## Part 7: what is in place

- **The tiles** (`backend/finlit/world/screen.py`, decisions D57-D60): 63 tiles in eight tabs, each with its chain of (register source, store
  symbol, what that source quotes) and FinLit's India line with its Part 9 driver. Indices: S&P 500, Nasdaq, Dow, Russell 2000, FTSE 100, DAX,
  CAC 40, Euro Stoxx 50, Nikkei 225, Hang Seng, Shanghai, KOSPI, Taiwan, ASX 200, Straits Times. US futures: S&P 500, Nasdaq 100 and Dow
  E-minis. Funds and ADRs: INDA, EPI, SMIN, the INFY, WIT, HDB, IBN and RDY ADRs, SPY, QQQ, EEM, EWJ, EWT, EWY, FXI, XLE, SOXX, and a table of each
  ADR beside its NSE close in rupees. Currencies: the rupee (Yahoo, then FBIL, then FRED), the ICE dollar index, the Fed's broad dollar index,
  euro, pound, yen, yuan. Rates: US 2-year and 10-year, Fed funds, India 10-year (CCIL), the ECB, Bank of England and Bank of Japan rates.
  Commodities: Brent, WTI, natural gas, gold, silver, copper (futures, with the EIA and the keyed spot prices behind Brent, WTI and gold) and the
  Pink Sheet's monthly palm oil, soybean oil, coal, urea and DAP (change from the month before and the year before). Crypto: bitcoin and ether.
  Volatility: the US VIX. Each tile shows its value, its change (percentage points for a yield, 24 hours for crypto, a month for a monthly
  price), the week's and month's moves, the month's closes as a small line, the source, its delay, the time (India time) or day it is for,
  whether the market is trading, what the figure is, and the India line; a blank one shows a dash and the reason (paused, no key, the last read
  failed and why, too old with its date, or nothing stored yet naming the job that fills it); when every source of a tile fails and FinLit still
  holds an older figure, that figure is shown greyed with its day and age beside the reason (the zero-budget report: "its last value greyed, with
  its age"), never as the tile's value.
- **The readers** (`backend/finlit/world/screen_feeds.py`, through the adapters' paced `Http`): Yahoo Finance's spark list (20 symbols a call,
  three months of daily bars), NSE IX's market watch, status and daily-reports list and its futures bhavcopy, Cboe's VIX history, CCIL's
  tenor-wise yields page (through the relay), Coinbase's 24-hour stats and the World Bank's API. Each gives its reason when it does not answer.
- **The store**: migration 207 adds `world_quotes_live` (symbol, source, price, the close before and its date, the price's time, open or closed,
  extra such as GIFT Nifty's contract, when it was read). Finished sessions go into `world_quotes_daily` under the source that gave them, so the
  public tracker, the gauges and the screen read one store.
- **The register**: `cboe-vix-csv`, `ccil-yields`, `coinbase-ticker`, `nseix-live` and `nseix-bhavcopy` are now in use (Part 7), with their
  endpoints and notes brought up to date; new row `worldbank-wdi` (group `em-economies`, "Emerging economies beside India", named in `topics.py`).
- **The job** `world-screen` (`refresh-world-screen --max-minutes 2`; every 5 minutes, SLA 1 hour, 70 MB, priority 26; docs/JOBS.md): reads only
  the feeds that are due, records each source's health on its register row (Console > World sources), keeps every reason in `macro_meta`
  `world.screen`, and clears the cached answer. Measured from a cloud machine on 7 Dec 2026 with every feed due: 5.7 s; a run with NSE IX and
  Coinbase only: under 3 s.
- **The route** (`backend/finlit/world/screen_api.py`): `GET /api/world/markets`, public, one cached answer (D60).
- **The page** `/world/markets` ("World markets", `frontend/src/pages/WorldMarkets.tsx`; tile `components/world/MarketTile.tsx`; data
  `lib/worldMarkets.ts`; styles `styles/world-markets.css`, prefix `wmk-`): how many markets have a figure and how many trade now, GIFT Nifty with
  its contract, last trade, NSE IX's session line and the gap to the Nifty 50's close, the overnight India proxies when it is stale, then the Live strip (Part 25's
  wrapper, `components/world/LiveWidget.tsx`), then the
  tabs (the address keeps the tab: `/world/markets?tab=crypto`), FinLit gauges as compact tiles ("Computed by FinLit ...", each linking its
  method) and the emerging-markets table (index level and move, GDP growth, inflation, current account, reserves, each with its year; India's
  row marked). Side column: how to read a tile, where the markets are (the dashboard's globe, `components/dashboard/GlobalMarkets.tsx`), every
  credit line in use, Report a problem, the disclaimer. Linked from Markets today's World
  markets section ("All world markets") and the Markets menu (New for 14 days); classified public and indexed in `seo.py`.
- **Lab branches, ported by hand**: lab-global-nonus's `gift_cue` and `parse_nseix` (GIFT Nifty from NSE IX; NSE's own market status was not
  ported, as nseindia.com refuses FinLit's server addresses) and lab-global-em's country list and `latest_two` (the World Bank figures) with its
  Yahoo index symbols. Not ported: lab-global-flow's `global_flow.py` and lab-global-nonus's `world_flow.py`, which are company-by-company flow
  boards for the Trading Lab (Nasdaq's screener, a hundred home-market companies), not the cross-asset screen.
- **Proof**: `backend/tests/test_world_screen.py` (the readers on answers saved in `tests/fixtures/world/screen/`, each tile's source choice and
  its dash with the reason, a holiday and a weekend, the 15-minute rule, the ADR table, the job against fake sources with the User-Agent of every
  request, a paused and a silent source, Yahoo's 429, the route and its cache, the register, the job's declaration, the wording of every line),
  `frontend/src/pages/WorldMarkets.test.tsx`, screenshots in `docs/tasks/588-checklist.md`.
- **Open**: Chile's IPSA has no free index source read yet (its row says so); MCX prices (the design report's "MCX via Dhan") are not on the
  screen yet: the same goods show as COMEX and NYMEX futures and the Pink Sheet's monthly prices; Part 8's policy meetings and macro tiles are on
  `/world/calendar`; the pre-open brief (Part 11) can read GIFT Nifty and the proxies from this answer.

## Part 8: what is in place

- **The tables**: migration 192 (`backend/finlit/migrations/192_world_calendar.sql`) adds `econ_events` (one row per release or meeting: a
  stable `key`, `country`, `code` and `title`, `scheduled_at` in UTC with `all_day` and a `time_note`, `importance`, `category`, `driver`,
  `event_type`, `india_angle`; `actual`, `consensus` and `prior` as the source printed them, with `values_source` and `values_at`; the
  forecast cell's `forecast`, `forecast_kind` (nowcast or survey), `forecast_source`, `forecast_as_of` and `forecast_url`; `source_id` and
  `source_url` (a register row), `status` (scheduled, released, cancelled), `edited` and `updated_by`) and `econ_nowcasts` (the Cleveland Fed's
  CPI and PCE nowcasts by target month and measure, with the day each was made).
- **The sources** (register rows, Part 0): `nasdaq-econ-calendar`, `fomc-calendar`, `ecb-mpm-calendar`, `boj-mpm-schedule` and
  `cleveland-fed-nowcast` in use; `rbi-mpc-schedule`, `bls-schedule` and `peer-results-ir` (new topic `calendar-peers`) entered by editors.
- **The code**: `world/calendar_data.py` (the catalogue, D50: countries, categories, 111 release patterns with importance, driver, event type
  and India angle, the official meetings with their local decision times, the peers, the macro tiles), `world/calendar.py` (the parsers for
  Nasdaq's JSON, the three meeting pages and the nowcast file; New York and local times to UTC, tested across both daylight-saving changes; the
  merge, D49; the forecast cell and blank reasons, D51; the job), `world/calendar_api.py` (the routes below).
- **The job**: `world-calendar` (`refresh-world-calendar --max-minutes 3`; `jobs/registry.py`: priority 25, 120 MB, limit 6 minutes, MORNING and
  AFTER_CLOSE plus the release-window probe every 5 minutes, SLA 30 hours; docs/JOBS.md; D52). Measured on the build machine: about 112 MB at
  its peak and 18 s for a full read. A source that fails is recorded on its register row and the run is partial; the other steps carry on.
  Freshness dataset `world_calendar` (14 hours, 30 hours late), from the last full read of Nasdaq's calendar.
- **Routes**: `GET /api/world/calendar?from=&to=` (the events by IST day, each with its importance, category, driver link, India angle, actual,
  forecast cell, prior, surprise, blank reasons, source and as-of; the countries found; the three tile groups; the sources' state; Redis 2
  minutes), `GET /api/world/calendar/markers?from=&to=&min=` (high-importance events, one line each, for chart markers). Both open to everyone
  once the `world_desk` switch is on and to administrators always (403 `desk_closed` for anyone else). Administrators:
  `GET|POST /api/world/admin/calendar`, `PUT|DELETE /api/world/admin/calendar/{id}` (an editor's row is removed, a source's row is marked
  cancelled) and `POST /api/world/admin/calendar/import` (a yearly list as CSV, at most 400 rows, checked first, then saved all or nothing);
  every change audited; titles, angles and notes pass FinLit's word check.
- **On the page**: `/world/calendar` (`frontend/src/pages/WorldCalendar.tsx`, `lib/worldCalendar.ts`, styles `styles/world-calendar.css`, prefix
  `wdc-`), no menu entry until Part 6 (D11). Three tile groups: policy meetings (the Fed, ECB, Bank of Japan and RBI: next date in IST, last
  decision, the Atlanta Fed odds link), business surveys (each PMI's latest reading, its change, above or below 50, a small line of the readings
  kept, its credit) and world macro, read for India (Part 1's rows with source, delay, as-of, day and week change, the driver link
  `/world/drivers/<code>` and the India angle). Then the calendar: filters for country, importance and category (kept in the address), a list of
  each IST day's events (a table on desktop, cards on a phone) or a Monday-to-Sunday week, and a TradingView calendar tab (Part 25's wrapper).
  Members see the "not open yet" card while the switch is off. Console > World calendar (`components/admin/WorldCalendarAdmin.tsx`): add or
  edit one event, check and save a yearly list, the rows from yesterday to 13 days ahead with edit and remove or cancel.
- **Chart markers**: `components/world/EventMarkers.tsx` places the markers route's events on a date range; it is not yet drawn on any chart.
- **Not yet**: the Fed odds figures (Part 26); PMI history before FinLit began reading; India's activity pulse and the world factors in
  `macro_indicator_defs`; the NY Fed Staff Nowcast and the Philadelphia Fed survey read by the job (entered by editors for now).
- **Proof**: `backend/tests/test_world_calendar.py` (recorded answers in `tests/fixtures/world/calendar/`), `frontend/src/pages/WorldCalendar.test.tsx`,
  `frontend/src/lib/worldCalendar.test.ts`, `frontend/src/components/admin/WorldCalendarAdmin.test.tsx`; `docs/tasks/582-checklist.md` and
  `docs/tasks/582-shots/`.

## Part 11: what is in place

Part 11, the India pre-open brief and the evening wrap (task #641; D89-D92).

- **The table**: migration 211 (`backend/finlit/migrations/211_world_briefs.sql`) adds `world_briefs`: one row per IST day and edition (morning,
  evening; unique), the kind of day (trading, weekend, holiday), when it was built, the template version, the headline lines, the full body
  (every figure with its source, delay, as-of or reason), the AI text and its note, the lines the word check refused, the sources used and the
  run's record (seconds, errors, the AI attempt, late or not).
- **The code**: `world/brief.py` (the edition owed now; the kind of day; each part read from the stored tables: Part 7's screen and gauges, the
  FBIL rate in `macro_points`, `flows_daily`, the Nifty 50 in `flows_index`, the day's `daily_candles` with `company_classification`, Part 8's
  `econ_events`, Part 6's stories and Part 10's impact cards; the headline lines; the word check `problems` (Part 0's plus opening calls and
  forecasts); the optional AI prose through the router's `brief` task; the job `refresh`), `world/brief_api.py` (`GET /api/world/brief`).
- **The job**: `world-brief` (`refresh-world-brief --max-minutes 3`; options `--edition auto|morning|evening`, `--date`, `--force`, `--no-ai`;
  `jobs/registry.py`, docs/JOBS.md; D89). A part that cannot be read makes the run partial and says so in its place; the others carry on.
- **On the page**: `/world/brief` (`frontend/src/pages/WorldBrief.tsx`, `lib/worldBrief.ts`, styles `styles/world-brief.css`, prefix `wbr-`),
  linked from the Global Desk's bar; no menu entry (D11). A one-line header (`BRIEF_HEAD`, never cut on a phone); the edition's name, day and
  label, a picker for the past editions, the headline lines with their sources, then (Gold and Platinum) each part as figures with their source
  line or a dash and the reason, the stories with how each reaches India, the calendar with its India angles, and the disclaimer. Dashboard card
  `components/dashboard/WorldBriefCard.tsx` (widget `worldbrief`).
- **Not yet**: the Fed path odds (Part 26's policy path); a list of NSE holidays of its own (holidays are read from the calendar's India rows);
  the AI prose shows only once an AI provider is set up in Console > AI quotas.
- **Proof**: `backend/tests/test_world_brief.py` (a weekday, a weekend, a US holiday, an NSE holiday, the evening wrap, every source missing, a
  store that cannot be read, the AI text checked, the route's gate and plans, the job's declaration), `frontend/src/pages/WorldBrief.test.tsx`;
  `docs/tasks/641-checklist.md` and `docs/tasks/641-shots/`.

## Part 12: what is in place

- **The gold set**, `backend/finlit/world/gold_set.txt` (version 2026-12-10.1, 300 stories, D77) and `backend/finlit/world/gold.py`: the parser,
  `score()` (Part 2's matcher and Part 10's tagger run on each headline as the desk runs them), the floors and the figures they were set from,
  the agreement between labellers (D78), the nightly check and its alert. The file's header holds the labelling rules and says who wrote each
  label: every first label is machine-written by an AI coding session (auto-569, auto-592 and auto-637: tasks #569, #592 and #637), not a person's.
- **The tables**, migration 204: `world_gold_labels` (the team's second labels), `world_gold_runs` (each scoring with the versions, the figures,
  the floors in force, the floors missed and up to 60 stories it got wrong; kept 400 days) and `world_corrections` (the log; edits and deletes
  refused by a trigger).
- **The job** `world-gold` (`refresh-world-gold --max-minutes 2`, daily at 21:40 IST, light, 120 MB, limit 5 minutes, SLA 30 h; `docs/JOBS.md`;
  LIMIT_POLICY). Rules only, no outside request; a score under a floor is an admin alert, never a failed run.
- **Freshness per lane** (D79), `backend/finlit/jobs/freshness.py` (`Lane`, `WORLD_LANES`, `judge_lane`, `lanes_public`): eight lanes in
  `/api/jobs/status` with the late sources named; `world_calendar` reads stale with Nasdaq named while Nasdaq's calendar fails and the calendar
  holds data; the offloaded tasks (`world/offload/ledger.py`) read stale or late with the reason instead of unknown.
- **The routes**, `backend/finlit/world/quality_api.py`: public `GET /api/world/methodology` (Redis 5 minutes, dropped on a change);
  administrators: `GET /api/world/admin/health`, `GET /api/world/admin/gold`, `POST /api/world/admin/gold/{story}/label`,
  `POST /api/world/admin/gold/check`, `POST /api/world/admin/corrections`, `POST /api/world/admin/corrections/{id}/withdraw` (each change audited).
- **The AI counts**: `ai/quota.py` `facts_only()` and `facts_only_today()`; `ai/router.py` counts each call that ends on the facts-only result.
- **The pages**: `/world/methodology` (`frontend/src/pages/WorldMethodology.tsx`, `lib/worldQuality.ts`, `styles/world-quality.css`, prefix
  `wq-`), linked from `/world/sources` and from the impact card's as-of line; Console > World health (`components/admin/WorldHealthAdmin.tsx`):
  lanes and offloaded tasks, the gold set with "Score now", the runs and the misses, the labelling view, the corrections log and the AI usage.
  There is no desk footer yet (Part 6); the desk's footer links the page when Part 6 builds it.
- **Proof**: `backend/tests/test_world_gold.py` (the file, the versions, the floors, the recorded figures, the maths of the scores and the
  agreement, the job, the stored run and the alert), `backend/tests/test_world_quality.py` (each lane's limits, the calendar stale naming Nasdaq,
  no address or key name in a public detail, no world dataset unknown while data exists, the supervisor forcing the calendar job and then
  alerting `stale:world_calendar`, the corrections trigger and checks, the routes end to end, the AI counts without key names),
  `frontend/src/pages/WorldMethodology.test.tsx`, `frontend/src/components/admin/WorldHealthAdmin.test.tsx`; `docs/tasks/637-checklist.md` and
  `docs/tasks/637-shots/`.
- **Findings for Part 15** (the rules were not changed here): the last run's 70 misses include a neighbour's central bank read as the RBI (the
  Reserve Bank of Australia), a commodity named like crude read as crude oil (mentha oil), a chip maker read as AI spending, and India stories
  with no driver and no Indian name linked (26 India misses). Console > World health lists them.
- **Open**: second labels from the team (the agreement figures fill as they come); Part 7's screen lane once Part 7 exists; the desk footer link
  with Part 6.

### Calibration against returns: Part 15 adds it

Part 12 measures the method only: whether a tag, a link or an India reading matches a careful reader's label. It does not measure whether a
tagged story was followed by a market move, and the desk publishes no hit rate. Part 15 adds that calibration: for each driver and channel, how
often and how strongly the sectors it names moved after a tagged story, from Part 14's factor statistics and event studies, with the look-ahead
rules of D67, shown as a calibration table beside the gold set's scores and used to weight the reasoning it gates. Part 15 (task #643) built the tiers on Part 14's
figures and left the table open until enough typed stories exist (see "Calibration against returns: open" under Part 15).

## Part 13: what is in place

13a, the data layer, is in place; 13b, reading the figures out of annual reports with the AI router, is in place too ("Part 13b: what is in place" below).

- **The tables**: migration 200 (`backend/finlit/migrations/200_company_exposure.sql`) adds `company_exposure` (D61: one row per company
  figure or industry default, with its basis, source address, page, quoted text, quote check, note, extractor and time, confidence, reviewer
  and time, status waiting / accepted / rejected / replaced / default, reason and version; the database's own checks keep a default free of
  any company or document and an accepted figure tied to its found quote) and `company_exposure_changes` (every change: action, old and new
  row, reason, who, when; a trigger refuses any edit or delete).
- **What is seeded**: 248 industry defaults (D62) from the Stress Lab's table, over 71 levels (all companies, sectors, industries and basic
  industries), labelled "Industry default", written by `world/exposure.py` `sync_seed` on start when the file changed. **No company figure is
  seeded.** FinLit holds no annual-report text in its local stores, FinEdge's segment data is by business, not by region, and no US FDA data
  is stored, so there is no disclosed figure with a quoted page to start from; a figure comes in only through the Console from a report FinLit
  stores (`document_pages`, which the live server fills), or from 13b.
- **The code**: `backend/finlit/world/exposure.py` (the catalogue, the labels, the quote check, the figure-in-quote check, the defaults and
  how they resolve, propose, review, the company view, the Stress Lab hook) and `world/exposure_api.py` (the routes below).
- **Routes**: `GET /api/world/exposure/{symbol}` (D64). Administrators (role, sign-in code, Origin, CSRF; audited):
  `GET /api/world/admin/exposure` (the queue by status and company, the counts, the defaults by level, the catalogue),
  `GET /api/world/admin/exposure/documents?symbol=` (the company's stored reports), `POST /api/world/admin/exposure/check` (the quote check
  before saving), `POST /api/world/admin/exposure` (add a figure, kept waiting), `POST /api/world/admin/exposure/{id}/accept`, `/correct` and
  `/reject`, `GET /api/world/admin/exposure/{id}/changes`.
- **Console > Company exposure** (`frontend/src/components/admin/ExposureAdmin.tsx`, styles `styles/world-exposure.css`, prefix `wex-`):
  the tabs Waiting, Accepted, Rejected and Replaced with their counts and a company filter; each figure with its line, the quote, the page
  text around it with the quote marked, the check (found or not, and whether the figure is written in the quote), the page and report link,
  who added it and when, and the extraction confidence; Accept, Correct, Reject and the changes list; "Add a figure from a stored report"
  (the company's stored reports, the type, metric, unit, figure, page, quote and note, checked before it is added); the industry defaults by
  level, under their label.
- **The Stress Lab** (D64): `finlit_technicals/stress.py` `lookup(company=...)`, `finlit/stress/service.py` and `stress/page.py`'s source
  labels. This closes the Stress Lab's 50-company to-do in the code: the 50 rows are now entered as quoted figures in the Console, and the
  older CSV loader (`docs/stress/README.md`) still works for the table's company rows.
- **No new job in 13a** (13b adds `exposure-extract`). No member page yet: the figures reach members through the Stress Lab and, since task
  #647, through Part 18's Global links on the company report, sector pages and fund pages.
- **Not yet**: US FDA site status from the agency's own lists. Reading the figures out of the stored annual reports is 13b (below).
- **Proof**: `backend/tests/test_world_exposure.py` (the catalogue and its wording; the defaults equal the Stress Lab's lookup for every
  sector, industry and basic industry; the quote and figure checks; the Stress Lab hook; the seed once and its changes; propose, accept,
  correct, reject and replace with the change rows and audit entries; the database's own refusals; the Stress Lab reads accepted figures; the
  route's gate and cache; the Console routes), `frontend/src/components/admin/ExposureAdmin.test.tsx`; `docs/tasks/589-checklist.md` and
  `docs/tasks/589-shots/`.

## Part 13b: what is in place

Task #638, decisions D81-D84. Cited extraction: figures read out of the annual reports FinLit stores, each with its page and exact quote, into
Part 13a's waiting queue. Nothing becomes a company fact without an administrator.

- **The job** `exposure-extract` (D81; docs/JOBS.md): weekday nights, every 30 minutes, new reports within a month, then the largest companies.
  `python -m finlit.worker exposure-extract --max-minutes 10 [--limit 40] [--symbol SYM]` (`--symbol` reads one company's reports only).
- **The code**: `backend/finlit/world/exposure_extract.py`: page pre-selection (D82), the prompt and strict schema, the quote judge, the
  spare-call router (`ExtractRouter`), the queue, one report's pass, the run, the Console status, and the evaluation harness (D84).
  `ai/clients.py` now reads each provider's token counts (`Reply.usage`) and `ai/router.py` returns them (`Result.tokens`).
- **The tables** (migration 205, `migrations/205_exposure_extract.sql`): `exposure_extract_runs` (each run: status ok / waiting / failed, the
  wait's reason, reports read and sent, calls, tokens, proposed, held, rejected, duplicates, providers, prompt and rule versions),
  `exposure_extract_reports` (each report pass: link, symbol, year, the stored copy's time and page count, the chosen pages' hash, pages and
  why each was chosen, state done / no_pages / failed, attempts, provider, calls, tokens, the outcomes and the types the answer says are not
  disclosed; unique on link, hash, prompt and rule version) and `exposure_extract_items` (each figure the model gave, with its outcome and
  reason, and the waiting row it became). The unit check of `company_exposure` takes `inr_mn` and `inr_lakh`.
- **Route**: `GET /api/world/admin/exposure/extraction` (administrators): the last run and the last 10, the totals of the current versions
  (reports read, figures proposed, held, rejected, duplicates, accepted and rejected by a reviewer, waiting), the reasons figures were
  rejected, the reports still to read (new and older), each provider serving extraction (state, calls used and left today, the spare floor,
  extraction calls today, its reset, its key names with set or not set; never a value), the window and whether it is open, and the offload
  line. The queue's rows (`GET /api/world/admin/exposure`) carry `extraction` for a figure the job added: provider, run, held, and why its
  page was chosen.
- **Console > Company exposure**: each waiting extracted figure shows who added it ("AI extraction: " and the provider), its run, held or
  not, "Page N: Chosen for ..." and the quote marked in the text around it on the stored page (13a's view); the block "Extraction from
  annual reports" shows the last run, the totals, the reports to read and each provider's free calls with its key names.
- **Keys** (owner steps; names only, values only in `/opt/finlit/.env.aws`): `WORLD_GEMINI_API_KEY` (Gemini's light model, first),
  `CLOUDFLARE_AI_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` (Workers AI, second), `GROQ_API_KEY` (Groq, third); each provider's model id in Console >
  AI quotas. Listed in `deploy/aws/.env.aws.example`. With none set, every run waits and says which key is not set.
- **The evaluation set** (D84): 16 real reports, 44 hand-checked figures in 14 companies, 2 companies with none. With a model that copies
  the hand-checked figures exactly, the pipeline keeps 41 of the 44 (the 3 others are on pages the selection does not send) at 100%
  accuracy and rejects every type not disclosed; a careless model's wrong page, invented quote and misread figure are rejected or held.
- **Open**: (1) the live score: the plan's 50 companies and its 95% bar need a provider key on the server, then `evaluate` with the router
  (the set has 16 reports today); (2) **18 of the 44 hand-checked figures sit after page 120** (mostly the segment notes of the financial
  statements, Ind AS 108), and doc-history keeps the first 120 pages of a report, so the job cannot read them until more pages are stored;
  (3) the selection misses 2 of 27 fact pages (a directors' report line in ₹ lakh and an MD&A sentence); (4) no offload runner for
  extraction (Part 24), so a used-up quota waits for the next weekday night.
- **Proof**: `backend/tests/test_world_exposure_extract.py` (selection on the real pages; every quote on its page; the judge's outcomes; the
  harness with stubbed models; end to end through the router into the queue with runs, pages, provider, tokens and outcomes; idempotence;
  a used quota, a rest, no key and a minute cap as waits; a failed answer retried after a day, three times; the spare floor; the Console
  routes; the job, the migration, the key names and the wording), `frontend/src/components/admin/ExposureAdmin.test.tsx`;
  `docs/tasks/638-checklist.md` and `docs/tasks/638-shots/`.

## Part 14: what is in place

Part 14a, factor statistics (task #590; D65-D68). How the 35 FinLit sectors and the 500 largest companies have moved with 15 world series over
the last 250 and 750 Indian sessions, as immutable snapshots, computed on Part 24's offload path. Every figure describes the past and carries its
sample; none is a forecast or a cause. 14b (analogs and event studies, task #639) is in the section after this one.

- **The arithmetic**, `backend/finlit/world/offload/factors.py` (standard library only; the GitHub runner and the server's fallback run the same
  code): beta (least squares with an intercept), the Newey-West standard error (Bartlett kernel, lag floor(4 (N/100)^(2/9)), factor N/(N-2)),
  t, R squared, sign stability over 5 blocks, N, sample start and end. "N too small" below 125 pairs (250 window) or 375 (750 window). The
  snapshot id is the as-of date and a hash of the canonical inputs, so the same inputs always give the same snapshot.
- **The 15 factors** (all from stores FinLit already fills; each with its session lag and publication lag, D66 and D67): Brent (EIA), gold, the
  US 10-year and 2-year yields (H.15), the broad dollar index (H.10), the FBIL rupee, the S&P 500, Nasdaq Composite, Nikkei 225, Hang Seng,
  FTSE 100, DAX (`world_quotes_daily`, the one source with the most days), and three FinLit gauges from Part 26 (the overnight India signal, the
  US rate lead of the dollar gauge, shipping-lane stress; `world_gauges` at their newest formula version). The overview route names each
  factor's source, observations, first and last date.
- **The export**, `world/offload/tasks.py` `export_factor_betas`: the last 751 full sessions of `daily_candles` up to the as-of date (a day
  counts when at least half the usual number of companies traded), the 35 sectors' equal-weighted daily returns worked out in SQL, the closes
  of the 500 largest companies (100 for the reduced run), and `known_series(as_of)`. About 1.6 MB gzipped.
- **Storage**, migration 201: `factor_beta_snapshots` and `factor_betas` (D65). `validate_factor_betas` checks every row (the entity, factor,
  window, status, that an "N too small" row carries no figure, ranges, the sample inside the as-of date, the snapshot id against its inputs
  hash, a full run holding at least half of the sectors and companies it was sent); `write_factor_betas` writes the snapshot as "writing", copies the rows, marks it
  complete in the same transaction, and keeps the newest 15 (always the newest full one).
- **The job**, `impact-stats` (`worker.py impact-stats --max-minutes 3`, every 30 minutes on weekday nights only, Monday to Friday 23:00 to
  03:30 IST, limit 8, SLA one snapshot per trading session; docs/JOBS.md): it runs Part 24's dispatch for this one task (`dispatch.run(...,
  job="impact-stats")`; offload-dispatch now dispatches only its own tasks). Workflow `.github/workflows/offload-factor-betas.yml`
  (workflow_dispatch with the run id; backup schedule 02:41 IST Tuesday to Saturday; the same lint, sparse checkout and a
  read-only token). When the runner does not deliver by its 150-minute deadline, or no dispatch key is set, the server computes the reduced
  version (the 35 sectors and the 100 largest companies); the job is then partial (degraded) and the last full snapshot stays readable for
  every other company. Measured on 7 Dec 2026 with a production-sized store (1,200 companies over 1,150 sessions): the reduced run 7.2 s and
  a 164 MB peak for the whole job process (registry weight 200 MB); the full compute 4.6 s and 118 MB on the runner, its export 3.5 s.
- **Status**: `/api/jobs/status` has `factor-betas` as an offloaded row (SLA one session, 16 h), the freshness report dataset
  `offload_factor_betas` (its age counted in weekday hours, so Friday night's snapshot is still fresh on Monday), and Console > Data health >
  Offloaded work shows the task with its own "When" line.
- **The read route**, `world/betas_api.py`: `GET /api/world/betas` (the newest snapshot, its factors with source and lags, the sectors held,
  the method, windows and thresholds) and `GET /api/world/betas?entity=sector:<code>|stock:<SYMBOL>[&factor=][&window=]` (each figure with
  N, the sample start and end, the N needed, the snapshot and one plain line: "Over 250 sessions from 2 Dec 2025 to 4 Dec 2026, Automobiles
  moved on average 0.42% with each 1% move in the S&P 500 on the same sessions (standard error 0.05, t 8.4, R squared 0.21; the sign held in 5
  of 5 blocks)."). No member page yet: Parts 17 and 18 show them.
- **History**: the 750-session window needs about three years of each factor; the world store keeps about 14 months of most series
  (`markets.KEEP_D`), so most 750-session figures say "N too small" until a deeper history is loaded (open).
- **Proof**: `backend/tests/test_world_factor_betas.py` (known betas recovered from synthetic series for each kind and lag; a wrong alignment
  recovering nothing; the Newey-West error against the matrix formula; sign stability; the "N too small" edge at 124/125 pairs; holidays and
  splits; the look-ahead filter and an as-of export unchanged by later data; reproducible snapshot ids; no causal or advice wording; the
  weekday-night rule; the export's sectors, companies and lags; stored, duplicate and refused results; the UPDATE trigger; the job's dispatch,
  fallback and weekday-hours freshness; retention; the route's gate and answers), `test_world_offload.py`, `OffloadAdmin.test.tsx`;
  `docs/tasks/590-checklist.md` and `docs/tasks/590-shots/`.

## Part 14b: what is in place

Part 14b, analogs and event studies (task #639; D85-D88). What the 35 FinLit sectors did against the Nifty 500 in the sessions after past
episodes of a sharp move in Brent, the US 10-year yield, the rupee and the broad dollar, and around dated world events, as immutable snapshots
on Part 24's offload path. Every figure describes the past and carries N, its sample and the method; none is a forecast or a cause.

- **The arithmetic**, `backend/finlit/world/offload/analogs.py` (standard library only; the GitHub runner and the server's fallback run the
  same code): the eight triggers and their episodes with the cooling-off (D85), the analog statistics (D86), and the event studies with the
  market-model beta, the CARs, the sign test and the seeded placebo draws (D87). The snapshot id comes from the inputs hash (D88).
- **The export**, `world/offload/analog_tasks.py` `export_analog_stats`: the Indian sessions of the last 1,200 calendar days up to the as-of
  date (all that `daily_candles` keeps), the four trigger series as known on the last session (Part 14a's `known_series`), the 35 sectors'
  daily returns (Part 14a's `sector_returns`), the Nifty 500 from the index store, the events (the three rules applied to the last 200 days of
  `news_items`, each event added once to `world_event_log`; then every logged event published and stored by the end of the as-of date), and in
  full scope the closes of the companies named in US FDA events. About 0.2 MB gzipped.
- **Storage**, migration 206 (D88). `validate_analog_stats` checks every episode (dates, side and threshold, no overlap, the cooling-off),
  every statistic (an `n_too_small` row carries no figure; `ok` needs N of 8 or more and q1 <= median <= q3; the sample on or before the as-of
  date), every event statistic and event (dated on or before the as-of date, day 0 not before publication), and the snapshot id against its
  inputs hash; `write_analog_stats` writes the snapshot as "writing", copies the four tables, marks it complete in the same transaction and
  keeps the newest 15.
- **The job**: the same `impact-stats` job (weekday nights only, Monday to Friday 23:00 to 03:30 IST) now sends both tasks, factor-betas then
  analog-stats (`worker.py impact-stats --force fallback --task analog-stats` runs one of them now). Workflow
  `.github/workflows/offload-analog-stats.yml` (workflow_dispatch with the run id; backup schedule 02:56 IST Tuesday to Saturday; the same
  lint, sparse checkout and read-only token). Measured on 10 Dec 2026 on a copy of the production-sized bench store (1,200 companies over
  1,150 sessions, 280 logged events): both reduced runs in one job process 9.5 s and a 176 MB peak (analog-stats alone 5.9 s and 164 MB;
  the registry weight stays 200 MB); the full export 2.8 s and the full compute 1.7 s (92 MB).
- **Status**: `/api/jobs/status` has `analog-stats` as an offloaded row (SLA one session, 16 h, weekday hours), the freshness dataset
  `offload_analog_stats`, and Console > Data health > Offloaded work shows the task with its episodes per rule, its events per kind and how
  many figures have N of 8 or more.
- **The read routes**, `world/analogs_api.py`: `GET /api/world/analogs` (the snapshot, each trigger's rule, series, source, publication lag
  and episodes, the method and the cooling-off) with `?trigger=`, `?sector=` and `?horizon=` for the figures; `GET /api/world/events` (each
  kind: how it is found, events found and used, whether its rule is checked) with `?kind=` and `?sector=` for the figures and the events (day
  0, the item's headline, link and source). Each figure has one plain line, for example (the tests' planted data) "In 9 episodes from 17 Feb 2012 to 10 May 2013 (their
  end dates) when Brent crude rose 5% or more within a week, Test X's return over the 5 sessions after each episode, less the Nifty 500's,
  had a median of +0.50% (middle half -1.50% to +2.50%); it was above the Nifty 500's in 5 of 9." No member page yet: Parts 17 and 18 show
  them.
- **Open**: the peer guidance-cut rule is not yet checked against a hand-read set of headlines (its figures say so); the world store keeps
  about 14 months of most series and stored items are kept 180 days, so most figures say "N too small" until more history builds up in
  `world_event_log` and the series; the US FDA is not a register source of its own, so its letters come from the media lane.
- **Proof**: `backend/tests/test_world_analogs.py` (planted episodes and responses recovered exactly; the end-date session never counted;
  publication lags and open episodes; the cooling-off, overlap and gaps; basis-point and month triggers; the "N too small" edge at 7/8;
  planted abnormal returns recovered with the sign test and placebo share; day 0 at the Indian close; placebo draws reproducible; the same
  inputs give the same id; validation refusing bad payloads; the event rules; no causal or advice wording; the export, look-ahead, stored and
  refused results, the UPDATE trigger, retention, the job's fallback and the routes' gate), `test_world_offload.py`,
  `OffloadAdmin.test.tsx`; `docs/tasks/639-checklist.md` and `docs/tasks/639-shots/`.

## Part 15: what is in place

Part 15, the impact engine v2 (task #643; D97-D104). Every story the desk forms is typed (event type, actors, places, subjects, factor,
magnitude, scheduled, novelty, India relevance) by FinLit's rules first and by the AI router only where the rules cannot settle it; the stories
that pass the importance gate get an evidenced impact card above the v1 card, each sentence citing FinLit's own rules, statistics and company
filings, checked before anyone sees it, and the largest events read by the team first.

- **Typing and linking**, `backend/finlit/world/classify_data.py` (the rules, the gate's thresholds, the caps; version 2026-12-10.1) and
  `backend/finlit/world/classify.py` (`rules_type`, `keep_links`, the router prompt and its schema, `read_answer` keeping only the matcher's
  candidates, the fields, `sigma_move`, `gate`, `Spend`, the gold-set scoring and the job `run`).
- **The cards**, `backend/finlit/world/impact_v2.py`: the evidence (`gather`: Part 9's rules, Part 14's co-movement, analogs and event studies,
  Part 13's verified facts), the prompt and its hash, `check_answer` (citations, ids offered, the sign, figures, causal and advice words),
  `tier_of`, `build`, `lint`, `decide`, the plan trim `for_plan` and the reader's view. The schema the router checks is `CARD_SCHEMA`.
- **The tables**, migration 216: `story_events`, `impact_cards` (the audit table; its trigger keeps content unchanged and allows one review)
  and `world_classify_runs` (kept 90 days); the router's `impact_card` task takes the card task's provider order where none is set.
- **The job** `world-classify` (`refresh-world-classify --max-minutes 4`, every 30 minutes, light, 180 MB, limit 8 minutes, SLA 2 h;
  `docs/JOBS.md`; LIMIT_POLICY; freshness lane `world_events`). Never failed for want of the router: `waiting` with the reason.
  Fixed 11 Dec 2026 after its first live runs failed ("unsupported operand type(s) for -: 'datetime.date' and 'str'"): the factor series
  come through `offload.tasks.known_series` with ISO date strings, which `sigma_move` now reads, and the job reads every stored figure (as of
  today plus the largest publication lag, as Part 17's sector heat does), so a lagged factor such as Brent (12 days) is measured when its
  newest figure is within `SIGMA_STALE_DAYS`. Tests: `test_sigma_move` on known_series' points, the job end to end with a seeded Brent
  series, and the job on the real router path with no provider key.
- **The routes**: `v2` in `GET /api/world/stories/{id}/impact` (`world/impact_api.py`, cached a minute per card generation, trimmed per plan);
  administrators: `GET /api/world/admin/impact-cards`, `POST .../{id}/approve`, `POST .../{id}/reject` (a reason required),
  `POST .../kill` (`world/impact_v2_api.py`; every change audited).
- **The pages**: the card v2 (`frontend/src/components/world/ImpactCardV2.tsx`, types in `lib/worldImpact.ts`, styles `wim2-` in
  `styles/world-impact.css`) above the v1 card in the reading pane and on the story page; "Insufficient evidence" as a notice above v1; no v2
  card: v1 exactly as before. Console > Impact cards (`components/admin/ImpactReviewAdmin.tsx`): the queue, spend and the kill switch, the
  gate, tiers and gold-set figures, the latest cards and runs. `/world/methodology` has a paragraph on how the cards are written and checked.
- **Proof**: `backend/tests/test_world_impact_v2.py` (the gold set's event types and links against the floors, the rules alone when the
  router is down, non-candidate ids dropped, the 200 recorded cards with zero uncited claims and zero linter escapes and every planted fault
  caught, figures only from FinLit, tiers, the gate, `sigma_move`, the spend guard, the plan trim, the job end to end with a stand-in
  provider, the audit trigger, the route per plan and the review queue); `backend/tests/test_world_gold.py` (the new floors and figures);
  `frontend/src/components/world/impactCard643.test.tsx`; `docs/tasks/643-checklist.md` and `docs/tasks/643-shots/`.
- **Open**: the classify answers in CI are recorded by the building session, not by a live provider (`python -m finlit.worker
  world-classify-record` replaces them once a provider key is set, and the nightly score then measures it); the rules' 215 of 215 is in-sample;
  the calibration against returns below; the team's second labels of the event types.

### Calibration against returns: open

The tiers (D101) already ask Part 14's figures whether a sector moved with the driver in the rule's direction, but the calibration table the
plan named (for each driver and channel, how often the sectors it names moved after a typed story) needs months of `story_events` beside the
returns that followed, with D67's look-ahead rules. The table is left open until that history exists; nothing on the desk publishes a hit rate
meanwhile.

## Part 16: what is in place

Wording hardening and release flags (task #645; D105-D108).

- **One wording checker**, `backend/finlit/world/wording.py`: every part's lists moved onto it word for word, the profiles (desk, brief, stats,
  sector_heat, model, alert, strict), D5's fixed labels and the fixed disclaimer. Callers: `finlit/wording.py` (Part 0, a shim), `world/advice.py`
  (Part 4), `world/brief.py` (Part 11), `world/impact_v2.py` (Part 15), `world/sector_heat_api.py` (Part 17), the AI router's validators
  (`Spec.wording_profile`), and the corrections, calendar, channel, impact and exposure checks. The frontend's list is `lib/worldWording.ts`.
- **The fixed disclaimer**: one source each side (`FIXED_DISCLAIMER` and `withFixed()` in `frontend/src/lib/pageDisclaimer.ts`;
  `DISCLAIMER` in `world/wording.py`). The layout's Disclaimer box leads with it on every `/world` address, and every world page's own line ends
  with it. Wording itself unchanged; no new legal text.
- **Release switches**, `backend/finlit/world/flags.py` and migration 214: `world_company_stats`, `world_alerts`, `world_public_metrics`, off
  by default, stored and toggled like `world_desk` (`PUT /api/admin/features/{name}`, audited by the same route), read at most every 20
  seconds. Gates: `world/betas_api.py` and `world/analogs_api.py` (company statistics), `world/quality_api.py` (`public_metrics()`, the v2
  scores on the methodology page), `flags.alerts_released()` / `flags.alert_problems()` for Part 19. State: `/api/jobs/status` `worldFlags`,
  `/api/world/status` `flags`, Console > World health > Release switches (with what each releases), Data health > Feature switches.
- **Retention**, `backend/finlit/world/retention.py`, run by the world-gold job after its gold check (`worker.py`), its last result in
  `world_meta` (`retention:last`) and Console > World health.
- **Open**: Part 18 calls `flags.company_stats_shown()` since task #647; Part 19 calls `flags.alerts_released()` and `flags.alert_problems()` since task #648. The owner
  turns each switch on in the Console once the team has checked what it releases on the live site.
- **Proof**: `backend/tests/test_world_wording.py` (the walk over every desk string, the planted-advice walk, each part's list kept word for word,
  the labels, the router's profile, the frontend copies, every disclaimer), `backend/tests/test_world_release_645.py` (migration 214, the
  switches in both status answers and the Console, public metrics absent then present, the alerts helper, the retention keeping what is still
  needed, the world-gold job running it), the company gate in `test_world_factor_betas.py` and `test_world_analogs.py`;
  `frontend/src/pages/worldRelease645.test.tsx`; `docs/tasks/645-checklist.md` and `docs/tasks/645-shots/`.

## Part 17: what is in place

Sector heat from world events and the analog explorer (task #642; D93-D96). `/world/sectors`: which Indian sectors today's world drivers touch,
and what past episodes show. An exposure map, not a forecast; it describes, never advises, and nothing on it is ranked by a figure.

- **The heat map**, `backend/finlit/world/sector_heat.py` (pure `compute()` over planted or stored inputs; `load()` reads the stores) and
  `sector_heat_api.py` (`GET /api/world/sector-heat?window=24h|7d`): NSE's 22 sectors against the drivers active in the window (D93), each linked
  cell with its intensity, its coverage and market-move parts (D94), up to six of the channel rules behind it (the channel's mechanism line and
  the rule's own line, strength and target), its five most important stories and the desk link (D95); each column with its stories, the
  sectors it reaches and its market move in words; Sector Pulse's breadth ("stocks rising": above their 20-day average) beside each sector from
  the live release's Sectors board, or a dash and the reason (not loaded, no group, too few stocks, no figure today); the legend, the method,
  the label "Exposure map, not a forecast", the reverse note and the Global Desk disclaimer.
- **The page**, `frontend/src/pages/WorldSectors.tsx` (data and copy `lib/worldSectors.ts`, styles `styles/world-sectors.css`, classes
  `wsh-`): two tabs in the address (`tab=analogs`), the window (`window=7d`) and Map or Table (`view=table`). The grid scrolls sideways inside
  its own box with the sector column fixed, at 390 px too; each cell is a link the size of the whole cell (84 x 44, larger than its shaded
  mark), with a tooltip on hover and focus (mechanism, rules, stories) and, on a touch screen, a panel on the first tap with the stories'
  links and "Open these stories on the Global Desk". Values sit in the text tokens on their own small surface; the shade is one blue hue in
  five steps per theme (light #6aabf1 to #0e3d7e on #FCFAF5, dark #1757ac to #9dc8f7 on #121317), both passing the dataviz validator's
  ordinal checks. The table view lists every linked cell as text and every sector's breadth or its reason.
- **The analog explorer** (same page): one of 14b's eight triggers, the horizon (1, 5 or 20 sessions), and a row per FinLit sector in
  sector_master's order after the Nifty 500's own row: N, the median, the middle half (IQR), how many episodes were above the Nifty 500, and the
  sample; below 8 episodes "N too small: N of 8 needed", keeping N and the sample. The trigger's rule, series, source, publication lag and
  episodes; GDELT coverage beside each episode (articles a day where Part 5 holds those days, else the reason); the event studies by kind and
  window (N, mean and median CAR, share positive, sign test, placebo share, or "N too small"); 14b's method, caption and disclaimer.
- **Gating**: the `world_desk` switch first (the closed card), then the Gold tier (Sector Pulse's lock card with this page's points); the route
  answers 403 `desk_closed`, then 403 `plan_required`. Private in `seo.py`; FinLit AI reads it as page `world_sectors` (`ask/site_pages.py`).
- **Open**: chokepoint analogs (14b has no chokepoint trigger); GDELT coverage exists only from the day Part 5 started, so older episodes show the
  reason; the desk holds 72 hours, so a 7-day cell's desk link shows its stories of the last 72 hours (the cell lists the rest); the live check
  waits for the `world_desk` switch.
- **Proof**: `backend/tests/test_world_sector_heat.py` (the snapshot of one driver in both windows with its arithmetic; empty data; a
  move-only driver; the factor part's freshness, beta and crosswalk rules; the usual move; the breadth reasons; NSE's order and the library's
  order never moved by a figure; the driver-to-series map against the driver cards; every line through Part 0's checker with no ranking or
  causal words; the route's desk_closed, plan gate, windows, cache retirement by the tag job and the desk link listing exactly the cell's
  stories; the analog route's additions), `frontend/src/pages/WorldSectors.test.tsx`; `docs/tasks/642-checklist.md` and `docs/tasks/642-shots/`.

## Task #646: only market-moving world news (D109-D112)

- **The gate** `world/market_gate.py` with its versioned rules `world/gate_data.py` (notices, events, peers, the move powers, the Part 15
  crosswalk): one decision per story with its reason, stored on the desk's shared copy as `market` (kept, reason, code, event with its Part 15
  type, sectors and shares with how each is reached and its link, `officialEvent`, `move`, `rules`). `desk.kept(s)` is the one test the story
  surfaces use (the feed, counts and facets, the brief, sector heat, Part 15's card gate); the wire view decides each item on its own headline.
- **Narrowing** `world/narrow.py` in `wire.store_items` (D110); PIB's ministry is read from the release page (`adapters/official.py`), the EU's
  policy areas from the RSS (`adapters/feeds.py`).
- **Importance v2** in `world/desk.py` (D111); **global first** and `scope` (D112).
- **Screens**: the feed row's and the pane's sector and share links, "Why it is on the desk", a left-out story's note
  (`components/world/ReadingPane.tsx`, `lib/worldDesk.ts`); the brief's top stories carry their links (`lib/worldBrief.ts`, `pages/WorldBrief.tsx`);
  Console > World sources > "Not market-moving (last 48 h)" (`components/admin/WorldGateAdmin.tsx`, `GET /api/world/admin/gate`).
- **Proof**: `backend/tests/test_world_market_gate.py` (real government notices and media headlines, the peer rule, narrowing, the crosswalk,
  the v2 weights, gold recall, wording), the desk, brief, sector heat and wire tests updated; `frontend/src/pages/WorldDesk646.test.tsx`;
  the hand-checked samples and the by-source counts in `docs/tasks/646-sample.md`, the checklist `docs/tasks/646-checklist.md`, the screenshots
  `docs/tasks/646-shots/`. No migration, no new job.

## Part 18: what is in place

Global links on stocks, sectors and funds (task #647; D113-D116). The owner's goal: "by which we can understand that which sector can be
affected, and which shares could be affected". Each company report, Sector Pulse group page, fund page and ETF page shows the world drivers
and the Global Desk stories of the last 7 days that reach it, and how each one reaches it. Exposure, not a forecast; it describes, never advises.

- **The assembly**, `backend/finlit/world/links.py` (pure: planted inputs in, one view out): the page's NSE place (sector, industry, basic
  industry), every Part 9 rule that reaches it with its channel, strength, direction and line, Part 9's company notes, accepted filing figures
  (Part 13/13b `status='verified'`, each quoted with its source, year and page) and the industry defaults, Part 17's 7-day heat for the page's
  sector, and the stories of the last 7 days with how they link (D116). Active drivers first, then the quiet ones ("No story matched to this
  driver in the last 7 days ..."), both in the library's order. Every blank carries its reason (no NSE place, no rule, no accepted figure, no
  story, no portfolio, no placed shares, no FinLit sector for statistics, the held company statistics).
- **The routes**, `backend/finlit/world/links_api.py` (D114): `/api/world/links/stock|sector|fund|etf/...`, the desk gate, the plan check, the
  Redis copy for 5 minutes and the plan cut; statistics from 14a (`betas_api.describe`, window 250) and 14b (`analog_line`, horizon 5) for the
  driver's factor (`sector_heat.DRIVER_FACTOR`); company statistics (stock betas and event CARs) only for Platinum with `world_company_stats` on.
  Part 17's map is read through `sector_heat_api.cached_heat`, the same Redis copy the heat page uses. Every line is checked with Part 16's
  checker (profile `sector_heat`) when a view is built; the tests check every line with the strict profile too.
- **The block**, `frontend/src/components/world/GlobalLinks.tsx` (data and types `lib/worldLinks.ts`, styles `styles/world-links.css`, classes
  `wgl-`), placed by `GlobalLinksSlot.tsx` (D113) in `stock/StockPage.tsx` (section 15), `pages/SectorIndustry.tsx`, `mf/report/FundReport.tsx`
  (Portfolio tab) and `etf/Detail.tsx`. The title "Global links" with the label "Exposure, not a forecast"; "Stories in the last 7 days" (each
  with its link label, its lines and Part 15's card lines); "Drivers that reach ..." (heat, the routes with "Show every route, why and
  caveat", on a fund page the share of weight, the holdings reached and the disclosed share); "Disclosed exposure" or "Figures its companies
  disclose"; "Statistics" ("Past co-movement, not a forecast. Computed by FinLit."); the plan lock lines; "How links are found"; the as-of time
  and the page's disclaimer through `withFixed()`.
- **FinLit AI**: `ask/site_pages.py` reads the four routes for the sector, company brief, fund and ETF pages; `TOOLS_SHA256` moved in
  `tests/test_ask_sectors.py`. No new page, so no change in `seo.py`; the routes are behind the desk gate and sent privately.
- **No job, no table, no migration.** Nothing is stored; everything is read from Parts 9, 13, 14, 15 and 17 on request.
- **Market-moving only (task #646, D109)**: a company's own stories are read by id, which carries the market gate's decision kept or not;
  `links.desk_kept` lists only the kept ones (the stories reached through Part 17's heat are already the kept ones).
- **Open**: the live check on ten well-known exposures (Infosys, Asian Paints, ONGC, Muthoot, Sun Pharma ...) waits for the `world_desk`
  switch and for accepted filing figures on the live site (the screenshots use sample stories and sample figures in a local database); fund and
  ETF views read the 7-day map only to tell active drivers from quiet ones and show no sector heat; Part 15's card lines are not added on fund views; a gold or debt fund
  shows only its coverage line and the reason (channel rules cover Indian shares); a "Global links" entry in the company report's section list
  is left for when the desk opens (D113).
- **Proof**: `backend/tests/test_world_links_647.py` (direct, filing and rule labelling; a sector rule reaching every company in it; the empty
  state; each plan's cut with the company-statistics switch; the fund roll-up and its coverage; the sector group; card lines; every line through
  the strict and desk checkers; the FinLit AI pages; the routes' desk gate, plan gates, headers, cache retirement and 404s; the frontend fixture
  equal to this assembly), `frontend/src/components/world/globalLinks647.test.tsx`; `docs/tasks/647-checklist.md` and `docs/tasks/647-shots/`.

## Part 19: what is in place

Saved feeds, alerts and exposure digests (task #648; D117-D120). A member saves a Global Desk feed, gets an alert when a market-moving world
story reaches a saved feed, a holding or a watchlist stock (through FinLit's channel rules and the companies' own reports), and a daily or
weekly exposure digest in the app and, by choice, by e-mail. Exposure, not a forecast; it describes, never advises.

- **The logic**, `backend/finlit/world/alerts.py` (pure): saved feeds (`normalize_feed`, `feed_filters`, `feed_matches`, the plan's number),
  the market-gate hook (`story_is_market_moving`, which reads task #646's decision when it is on the story), how a story reaches a holding,
  a watchlist stock, a fund or a feed (Part 18's `links.py` labels), the alert's fixed template and its wording check, quiet hours, the daily
  number, the digest's assembly, its text and its mail text.
- **The job**, `backend/finlit/world/alerts_job.py`, `world-alerts` every 10 minutes (D120): the switches, the members who follow
  something, their places, funds and figures read once, the stories of the last 6 hours scored at their own latest report, queued alerts
  released or left to the digest, new alerts stored and delivered (bell, then the opt-in mail), and after the evening wrap the daily and,
  on Sunday, the weekly digest.
- **The routes**, `backend/finlit/world/alerts_api.py` (D120); the plan's numbers in `auth/entitlements.py` `WORLD_FEEDS_BY_PLAN`.
- **The pages**: the desk's "Save this feed" and saved-feed picker and its "My holdings" chip (`pages/WorldDesk.tsx`,
  `components/world/SavedFeeds.tsx`); `/world/alerts` (`pages/WorldAlerts.tsx`, tabs Alerts, Saved feeds, Preferences;
  `components/world/WorldAlertPrefs.tsx`); `/world/digest` (`pages/WorldDigest.tsx`); the account page's card; data
  `lib/worldAlerts.ts`, styles `styles/world-alerts.css` (`wfa-`). Each page prints its own line through `withFixed()`.
- **Tables**: migration 225 (`world_saved_feeds`, `world_alert_prefs`, `world_member_alerts`, `world_digests`, `world_alert_runs`).
- **Open**: task #646's market gate is not on this branch's base; the hook reads its decision once it is merged, and until then the desk's
  own measure stands in (D118). The owner turns `world_alerts` on in the Console once the team has checked it on the live site with a test
  member; until then saved feeds work and nothing is sent. E-mail goes only where Amazon SES is set up on the server. The live check of
  a member's bell, mail and digest needs a signed-in member.
- **Proof**: `backend/tests/test_world_alerts_648.py` (feeds and their limits per plan, the hook, the three link kinds, the fund roll-up,
  the template and its wording, quiet hours and the clock, the digest, the held job, the job's registry and status rows, the whole flow:
  one alert a story, quiet hours, the daily number, the digest after the wrap, the stub mail; the routes' gates, headers and 403s),
  `tests/test_world_wording.py` (every new string), `frontend/src/pages/worldAlerts648.test.tsx`; `docs/tasks/648-checklist.md`.

## Part 20: what is in place

FinLit AI and MCP on the Global Desk (task #649; D121-D124). FinLit AI answers questions about world stories, drivers, sector heat, analogs,
the brief and a page's global links from the desk's own data, cites the desk page, labels and checks its words, and the same tools are open
read-only through FinLit's MCP server. All of it is hidden while the desk is closed.

- **The tools**, `backend/finlit/ask/world.py`: seven tools (D121) over the desk's routes, each result slimmed for the model and carrying its
  desk page (`page: {title, link}`) and two notes (cite the page; the label and "Exposure, not a forecast"). `OPEN` (a context variable set
  for one answer) chooses the tool list; `ask/tools.py` `definitions(world)` builds it; `ask/pages.py` turns each tool used into the link under
  the answer. `preread` reads the right tool before the model on a desk page or for a desk subject; `note` adds the desk instructions after the
  cached prefix; `check` (desk profile plus the label check) and `ungrounded` (figures) check the answer.
- **The ask route**, `ask/api.py`: works out once whether the desk is open to the asker (`world_desk_open`), keys the answer cache apart when it
  is, prereads, and after the answer labels it (`label` in the done event and the cache) or withholds it (`WITHHELD`, stop `withheld`). The
  quota is the existing one (D4, D123).
- **Pre-answered questions**, `world/questions.py` (pure) and `world/questions_api.py` (`GET /api/world/stories/{id}/questions`, D122);
  `ask/site_pages.py` reads it for the story page.
- **MCP**, `mcp/server.py`: `tools_listing(world)`, `desk_open`, the closed line for a desk tool while closed, `/.well-known/mcp.json` naming
  the tools only while open (D124).
- **The frontend**: `components/world/AskWorld.tsx` (`AskAboutStory` in `ReadingPane.tsx`, so the reading pane and the story page;
  `AskWorldButton` on `WorldSectors.tsx`, `WorldDrivers.tsx` and `GlobalLinks.tsx`; `AskWorldBlock` inside the panel), `lib/worldAsk.ts`,
  `styles/world-ask.css` (classes `wak-`), `components/assistantEvents.ts` (`openAiAbout`, the `ASK_CONTEXT` event), `components/Assistant.tsx`
  (the subject, the at-once answers, `page` sent with a written question, the label chip), `lib/askAi.ts` (`label` on the done event).
- **No job, no table, no migration.** Nothing is stored beyond FinLit AI's existing answer cache and usage rows.
- **Open**: the #646 market gate (`world/market_gate.py`, PR #1418) changes the stories route itself, so `get_world_stories` follows it once
  merged; written answers, their label chip and the quota count need a signed-in member with FinLit AI on (checked here with a mocked model);
  the live check waits for the `world_desk` switch.
- **Proof**: `backend/tests/test_world_ai_649.py` (the tool lists closed and open with their hashes; every tool on planted routes; the closed
  line; the page links; the 26-question set with expected reads and grounded facts through `service.answer` with a mocked model; advice,
  ranking, forecast and label strings withheld; the pre-answered builder; the string walk; the questions route's gate, plans and no count; MCP
  closed and open; the ask route labelled, counted, cached and withheld), `frontend/src/components/world/askWorld649.test.tsx`;
  `docs/tasks/649-checklist.md` and `docs/tasks/649-shots/`.

## Part 21: what is in place

The terminal layout, Hindi and phone polish (task #650; D125-D132). `/world` is a desktop workspace with resizable panels, a density switch and
keyboard shortcuts; on a phone it is a hub with five bottom tabs; FinLit's own desk words can be read in Hindi.

- **The workspace**, `frontend/src/components/world/Workspace.tsx` (the bar: density, language, theme, reset sizes, shortcuts; the splitters;
  `WhenVisible`; the shortcut dialog; the phone tabs) and `WorkspacePanels.tsx` (markets, calendar, sector heat, tone, brief and drivers, each on
  its own hook and gate, loaded lazily, D125, D131); `pages/WorldDesk.tsx` puts them together; `styles/world-workspace.css` (classes `wsx-`,
  ui tokens only).
- **The keys**, `lib/worldDesk.ts` (`deskKey`: o, ?, g; `goPanel`, D127).
- **Hindi**: `backend/finlit/world/i18n.py` (the English, the checks, the view, `GET /api/world/i18n`, D128-D130), migration
  `232_world_i18n.sql`, `frontend/src/lib/worldI18n.ts` (the English copy, the language choice, `useWorldT`); `ImpactCard.tsx`, the drivers
  and the desk's labels read through it.
- **No job.** One table (migration 232), one route, no new page.
- **Open**: machine-translated headlines (D132); the Gold views of sector heat and the brief were checked with sample figures on a local build;
  the live check waits for the `world_desk` switch.
- **Proof**: `backend/tests/test_world_i18n_650.py` (the seed covers every key, no advice, numbers and codes kept, the fallback, the frontend
  English equals the backend's, the route's gate and fallback), `frontend/src/pages/worldWorkspace650.test.tsx` (layout and gates, lazy panels,
  density and sizes kept, a store that throws, the shortcuts, `/` not reaching the site search, Hindi and its fallback, sources unchanged, the
  phone tabs, no two-column phone grid); `docs/tasks/650-checklist.md` and `docs/tasks/650-shots/`.

## Lab branch triage (6 Dec 2026)

Fourteen unmerged branches were checked against `origin/main` (tip 90569d3, 7 Dec; last migration 172). The repo clone was shallow, so history was deepened with a fetch to find merge-bases; no branch was checked out or changed.

Five branches are already on main: their files match the squash commits on main (#980, #1128, #1154, #728, #741). The other nine are a stack of Trading Lab "Global" branches built on 26-29 Nov from merge-base b712053 (#965). Each one sits on top of the one before it: flow, options, mood, trade, em, companies, and then tone, nonus and trade-map as three side branches. They are 299 commits behind main. None of them adds a migration: everything they store goes into Redis keys (`lab:gflow:*`, `lab:wflow:*`, `trade:india*`, `trade:wto`, `em:wb`, `sec:companies`, `lab:gtone`, `mood:world`), so no migration number collides with main's 172. Every stacked branch conflicts with main in 16 to 20 files. The conflicts fall in two groups: the shared wiring files (`api.py`, `jobs/registry.py`, `worker.py`, `pages/OrderFlow.tsx`, `styles/orderflow.css`, `ChartZoomCoverage.test.tsx`) and the files main has reworked since (`lab/global_cues.py`, `lab/mood.py`, `OptionPulse.tsx`, `GlobalCues.tsx`, `MarketMood.tsx` and their tests). The new module files themselves add cleanly. For that reason the advice below is to port each branch's own files and wire them into the Desk by hand, not to merge the branches.

Paths below are under `finlit-platform/backend/finlit/` (backend) or `finlit-platform/frontend/src/` (frontend). Every route is Lab-gated (`lab_ctx`).

| Branch | Last commit | What it holds | On main? | Merges cleanly? | Feeds part | Recommendation |
|---|---|---|---|---|---|---|
| lab-global | 3a2c155, 26 Nov (3 commits, the last a merge of main) | Global cues: world indices, US futures, VIX, metals and gas from Yahoo chart data; US yields, Fed funds, dollar index, FX and crude from FRED; `lab/global_cues.py`, `/api/lab/global`, job `global-cues`, `GlobalCues.tsx` | Yes, as #980 (b8e4b37); its files match | No: 8 files conflict, because main moved on | 7, 8, 26 | Already on main. Main has the newer version (#1128, #1154). |
| fix/global-cues-sources | a55f09c, 29 Nov (2 commits) | Global cues reads each series from its publisher (treasury.gov, NY Fed, Fed Board H.10, EIA), with FRED only as the fallback; a deadline on the job | Yes, as #1128 (34149d5); global_cues and its tests match | No: 8 files (main has #1154 on top) | 7, 8, 22, 26 | Already on main. |
| fix/global-cues-h15 | 6afa4ad, 3 Dec (1 commit) | US 10-year and 2-year yields from the Fed Board's H.15, with the Treasury archive second | Yes, as #1154 (a11200a); identical | Yes | 8, 22 | Already on main. |
| task/294-global-markets | 7a7b013, 21 Nov (1 commit) | Dashboard "Global markets" card: `global_markets.py`, `dashboard/GlobalMarkets.tsx` and the globe | Yes, as #728 (139108f); identical | No: 8 files (main has reworked it since) | 7 | Already on main. |
| task/298-global-markets-rework | e04133e, 21 Nov (1 commit) | Globe layout rework for the card above | Yes, as #741 (1626f75); identical | No: 2 files | 7 | Already on main. |
| lab-global-flow | 42f7556, 26 Nov (7 commits; the India Option Pulse, Market mood and Global cues commits in it are already on main) | India / Global switch on Order Flow; the 500 largest US companies (price, change, volume, sector, 5-minute day path) from the Nasdaq screener (api.nasdaq.com); `lab/global_flow.py`, `/api/lab/flow/global` and `/api/lab/flow/global/money`, job `global-flow` (every 5 min in US hours); `setFlowMarket()` in `lib/flow.ts` | No: `global_flow.py` and the switch are missing | No: 16 files | 7, 17 | Port these files: `lab/global_flow.py`, `tests/test_lab_global_flow.py`, `tests/fixtures/global/nasdaq_screener.json` (the frontend switch only if the Desk reuses Order Flow). |
| lab-global-options | 70ce204, 26 Nov (8 commits) | US option open interest by strike for SPY, QQQ, IWM, DIA and the large US companies (PCR, max pain, OI change kept in Redis) from Nasdaq's option chain; `lab/global_options.py`, `/api/lab/options/global/{underlyings,expiries,chain}` | No | No: 17 files | none listed (at most 7) | Drop: no Desk part uses US option OI. The branch can stay for the Trading Lab owner. |
| lab-global-mood | 240066c, 26 Nov (9 commits) | Global Market mood: US sector headlines from the US edition of Google News (news.google.com), scored by the site's sentiment model; adds `EDITION` and the US topics to `lab/mood.py` (`/api/lab/mood`, job `market-mood`) | No: main's `mood.py` has no US edition | No: 19 files | 4 | Port these files: the US-edition and sector-topic part of `lab/mood.py` (35 lines) with its `tests/test_lab_mood.py` cases, merged by hand into main's `mood.py`. |
| lab-global-trade | 138eea6, 27 Nov (10 commits) | First version of Global trade: India's exports and imports by partner and product from UN Comtrade's public preview (comtradeapi.un.org); `lab/trade.py`, `/api/lab/trade`, job `global-trade` | No | No: 19 files | 1, 22 | Drop: lab-global-trade-map rewrites and replaces it. |
| lab-global-trade-map | f6f2576, 27 Nov (17 commits) | Global trade upgrade: world map of India's partners, a partner-by-product drill-down, and WTO world totals with India's share (api.wto.org, needs `WTO_API_KEY`); `lab/trade.py` (paced, split calls, deadline), `lab/wto.py`, `/api/lab/trade` and `/api/lab/trade/drill`; `TradeMap.tsx`, `TradeDrill.tsx`, `WorldTrade.tsx`, `tradeWorld.ts` (world-atlas, which main already has) | No | No: 20 files | 1, 22, 26 (import weights for the India commodity basket) | Port these files: `lab/trade.py`, `lab/wto.py`, the `WTO_API_KEY` line in `config.py`, `tests/test_lab_trade.py`, fixtures `trade_india*.json` and `wto_merch_totals.json`; the map and drill components if the Desk shows trade. |
| lab-global-em | b35a80a, 27 Nov (11 commits) | Emerging markets: India beside 16 economies (GDP growth, inflation, current account, trade, GDP per person, reserves) from the World Bank (api.worldbank.org), plus each country's main index from Yahoo; `lab/em.py`, `/api/lab/em`, job `global-em` (weekly) | No | No: 19 files | 1, 8, 22 | Port these files: `lab/em.py`, `tests/test_lab_em.py`, `tests/fixtures/global/em_real.json` (`EmergingMarkets.tsx` optional). |
| lab-global-companies | d926577, 27 Nov (16 commits) | US companies: 39 large US companies from their SEC XBRL filings (data.sec.gov): 10 years and 9 quarters of revenue, income and EPS, plus the balance sheet; `lab/companies.py`, `/api/lab/companies`, job `global-companies` (weekly); `UsCompanies.tsx`; first version of `docs/HANDOVER-GLOBAL-MARKETS.md` | No | No: 20 files | 13, 22 | Port these files: `lab/companies.py`, `tests/test_lab_global_companies.py`, fixtures `sec_companies.json` and `sec_raw_jpm_wmt.json` (`UsCompanies.tsx` optional). |
| lab-global-nonus | 6ea08a2, 27 Nov (17 commits) | 118 of the largest companies outside the US at their home exchanges, from Yahoo chart data (query1.finance.yahoo.com), with a region filter, per-market clocks and US$ values; `lab/world_flow.py`, joined into `global_flow.py`, job `global-flow-world` (every 10 min). Also GIFT Nifty on Global cues from NSE IX's public market watch (www.nseix.com), with NSE's market status (www.nseindia.com) as the second source | No: `world_flow.py` and the GIFT functions (`gift_nifty`, `parse_nseix`, `parse_nse_status`) are missing | No: 20 files | 7, 17, 26 (overnight India proxy) | Port these files: `lab/world_flow.py`, the `global_flow.py` combine changes, the GIFT Nifty functions from `lab/global_cues.py` merged by hand into main's version, `tests/test_lab_world_flow.py` and the Yahoo, NSE and NSE IX fixtures. |
| lab-global-tone | f098261, 29 Nov (17 commits; the tip is marked "WIP, not reviewed") | World news tone from the GDELT DOC 2.0 API (api.gdeltproject.org) for 14 topics: hourly tone and volume, a 90-day percentile, the day's headlines; `lab/gtone.py`, `/api/lab/mood/tone`, job `global-tone` (hourly, 7 s between calls); `WorldTone.tsx` | No | No: 20 files | 5 | Port these files: `lab/gtone.py`, `tests/test_lab_global_tone.py` (`WorldTone.tsx` optional). The tip says it was never tested or browser-checked, so run the full checks before using it. |

### Port order

1. **lab-global-flow**: `global_flow.py`, the US 500 base that the world board plugs into (parts 7, 17).
2. **lab-global-nonus**: `world_flow.py` and the GIFT Nifty functions (parts 7, 17 and the part 26 overnight India proxy).
3. **lab-global-em**: `em.py`, the World Bank adapter (parts 1, 8, 22).
4. **lab-global-trade-map**: `trade.py` and `wto.py` (parts 1 and 22, and the import weights for the part 26 commodity basket).
5. **lab-global-companies**: `companies.py`, the SEC XBRL adapter (parts 13, 22).
6. **lab-global-mood**: the US-edition Google News topics in `mood.py` (part 4).
7. **lab-global-tone**: `gtone.py`, GDELT tone (part 5). It goes last because it is an untested work-in-progress snapshot. Ported in Part 5 (task #579) as the DOC API enrichment of `world/coverage.py` (D39).

Drop lab-global-options and lab-global-trade. Nothing is left to port from lab-global, fix/global-cues-sources, fix/global-cues-h15, task/294-global-markets or task/298-global-markets-rework.

### Open items from the handover

The handover is `docs/HANDOVER-GLOBAL-MARKETS.md`, as of the lab-global-tone version, written 27 Nov.

- **Global cues live check.** It was never confirmed. The steps: check `/lab/flow?view=global` in all four views (desktop and phone, light and dark), check that `/api/lab/global` returns 401 to visitors, then report and post a workspace note on task 397. Global cues itself has since merged and been reworked (#980, #1128, #1154).
- **Built but never merged.** Tasks 3 to 9 never got a PR: the Global switch with the US depth, board and Money Flow; Global Option Pulse; Global Market mood; Global trade; Emerging markets; US companies; World news tone. Each was to be rebased onto main, keeping both sides in the shared wiring files, then put through lint (zero new warnings against the cap of 60), typecheck, the full vitest run and the touched backend tests, and only then opened as a PR. (Task 2, India Market mood, did reach main as #1008.)
- **World news tone is not finished.** The handover calls it "built + tested", but the branch tip says the build stopped before its checks: not tested, not browser-checked, not for merging as it stands.
- **Reddit for Market mood.** Still open. It is allowed only through an official free app that the team registers (no scraping), and nothing is built.
- **Global trade upgrades.** The world map, drill-down and WTO totals are listed as to-do in this version of the doc; they were built later on lab-global-trade-map. The WTO part needs `WTO_API_KEY` set on the server.
- **Non-US companies and GIFT Nifty.** Both are listed as to-do here. They were built later on lab-global-nonus, whose own handover names the next step: Latin America and Abu Dhabi from another free source.
- **Paid items stay skipped.** X posts and a live GIFT Nifty feed.
