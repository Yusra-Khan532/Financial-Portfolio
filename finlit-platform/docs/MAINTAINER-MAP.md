# Maintainer map: the whole platform on one page

Written 17 Nov 2026 from a full read of the repository, the team workspace and the live site. Start here in every new session, then read
`CLAUDE.md` (rules) and `docs/TASK-PROMPT.md` (how every task is done). Update this page when something on it changes.

## 1. How we work (applies to every change)

- One task at a time, by `docs/TASK-PROMPT.md`:
  1. Copy the task and the team's notes into a checklist, word for word.
  2. Reproduce each point on the live site.
  3. Fix the root cause.
  4. Prove each point with a test or a screenshot: desktop and phone, light and dark, each plan where it applies (Free, a one-area plan, Gold, Platinum).
  5. Push only when everything passes, then check the live page.
- Standing rules (`CLAUDE.md`):
  - Background jobs never stop or get weaker. The sector job runs only on weekend nights (owner, 18 Nov 2026: Saturday 23:00 to Sunday 08:00 IST, Sunday night as a catch-up, after every other job of the night; docs/JOBS.md); `SECTORS_JOB=off` in `/opt/finlit/.env.aws` switches it off.
  - Numbers are correct and current, and every blank says why.
  - Describe, never advise, and keep the disclaimer.
  - Every feature page ends with one Disclaimer drop-down, the Mutual fund screener's box (tasks #593 / #627, 10 Dec 2026). The layout draws it (`components/PageDisclaimer.tsx`, wording by section in `lib/pageDisclaimer.ts`, placed by `styles/pagedisc593.css`); a page with its own disclaimer uses `components/DiscDrop.tsx` or marks its box `data-own-disc`, and the layout's copy hides. A new page that is not a feature (company, plans, help, legal, sign-in) goes in `NOT_FEATURE`; `components/pageDisclaimer593.test.tsx` checks every route.
  - Plans: Free, Mutual Fund + ETF, Equity Portfolio, the combined plan, Gold and Platinum (owner, 27 Nov 2026, task #410); prices only in `frontend/src/landing/goliveData.js`; payments not live yet.
  - Secrets live only in `/opt/finlit/.env.aws`.
  - Servers, data, backups, caches and settings: nothing goes missing, nothing goes wrong (owner, 11 Dec 2026). No delete without a verified copy (matching checksum) somewhere else; measure the live state first, never guess; one reversible step at a time; disruptive steps only in the quiet gap 21:30 to 23:00 IST with no long job running; shared caches (Cloudflare, Redis) never mix people or plans; done only when proven live, and recorded (what changed, removed, moved, where). Full rule in `CLAUDE.md`.
  - No model names in commits or code.
- Design: the "FinLit final pages" pack (`docs/design/finlit-final-pages/`) is the final design for the pages it shows. The landing page follows its own tasks (#118–#121). Since task #407 (26 Nov 2026) it is the team's go-live pack: markup `landing/GoLiveMarkup.tsx`, interactive parts `landing/golive.js` (the pack's scripts, ported), data `landing/goliveData.js` (areas, tools, plans and their prices, recordings: change prices there only), styles `landing/golive.css`, media `public/landing/golive/`; the hero's company check reads the search index and `/api/search/quotes`.
- Shipping:
  - Work goes on a branch, then a PR on `Yusra-Khan532/Financial-Portfolio`, squash-merged when every check passes.
  - `main` reaches the live site by itself in about 10 minutes.
  - Give the founder the PR link and the live pages to check.
- Why tasks came back (22% of the first 209 were reopened):
  - "still not done" on the real page;
  - dark mode or phone width missed;
  - a fix broke a neighbouring button or card (global CSS);
  - a line of a large design pack missed.

  Since `TASK-PROMPT.md` (13 Nov) reopens have dropped sharply.

## 2. Repository layout (`finlit-platform/`)

| Folder | What it is |
|---|---|
| `frontend/` | Website. React 19, TypeScript 7 (strict), Vite 8, React Query 5, react-router 8 (`BrowserRouter`). |
| `backend/finlit/` | Research API (FastAPI, port 8000) and the job CLI. Postgres (TimescaleDB) is the source of truth; Redis is a cache only. |
| `backend/finlit_technicals/` | numpy/pandas engine for the sector and technicals jobs. |
| `site-api/backend/` | Site backend (FastAPI, port 8001, MongoDB via motor): blog/CMS, forms, AI chat (Gemini), FinLit Prism premium reports. Almost all in one file, `server.py` (about 4,400 lines). |
| `deploy/` | `start.sh` (app container), `jobs.sh` (jobs container), `scheduler.sh` (supervisor loops), `aws/` (Compose, Caddyfile, deploy and auto-deploy scripts, backups), `amfi-relay/` (Cloudflare Worker). |
| `extension/` | Chromium extension: select text on any page to get a glossary meaning or a company card. |
| `design/` | `tokens.json` and its builder. **Not wired in**: the live colours are hand-kept in `frontend/src/styles/design-system.css`. |
| `docs/` | One document per feature. `KNOWN-ISSUES.md` is the fault ledger; `JOBS.md` is the job supervisor. |

## 3. Backend (research API)

- **App** (`finlit/api.py`, `create_app`):
  - Middleware, outermost first: security headers, trusted host, CORS, body limit, Redis rate limit, model guard, gzip.
  - **Route order matters.** Specific stock sub-routers are mounted before `/api/stocks/{symbol}/{name}`. The `mfscore`, `mfscreen` and `mf_insights` routers come before `mf.router`. The catch-all forwarding to the site backend (`siteproxy.py`) is last; then `web.py` serves `frontend/dist`.
- **Stock reports:**
  - Served as pre-rendered sections from Redis, with ETags.
  - A miss queues the symbol (`ingest_queue`); the request answers 202 `queued` if it is not built in time.
- **Feature areas:**

  | Area | Modules |
  |---|---|
  | Screener | `screener/` (query language evaluated in Python), `presets/`, `advanced/` |
  | Prism | `prism*.py`, `premium.py` |
  | Mutual funds | `mf.py`, `mfscore/`, `mfscreen/`, `mf_insights.py`, `amfi_import.py` |
  | ETF | `etf.py`, `etf_vs_index.py` |
  | Portfolios | `myinvest/`, `mfportfolio/`, `etfportfolio/`, `portfolio_page/`, `diversification/` |
  | AI portfolio summary, SWOT (task #551, `docs/PORTFOLIO-SWOT.md`) | `swot/`: `swot_rules.json` (every check and threshold; the team tunes it without code), `metrics.py` (every figure, in code), `engine.py` (fires, ranks, limits), `writer.py` (the model only rewords, through the advice/number guard), `data.py` (the member's own holdings and FinLit data), `api.py` (`/api/me/portfolio-summary`, feedback in `swot_feedback`, migration 172), `ask.py` ("Summarise my portfolio (SWOT)" in FinLit AI); frontend `src/swot/` (card on `/mf-portfolio`, `/holdings`, `/my-investments`; Dashboard tile; "In your portfolio" strip on Fund and Stock pages) |
  | Sectors | `sector_*.py`, `taxonomy.py` |
  | Macro and flows | `macro*.py`, `flows*.py` |
  | Alerts | `alert*.py`, `notify.py` |
  | Accounts | `auth/` |
  | Community | `forum.py`, `page_feedback.py` |
  | MCP server | `mcp/` (21 tools; `get_bulk_block_deals` also feeds Ask FinLit AI) |
  | Bulk & block deals | `deals.py` (NSE files, the `deals` job, the duplicate rule, follow notifications), `dealsapi.py` (`/api/deals*`, `/api/me/deal-follows`); page `/ipo?view=deals` (`pages/Deals.tsx`, `lib/deals.ts`); docs/DEALS.md |
  | Sentiment of news and filings | `sentiment.py`, `filing_text.py` (jobs `news-sentiment`, `filing-text`); docs/SENTIMENT-MODEL.md (v1.0 and v1.1) |
  | Other tools | `stress/`, `outlook/`, `earnings/`, `company_brief/` |
  | Company history timeline (task #496) | `milestones.py` (migration 165): milestones the team adds in Console > Company history; public `/api/stocks/{symbol}/milestones` (published only, each with a source), page `stock/HistoryTimeline.tsx` in section 01 |
  | Global Desk (`docs/WORLD.md`) | `world/` package: the source register (`world_sources`, migration 173, seed `register_data.py`, Part 0), the adapters (`world/adapters/`, Part 22: one interface, per-host caps, conditional requests, the relay) and the resolver (`world/resolver.py`, table `world_groups`, migration 174: each fallback group served from its first healthy source; job `world-sources` every 15 minutes); public `/api/world/sources` and `/world/sources`; Console > World sources (`components/admin/WorldSourcesAdmin.tsx`: health, the source in use, a switch per source, "Check now"); the entity dictionary (Part 2, migration 180: `entities`, `entity_aliases`, `world_drivers`, `event_types`, `unresolved_mentions`; curated `world/entity_data.py`, built by `world/entities.py`, matched by `world/matcher.py` (exact, normalised, bounded fuzzy, context words; `only_candidates` is the guardrail for model calls), Wikidata names `world/wikidata.py`; job `world-entities` nightly, `world/entities_job.py`); Console > World names (`components/admin/WorldNamesAdmin.tsx`, routes `/api/world/admin/entities`, `aliases`, `mentions`, `taxonomy`: entities and aliases, candidates to approve or reject, unmatched names to link or dismiss, a matcher box; audited); weekly drift check `.github/workflows/world-drift.yml`; the `world_desk` switch in Console > Features; the widget layer (Part 25: `world/widgets.py`, the symbol map in `world_sources.widget`, migration 182; public `/api/world/widgets`; the one wrapper `components/world/LiveWidget.tsx` with its fallback tiles `LiveFallback.tsx`, on Markets today's World markets tabs; TradingView hosts in the CSP of `web.py`; optional `TRADINGVIEW_REFERRAL_ID`); the world data store (Part 1: the official series fetchers in `world/series.py`, shared with the Trading Lab; the market feeds in `world/quotes.py` (FRED index series, Twelve Data, EODHD with `TWELVEDATA_API_KEY` / `EODHD_API_KEY`); table `world_quotes_daily`, migration 183; `world/markets.py`; hourly job `world-markets`; `/api/global-markets` (`global_markets.py`) reads the store, every row with its source, delay and as-of date, or a dash and the reason when the data is missing; frontend `lib/worldRows.ts`). Offloaded compute (Part 24, `world/offload/`): the signed contract and the runner client (`contract.py`, `client.py`), the first task world betas (`betas.py`, `tasks.py`, table `world_betas`), the run ledger (`ledger.py`, table `offload_runs`, migration 181) feeding `/api/jobs/status`, freshness and the admin bell; routes `/api/world/offload/export|results/{task}` (signed, for runners) and `/api/world/admin/offload`; job `offload-dispatch` (NIGHT, `OFFLOAD_GH_TOKEN`, reduced fallback on the server); workflow `.github/workflows/offload-*.yml` with the public-log lint (`lint.py`); Kaggle and Oracle runners in `world/offload/runners/`; Console > Data health > Offloaded work (`components/admin/OffloadAdmin.tsx`); keys `OFFLOAD_SECRET`, `OFFLOAD_GH_TOKEN` |
  | Free-quota AI router (Global Desk Part 23, task #577, `docs/WORLD.md`) | `ai/` package: `providers.py` (each provider kind's address and key names, fixed in code; the data rule), `quota.py` (Redis counters per provider per provider-day, the reset clocks, the 20% morning reserve, response headers), `clients.py` (one call per kind, 429/quota errors told apart), `validators.py` (schema, candidates, numbers, rule, wording), `router.py` (the chain, one retry on the next provider, the facts-only result, the card cache `ai_cards`), `canary.py` (job `ai-canary`, daily 14:10 IST), `api.py` (`/api/admin/ai-router`); table `ai_providers` (migration 185: model ids, caps, clock, data class, priority per task, on/off; model ids are Console data only); Console > AI quotas (`components/admin/AiQuotasAdmin.tsx`, audited editor) |
  | Official wire (Global Desk Part 3, task #578, `docs/WORLD.md`) | `world/wire.py` (job `world-wire` every 5 minutes: reads every active wire source at its own pace, de-duplicates, links names through `world/matcher.py`, summaries only through `ai/router.py`, prunes after 180 days), `world/wire_view.py` (public `/api/world/wire`, open with the `world_desk` switch, administrators always; Redis a minute), adapters `world/adapters/official.py` (Federal Register, SEC 8-K, NSE, BSE, PIB, OFAC, PBoC) and `world/adapters/robots.py`; tables `news_items`, `news_item_entities`, `news_stories` (migration 189); "Latest from official sources" on `/world/sources` (`components/world/WireLatest.tsx`); optional `SEC_CONTACT_EMAIL` |
  | GDELT coverage and tone (Global Desk Part 5, task #579, `docs/WORLD.md` D37–D40) | `world/gdelt.py` (GDELT's manifests, the streamed GKG reader; Part 2's `world-entities` job uses it too), `world/coverage.py` (migration 187: `world_coverage_daily` articles, outlets and tone per entity, driver and IST day, `world_gdelt_slices`, `world_coverage_domains`, `world_tone_doc`; the linking rules; job `world-gdelt` every 15 minutes, which also hands each day's India-story organisation names to Part 2 through Redis; the DOC API enrichment ported from `lab-global-tone`); public `/api/world/tone` (Redis 5 minutes); `components/world/CoverageStrip.tsx` on `/world/sources` and the reusable `components/world/Sparkline.tsx` |
  | Media lane and stories (Global Desk Part 4, task #587, `docs/WORLD.md` D53–D56) | `world/media.py` (job `world-news` every 10 minutes: the publisher feeds, Google News searches and Currents of the media groups, adapters `world/adapters/media.py`, outlet list `world/media_data.py`; GDELT's articles handed over by `world-gdelt` from Part 5's streamed reader; canonical addresses, one row per outlet and headline, items kept 30 days), `world/advice.py` (tip and brokerage-call headlines stored with their reason, never shown), `world/cluster.py` (job `world-cluster` every 10 minutes: MinHash blocking, entity agreement, headline embeddings from `world/embed.py` (bge-small int8 ONNX made at image build by `scripts/export_embed_model.py`), anchored on the official item; fills `news_stories`; summaries only through `ai/router.py`), `world/stories_view.py` (`/api/world/stories` and `/api/world/stories/{id}`, open with the `world_desk` switch, administrators always; Redis a minute); migration 193 (`news_items` kind `media`, `news_item_vectors`); "Stories in the news" on `/world/sources` (`components/world/StoriesLatest.tsx`); optional `CURRENTS_API_KEY` |
  | Driver library and channel rule base (Global Desk Part 9, task #580, `docs/WORLD.md`) | `world/channel_data.py` (the reviewed seed: 27 driver cards with dated sources, 12 channels, 116 rules into NSE sectors, industries and basic industries, 8 company notes), `world/channels.py` (seed sync, publish check, the library and its reverse index by sector, the 180-day review reminder in the admin bell), `world/channels_api.py` (public `/api/world/drivers`, `/drivers/{code}`, `/channels`, `/sectors` behind `world_desk`, Redis 10 minutes; admin `/api/world/admin/rules`, `rules/check`, `company-rules`, `drivers/{code}/card`, `reviewed`, `versions`, audited); tables `world_channels`, `driver_library`, `driver_sector_rules`, `driver_company_rules`, `driver_rule_versions` (migration 190, versions immutable); page `/world/drivers` (`pages/WorldDrivers.tsx`); Console > Driver rules (`components/admin/DriverRulesAdmin.tsx`) |
  | Story impact cards (Global Desk Part 10, task #592, `docs/WORLD.md` D73–D76) | `world/tag_data.py` (the versioned rules: 27 drivers, publishers, weights), `world/impact.py` (the tagger and job `world-tag` every 10 minutes: new or changed stories of 7 days into `story_drivers`, migration 203; GDELT themes kept on items by `world/media.py` `gkg_tags`), `world/impact_api.py` (`/api/world/stories/{id}/impact` behind `world_desk`, Redis a minute; company names for signed-in members only); `components/world/ImpactCard.tsx` ("How this reaches India", reusable; under each story on `/world/sources`); gold set `backend/tests/fixtures/world/impact_gold_592.txt` |
  | Quality harness (Global Desk Part 12, task #637, `docs/WORLD.md` D77–D80) | `world/gold_set.txt` (300 labelled stories, versioned) and `world/gold.py` (scores, floors held by `tests/test_world_gold.py`, agreement, job `world-gold` daily 21:40 IST into `world_gold_runs`), `jobs/freshness.py` `WORLD_LANES` (freshness per world lane, late sources named), `world/quality_api.py` (`/api/world/methodology` public; `/api/world/admin/health`, gold labelling, corrections), migration 204 (`world_gold_labels`, `world_gold_runs`, `world_corrections`); `pages/WorldMethodology.tsx` (`/world/methodology`), Console > World health (`components/admin/WorldHealthAdmin.tsx`) |
  | FinLit gauges (Global Desk Part 26, task #581, `docs/WORLD.md` D45-D48) | `world/gauges.py` (the six versioned formulas, the job `world-gauges`, the board and detail), `world/gauge_feeds.py` (Yahoo, ECB, BoE, BoJ, PortWatch, Drewry, Pink Sheet readers), `world/gauges_api.py` (public `/api/world/gauges` and `/api/world/gauges/{id}`); table `world_gauges` (migration 191, each day with its inputs); page `/world/gauges` (`pages/WorldGauges.tsx`, tile `components/world/GaugeTile.tsx`, reusable compact) |
  | World markets screen (Global Desk Part 7, task #588, `docs/WORLD.md` D57-D60) | `world/screen.py` (the 63 tiles with their source chains and India lines, the job `world-screen` every 5 minutes, the board: GIFT Nifty with the overnight proxies, the ADR table, the emerging-markets table), `world/screen_feeds.py` (Yahoo's spark list, NSE IX's market watch and bhavcopy, Cboe's VIX, CCIL's yields, Coinbase, the World Bank), `world/screen_api.py` (public `/api/world/markets`, one cached answer); table `world_quotes_live` (migration 207); page `/world/markets` (`pages/WorldMarkets.tsx`, tile `components/world/MarketTile.tsx`, data `lib/worldMarkets.ts`), linked from Markets today |
  | Economic calendar (Global Desk Part 8, task #582, `docs/WORLD.md`) | `world/calendar_data.py` (the catalogue: importance, category, driver, event type and India angle per release; the official meetings; the macro tiles), `world/calendar.py` (Nasdaq's calendar JSON, the FOMC, ECB and Bank of Japan meeting pages, the Cleveland Fed nowcast; UTC stored, IST shown; job `world-calendar`, MORNING and AFTER_CLOSE plus a 5-minute release-window probe), `world/calendar_api.py` (`/api/world/calendar`, `/api/world/calendar/markers`, open with the `world_desk` switch, administrators always; `/api/world/admin/calendar` with the yearly CSV import, audited); tables `econ_events`, `econ_nowcasts` (migration 192); page `/world/calendar` (`pages/WorldCalendar.tsx`, `lib/worldCalendar.ts`, `styles/world-calendar.css`); Console > World calendar (`components/admin/WorldCalendarAdmin.tsx`); chart markers `components/world/EventMarkers.tsx` (not drawn on a chart yet) |
  | India pre-open brief and evening wrap (Global Desk Part 11, task #641, `docs/WORLD.md` D89–D92) | `world/brief.py` (each part read from FinLit's own tables, the headline lines, the word check with no opening calls or forecasts, optional AI prose through the router's `brief` task; job `world-brief` from 07:50 and 20:30 IST, then `brief_done`), `world/brief_api.py` (`/api/world/brief`, behind `world_desk`; the full edition for Gold and Platinum, headlines for every member); table `world_briefs` (migration 211); page `/world/brief` (`pages/WorldBrief.tsx`, `lib/worldBrief.ts`, `styles/world-brief.css`); Dashboard card `components/dashboard/WorldBriefCard.tsx` (widget `worldbrief`) |
  | Factor statistics (Global Desk Part 14a, task #590, `docs/WORLD.md` D65–D68) | `world/offload/factors.py` (the arithmetic, standard library only: beta, Newey-West error, t, R squared, sign stability, N, sample; 15 factors with session and publication lags), `world/offload/tasks.py` (task `factor-betas`: `known_series`, the sector SQL, export, validate, immutable snapshot write), migration 201 (`factor_beta_snapshots`, `factor_betas`), job `impact-stats` (weekday nights, `jobs/registry.py` `WEEKDAY_NIGHTS`; `dispatch.run(job=...)`), workflow `.github/workflows/offload-factor-betas.yml`, read route `world/betas_api.py` (`GET /api/world/betas`, behind `world_desk`); tests `test_world_factor_betas.py` |
  | Analogs and event studies (Global Desk Part 14b, task #639, `docs/WORLD.md` D85–D88) | `world/offload/analogs.py` (the arithmetic, standard library only: the eight triggers' episodes with the cooling-off, each sector's excess return over the Nifty 500 after them, event studies with CARs, the sign test and seeded placebo draws), `world/offload/analog_tasks.py` (task `analog-stats`: the event rules and `world_event_log`, the Nifty 500 from the index store, export, validate, immutable snapshot write, Console summary), migration 206 (`analog_snapshots`, `analog_triggers`, `analog_stats`, `event_study_stats`, `event_study_events`, `world_event_log`), job `impact-stats` (after factor-betas), workflow `.github/workflows/offload-analog-stats.yml`, read routes `world/analogs_api.py` (`GET /api/world/analogs`, `GET /api/world/events`, behind `world_desk`); tests `test_world_analogs.py` |
  | Sector heat and the analog explorer (Global Desk Part 17, task #642, `docs/WORLD.md` D93–D96) | `world/sector_heat.py` (the grid: NSE's 22 sectors against the active drivers, coverage from Part 10's matched stories plus the size of the driver's 14a series move, the crosswalk to 14a's FinLit sectors, Sector Pulse's breadth beside each sector), `world/sector_heat_api.py` (`GET /api/world/sector-heat?window=24h|7d`: `desk_closed`, then the Gold tier; Redis 5 minutes under the tag and cluster generations; no job, no table); the desk's `tagged=` and `reach=` filters (`world/desk.py`, `stories_view.py`); `/api/world/analogs` rows carry `order` and a trigger its GDELT `coverage`; page `/world/sectors` (`pages/WorldSectors.tsx`, `lib/worldSectors.ts`, `styles/world-sectors.css`); tests `test_world_sector_heat.py`, `WorldSectors.test.tsx` |
  | Impact engine v2 (Global Desk Part 15, task #643, `docs/WORLD.md` D97–D104) | `world/classify_data.py` (the event-type rules, gate thresholds, caps), `world/classify.py` (rules then the router's `classify` task, 25 to a call, only Part 2's candidate ids kept; fields, magnitude in standard deviations, gate, the spend guard and kill switch `world:v2:kill`, job `world-classify` every 30 minutes, gold-set scoring), `world/impact_v2.py` (evidence from Parts 9, 13 and 14, the router's `impact_card` task, citation, sign, figure and advice checks, tiers, plan trim), `world/impact_v2_api.py` (Console review queue, approve, reject, kill; audited), `v2` in `/api/world/stories/{id}/impact`, migration 216 (`story_events`, `impact_cards` audit table, `world_classify_runs`); `components/world/ImpactCardV2.tsx` (above the v1 card), Console > Impact cards (`components/admin/ImpactReviewAdmin.tsx`); gold files `world/gold_events.txt`, `world/gold_classify.json`, `tests/fixtures/world/impact_v2/cards.json.gz`; tests `test_world_impact_v2.py`; caps `WORLD_V2_CLASSIFY_CAP`, `WORLD_V2_CARD_CAP` |
  | Wording hardening and release flags (Global Desk Part 16, task #645, `docs/WORLD.md` D105–D108) | `world/wording.py` (the desk's one wording checker: every part's lists, the profiles, D5's labels, the fixed disclaimer; `finlit/wording.py` is a shim over it; frontend copy `lib/worldWording.ts`), `world/flags.py` (switches `world_company_stats`, `world_alerts`, `world_public_metrics`, migration 214, off by default; state in `/api/jobs/status` `worldFlags` and Console > World health > Release switches), `world/retention.py` (audit rows 400 days, run logs 90 days, in the world-gold job's housekeeping step); `FIXED_DISCLAIMER` / `withFixed()` in `lib/pageDisclaimer.ts`; tests `test_world_wording.py`, `test_world_release_645.py`, `worldRelease645.test.tsx` |
  | Global links (Global Desk Part 18, task #647, `docs/WORLD.md` D113–D116) | `world/links.py` (the assembly: the page's NSE place, Part 9's rules and notes, accepted filing figures, Part 17's 7-day heat, the stories of 7 days and how each links: names the company, through a filing, through a channel rule; a fund through its latest `disclosure_portfolios` holdings with the share of weight covered), `world/links_api.py` (`/api/world/links/stock/{symbol}`, `/links/sector/{slug}`, `/links/fund/{code}`, `/links/etf/{symbol}`: desk gate, the page's plan, Redis 5 minutes, cut per plan; company statistics behind `world_company_stats`); `components/world/GlobalLinks.tsx` placed by `GlobalLinksSlot.tsx` (hidden while the desk is closed, loaded on its own) on the company report (section 15), sector pages, fund and ETF pages; `lib/worldLinks.ts`, `styles/world-links.css`; no job, no table; tests `test_world_links_647.py`, `globalLinks647.test.tsx` |
  | Saved feeds, alerts and digests (Global Desk Part 19, task #648, `docs/WORLD.md` D117–D120) | `world/alerts.py` (pure: saved feeds and the plan's number, the market-gate hook, how a story reaches a feed, holding, watchlist stock or fund in Part 18's labelled ways, the fixed alert template, quiet hours, the daily number, the digest), `world/alerts_job.py` (job `world-alerts` every 10 minutes, docs/JOBS.md; held while `world_desk` or `world_alerts` is off), `world/alerts_api.py` (`/api/world/feeds`, `/alerts`, `/alerts/prefs`, `/digests`, `/digest/preview`), `entitlements.WORLD_FEEDS_BY_PLAN`; tables `world_saved_feeds`, `world_alert_prefs`, `world_member_alerts`, `world_digests`, `world_alert_runs` (migration 225); pages `/world/alerts`, `/world/digest`, the desk's "Save this feed" and "My holdings" chip, the account page's card; `lib/worldAlerts.ts`, `components/world/SavedFeeds.tsx`, `WorldAlertPrefs.tsx`, `styles/world-alerts.css`; tests `test_world_alerts_648.py`, `worldAlerts648.test.tsx` |
  | FinLit AI on the Global Desk (Global Desk Part 20, task #649, `docs/WORLD.md` D121–D124) | `ask/world.py` (seven read-only tools over the desk routes, offered only while the desk is open; preread, note, the desk check and the grounding check), `ask/tools.py` `definitions(world)`, `ask/api.py` (`world_desk_open`, the label and the withheld answer), `mcp/server.py` (the same tools listed while the desk is open); `world/questions.py` + `world/questions_api.py` (`/api/world/stories/{id}/questions`, pre-answered, never counted); `components/world/AskWorld.tsx`, `lib/worldAsk.ts`, `styles/world-ask.css`, the panel's subject in `Assistant.tsx`; no job, no table; tests `test_world_ai_649.py`, `askWorld649.test.tsx` |
  | Company exposure (Global Desk Part 13a, task #589, `docs/WORLD.md` D61–D64) | `world/exposure.py` (the eight types and their metrics, the quote check against the stored page in `document_pages`, propose and review, the industry defaults seeded on start from the Stress Lab's `industry_exposure.json`, the Stress Lab hook `stress_company`), `world/exposure_api.py` (`GET /api/world/exposure/{symbol}` behind the `world_desk` switch, administrators always; `/api/world/admin/exposure` queue, check, add, accept, correct, reject, changes; audited); tables `company_exposure`, `company_exposure_changes` (migration 200); Console > Company exposure (`components/admin/ExposureAdmin.tsx`, `styles/world-exposure.css`); the Stress Lab reads accepted company figures first (`finlit_technicals/stress.py` `lookup(company=...)`, `stress/service.py`). No job; 13b (extraction through the AI router) is next |
  | The Global Desk itself (Global Desk Part 6, task #591, `docs/WORLD.md` D69-D72; the market gate, task #646, D109-D112) | `world/market_gate.py` and its versioned rules `world/gate_data.py` (task #646: only world news that moves a market and reaches an Indian sector or listed share is shown, each decision with its reason; applied to the feed, counts, wire view, brief, sector heat and Part 15's card gate; Console > World sources > "Not market-moving (last 48 h)", `components/admin/WorldGateAdmin.tsx`, `GET /api/world/admin/gate`), `world/narrow.py` (the catch-all sources narrowed at the source in `wire.store_items`), `world/desk.py` (what each story is about: countries, region tabs, drivers, NSE sectors, markets, corporate activity; importance v2, D111; global first, D112; the filters, ranking and chip counts), `world/stories_view.py` (the shared 72-hour base, Redis a minute; the list, `/api/world/counts` and one story with its timeline), `world/api.py` (`desk_gate`: 403 `desk_closed` on the wire, stories and counts while the `world_desk` switch is off, administrators always; `desk_headers`: public 60 s when shared); pages `/world` (`pages/WorldDesk.tsx`) and `/world/story/:id` (`pages/WorldStory.tsx`), the reading pane `components/world/ReadingPane.tsx` (its `impact` prop is the slot for Part 10), `lib/worldDesk.ts`, `styles/world-desk.css`; PRIVATE in `seo.py` until the desk opens |
  | Cited extraction (Global Desk Part 13b, task #638, `docs/WORLD.md` D81–D84) | `world/exposure_extract.py` (page pre-selection by keyword and table cues, no model; one AI router call per report, task `extract`, spare calls only; Part 13a's quote check on every figure: a quote not on its page rejected with the reason, a figure not in its quote held, the rest proposed as waiting `company_exposure` rows; never the same pages twice for the same prompt and rule version; the Console status; the evaluation harness), job `exposure-extract` (weekday nights, docs/JOBS.md); tables `exposure_extract_runs`, `exposure_extract_reports`, `exposure_extract_items` (migration 205); `GET /api/world/admin/exposure/extraction`; Console > Company exposure, "Extraction from annual reports"; the hand-checked set `tests/fixtures/world/exposure_eval/` (16 real reports, 44 figures). Keys (names only): `WORLD_GEMINI_API_KEY`, `CLOUDFLARE_AI_TOKEN` + `CLOUDFLARE_ACCOUNT_ID`, `GROQ_API_KEY`, plus each model id in Console > AI quotas |
  | News Journal (task #535, `docs/NEWS-JOURNAL.md`) | `newsjournal.py` (migration 170, table `news_journal_posts`): world and market news posts the team writes in Console > News journal (admin + MFA, audited); public `/api/news-journal` and `/api/news-journal/{slug}` (published only, each with dated sources); pages `/news/journal` and `/news/journal/:slug` (`pages/NewsJournal.tsx`) beside the live exchange feed, plus a strip on `/news`; crawler HTML and sitemap in `seo.py`/`web.py`. Separate from the Trading Lab's trading journal (`lab/journal.py`) |
  | Trading Lab (admin-granted access, `docs/TRADING-LAB.md`) | `lab/` (access: `user_grants`, Console > Trading Lab access, `/lab`) |
- **Jobs:**
  - `finlit/worker.py`: about 59 CLI commands.
  - `finlit/jobs/`:
    - `registry.py`: 63 jobs with windows, time limits, SLAs and prerequisites.
    - `due.py`: what runs when.
    - `supervisor.py`, `runner.py`: run each job and kill it by process group.
  - Time windows (IST): night 23:00–05:00, morning 05:00–08:00, after close 18:30–21:30.
  - Watchlists (task #408, the founder's 27 Nov pack): the page reads `meta[SYM].addedPrice` (filled once for older entries by the probe-driven job `watchlist-prices`, `finlit/watchprices.py`), list alerts on the list (`alerts: {target, peer, filings}`; a list never saved through Alerts for this list gets no target or peer-label alert, an older `labelAlert` still counts; target alerts in `finlit/targetalerts.py`, run by the market-hours `check-alerts`; peer labels in `finlit/labelalerts.py`; filings are the list's `discover_filing` alert) `GET /api/screener/membership` (Gold and Platinum), and Needs a look card 4 from the weekly record (`changed`, `weekEnd` on /leadership and /leadership/list, `recordWeek` on the list). Page: `pages/Watchlist.tsx`, `watchlist/`, `lib/watchlistPack.ts`, `lib/watchlistData.ts`.
  - MCX commodities (task #460): every MCX commodity in Dhan's instrument file has a card (`finlit/commodity_specs.py`: name, group, quote unit); live prices through the always-on `commodities` loop into Redis (`/api/commodity-prices`, grouped), daily history through the probe-driven bulk job `commodity-history` (`finlit/commodity_history.py`, table `commodity_daily`, migration 154) read by `/api/commodity-prices/history`; shown in the Commodities tab of Market events & index (`pages/marketsMcx.tsx`).
  - Nightly scores export (task #326, `docs/SCORES-EXPORT.md`): job `scores-export` after presets writes one file per market day to the `scores_export` volume; the owner's Mac reads `/internal/export/scores` with `X-Export-Key` (`EXPORT_KEY` in `/opt/finlit/.env.aws`).
  - Basket change log (task #621 part F, pack 02): job `basket-changes` (`log-baskets`) after presets runs every saved Query builder basket once a market day and logs who joined and left, with the rule crossed (`basket_runs`, `basket_members`, `basket_changes`; migration 217), and sends the basket alerts (`basket_alerts`, one a day, counted in the plan's alerts); the Changes and Alerts tabs on /query-builder show it behind the switch `p1_baskets_log` (`finlit/screener/basket_log.py`, `frontend/src/p1/baskets/`).
  - Monitoring (owner, 24 Nov 2026, `docs/MONITORING.md`): the `gatus` container checks the public site every minute and emails on failure and recovery through Resend's SMTP (`RESEND_API_KEY`, `ALERT_EMAIL_TO` in `.env.aws`); GitHub Actions `platform-uptime.yml` (outside check, every 5 min) and `platform-load.yml` (k6, nightly and Sunday night); optional `uptime-kuma` (`COMPOSE_PROFILES=kuma`). Public `/status`, admin Console → Monitoring (`backend/finlit/monitoring.py`).
- **Database:**
  - `finlit/migrations/NNN_*.sql` are applied in filename order. The latest is `185_ai_router.sql` (7 Dec 2026, task #577: the AI router's provider table, card cache and canary runs; 184 is task #566's Iris check, renumbered from 175 by #1309), so the next one is `186_`: always the highest number plus one (`ls backend/finlit/migrations | tail -1`). Numbers have gaps (20, 22–26, 29–31, 36, 66–69, 75, 89); never fill one, as it would sort before migrations already applied. Each file is recorded in `schema_migrations` by its full name.
  - Migrations only go forward: a rollback does not undo them.
  - A one-time data change that needs Python runs from `Store.migrate()` after the SQL files and records its own version in `schema_migrations`
    (it never raises, so it cannot stop a deploy or a job). The first is task #283 PR D's `finlit/iq_retire.py` (`123_iq_to_prism`): members' saved
    screens, query baskets and alerts on the retired FinLit IQ converted to FinLit Prism, with one notice per member (notification kind `notice`).
- **Settings:** `finlit/config.py` (`Settings`), although many modules read `os.environ` directly.
- **Data providers:**

  | Provider | Used for |
  |---|---|
  | FinEdge | Fundamentals (`finedge.py`); FinEdge's own figures win, see `KNOWN-ISSUES.md` fault i |
  | FinLit Data platform (Part 13) | `data.finlitventures.com/compat/finedge/v1`, the same requests as FinEdge (which ends 20 Dec 2026). Each dataset's source is switched in Console > Data source (`dataplatform.py`, `data_source.py`, migration 161; every dataset starts on FinEdge). A FinEdge key refused twice moves every dataset to the platform, then the stored copy (`finedge_raw`), with one alert. Cut-over steps: `docs/ops/DATA-SOURCE-CUTOVER.md` |
  | Dhan | Prices, intraday, options, indices |
  | Upstox | Second price source |
  | AMFI and mfapi.in | Mutual funds |
  | NSE archives | Sectors, flows, transcripts |
  | RBI, MoSPI, World Bank, FBIL, NSDL, EIA | Macro data |
  | NSDL FPI Monitor | FII/DII flows (`flows.py`, daily) and FPI flows by sector (`flows_sectors.py`, fortnightly, job `fpi-sectors`, task #562; `/api/flows/sectors`, read by FinLit AI's `get_sector_history`) |
  | Gemini | Summaries |
  | Resend | Email (sign-up codes, alerts; Gmail "Send mail as" contact@) |
  | Amazon SES (Sydney) | Bulk mail from contact@finlitventures.com: Console > Email (`finlit/mailer.py`, task #387). Key: IAM user finlit-ses-sender (send-only) in `SES_REGION`, `SES_ACCESS_KEY_ID`, `SES_SECRET_ACCESS_KEY`. Out of the sandbox since 24 Nov 2026: 50,000 a day, 14 a second |
- **Plans:**
  - `auth/entitlements.py` holds `RANK`, `has()`, `LIMITS` and the `redact_*` functions; since task #410 also the plan keys (`PLAN_KEYS`, `TIER_OF`: each plan opens an access tier), `is_platinum()` (Stress Lab, forecasting), `in_area(ctx, "mf" | "eq")` (the one-area plans) and `part_of()` (the plan names in a lock message). The frontend twin is `lib/auth.tsx` (`tierOf`, `keyOf`) and `lib/ui.tsx` (`Gate`, `passes`).
  - Every route checks the plan itself (24 files); there is no central dependency, so **a new route must add its own check**.
  - The session cache lasts 120 s; call `forget_cached` when a plan changes.
  - `SHOWCASE_SYMBOLS` are open to every plan.
- **Health signals:**
  - About 634 `except Exception` blocks.
  - A few f-string SQL calls without a `nosec` note: `forum.py`, `mf_compare.py`.
  - The largest files are `mf.py`, `worker.py`, `etf.py`, `prism.py` and `auth/routes.py`.

## 4. Frontend

- **UI build check (task #310, 22 Nov 2026).** `frontend/scripts/check-ui.mjs` runs inside `npm test` (`src/styles/uiCheck.test.ts`). A file may never have MORE findings than its starting point in `frontend/ui-baseline.json`: raw colours (hex/rgb/hsl outside the token files), hand-typed `border-radius` and `font-size` numbers, font weights other than 400/500/600/700, chart colours on buttons/tabs/links. New code uses the variables in `src/styles/ui-tokens.css` (`--ui-r-mark`, `--r-ctl`, `--r-card`, `--ui-r-pill`, `--fs-*`, `--ui-on-bg`/`--ui-on-fg`, `--btn-bg`) and the shared pieces in `src/components/ui/` (`Button`, `Tabs`, `Card`, `PageTitle`, `Input`, `Chip`; classes `ui-*` in `src/styles/ui.css`). After cleaning a page family, `npm run ui-check:baseline` and commit the lower numbers; never raise one. **Part F (22 Nov 2026, `src/styles/families310.test.ts`):** the eight page families (pages/01 to 08) and the shared sheets take corners, sizes and weights from the tokens (corners 1-6px -> `--ui-r-mark` under 32px, 7-15px -> `--r-ctl`, 16-28px -> `--r-card`, pills -> `--ui-r-pill`; sizes `var(--fs-*)`; weights 400-700, `b, strong` capped at 700 in typescale.css); IBM Plex is gone (fonts not loaded). Baseline 6456 -> 1429; what is left is mostly raw colours (unscoped hex that has no exact token in both themes) and print sizes. **Part G, dark theme (22 Nov 2026, `src/styles/dark310.test.ts`):** two dark-aware tokens in ui-tokens.css keep light exactly as it was and move dark only: `--ui-field-line` (the edge of an input, select or text box: `--border-strong` in light, `--border-control` in dark, 3:1 or better; every field rule draws its border with it) and `--ui-heat-scale` (1 in light, .66 in dark; heat maps and tinted cells write their share as `calc(<n>% * var(--ui-heat-scale))`, so cream figures keep 4.5:1). Other dark fixes are `:root[data-theme="dark"]` rules next to the component (my-investments score box, equity trend cell "+N more", Why we exist numerals, ratio filters, funds tinted figures, Main theme chip, SIP and account selected tabs, the home page's main buttons on `--btn-bg`, the home Prism card on dark surfaces via its `--hpz-*` variables). Literal fallbacks of tokens that :root defines in both themes are dropped (they never showed). Baseline 1429 -> 1277.

- **Equity portfolio shared pieces (task #385, developer file 33, 24 Nov 2026).** `src/portfolio/shared/` holds what the three views (Portfolio, Diversification, Risk) share: plain words (`shortCo`/`coName` short company names, `namesInText` codes to names, `betaRangeWord`, `pointsLine`, `countOf` singular counts, `corrWord`/`corrText`, the nine `trendReading`s, `RANKS`, `bannedIn`), numbers (`rupees`, `rupeesShort` L/Cr, `pctChange` with 0.0% never minus, `times`), the sorting rule (`sortRows`, `nextSort`, `useSort`, `SortHead`), long lists (`capRows`, `useCap`, `ShowAll`), `FrozenTable`, `Info` (an i labelled About “…”), `KeyFigures` (three numbered questions) and `portfolioKeyFigs` / `gainLoss`. The page's steps (one section at a time, phone folds) are `portfolio/pack/EqSteps385.tsx`; the four calm cards, six parts, Since your last visit and Data as of are `portfolio/pack/EqTop385.tsx`. Since your last visit reads `POST /api/visits/equity-portfolio`.
- **Routes:**
  - All are in `src/App.tsx`, loaded lazily through `lazyPage` (`src/lib/resilience.ts`).
  - The app pages, the company report `/stocks/:symbol` included, sit inside `AppShell` (the left menu); the public pages sit inside `Layout` only.
  - **Navigation (task #310 part D, `src/styles/nav310.test.tsx`; task #499, developer file 43, `src/components/nav/nav43.test.tsx`):** one layer per job. On an `AppShell` page from 861px the menu is the side menu (`components/nav/SideNav.tsx`: 12 items with hover flyouts, and All pages, the 300px panel with every section) or, for a member who moved it there, the header's top bar (`components/nav/TopNav.tsx`); the choice is `navPosition` in the member's prefs (saved with the account). The page list, its grouping and the i texts are `lib/nav.ts` `MENU`, shaped for the menus and the search box's Pages tab by `lib/navMenu.ts`. Signed in on an `AppShell` page the header is the pack's (`components/nav/headerFit.ts` sizes the search; the plan avatar and account menu are `components/nav/Account.tsx`; `lib/shellPresence.ts` tells the header); marketing pages and visitors keep the menus. Under 861px phones use the phone app's Menu sheet (`components/mobile/MobileApp.tsx`). Sibling pages use `components/PageTabs.tsx` (sets in `lib/nav.ts` `SIBLINGS`); section bars show only with `SECTION_BAR_MIN` (4) sections and mark the one in view with `--ui-on-bg`. The ticker strip is on the dashboard and the Markets pages only (`showsTape`). Raise a Query and Share feedback are in the account menu, the side menu's Help item, the phone Menu sheet and the footer; there is no floating dock.
  - **The phone app (owner, 25 Nov 2026, `docs/MOBILE-APP.md`; `components/mobile/MobileApp.tsx`, `lib/mobileNav.ts`, `styles/mobile-app.css`, `styles/mobileApp.test.tsx`):** under 860px the site is an app: a top bar with the logo, a search box and Ask FinLit AI (the bell for a member); five bottom tabs, Home · Markets · Discover · Portfolio · Menu (`MobileTabs`, replacing the old Dashboard/Research/Search/Screener bar); the section chips of each tab under the top bar (`HubChips`, map in `HUBS`); the Menu sheet with every page of `lib/nav.ts` (`MobileMenu`); the floating Tools button with this page's tools first (`ToolsButton`, `toolsList`); a one-line footer; the questions folded into one row (`PageFaqs`); compact title cards (`page-header.css` and `mobile-app.css`). `/` is the landing page at every width (owner, 25 Nov 2026); on a phone it opens with doors (`PhoneDoors` in `pages/Home.tsx`): "Continue to your dashboard" for a member, then Markets today, Find a company and Screener. The Home tab opens `/` for everyone. Markets today (`pages/MarketsToday.tsx`) is `/markets`, the Markets tab's first chip; `/tools` lists every tool. "Desktop site" in the phone browser (about 980px) or in the Menu (`setDesktopSite`, applied by `public/theme-init.js`) shows the desktop site. Nothing of it is drawn from 861px up.
  - **Phone (task #310 part E, `src/styles/phone310.css`, `src/styles/phone310.test.tsx`):** one phone width, 860px, the same as the left-menu sheet. Under it the header holds the logo, search, the Word of the Day book, Ask FinLit AI, notifications and the account (44px each, 8px gaps; `WordOfDay`'s fit logic runs from 861px up); the Dashboard button, the theme switch and the admin's system controls are not in it (theme and system controls are `SheetTools` in the Menu sheet: the site menu, or the left-menu sheet on a tool page). The bottom bar (`MobileTabs` in `Layout.tsx`: Dashboard, Research, Search, Screener, Menu) is flat, 56px (`--ui-bar-h`); only the header, this bar and a section bar stay on screen (no floating Menu button); toasts sit above the bar and close after 6 s. `.btn` and the `ui-` controls are 44px; "i" buttons get a 44px tap area. Long pages open on tap with `components/PhoneFold.tsx` (closed row: name and one line; remembered for the session; nothing changes from 861px up): every company-report section under the header and Prism cards, the dashboard's sections after the second while "All sections" is chosen (one section picked in its filter is drawn open), Sector Pulse's sections after the second, the funds table's notes; the funds list shows 5 schemes, then Show all. A section bar that jumps into a closed section uses `revealAndScroll` / `foldAnchor`.
- **API:**
  - Use `src/lib/api.ts` (`apiGet`, `apiSend`, which add CSRF, the admin "view as" header and `ApiError`). `src/lib/siteApi.ts` covers the site backend.
  - About 54 raw `fetch(` calls still bypass it; do not add more.
- **Development proxy** (`vite.config.ts`):
  - `/api` paths go to the research API only when they match a list of prefixes; everything else goes to the site backend.
  - **A new research route must be added to that list.**
- **Plan checks:**
  - `src/lib/auth.tsx` reads `/api/auth/me`.
  - `src/components/Gate.tsx`, `src/lib/planGate.ts` and `src/lib/premium.ts` show plan locks.
  - The server is the real gate.
- **CSS:**
  - Plain global sheets (`src/styles/`, about 123 files); the import order in `main.tsx` matters.
  - Bare `.btn`, `.card` and `.chip` are styled in several sheets.
  - **Scope new CSS to the component and grep a class name before using it.**
  - Theme comes from `data-theme` on `<html>`; charts read CSS variables when they draw.
- **Tests:**
  - Vitest: about 305 files and 2,800 cases. jsdom is chosen per file with `// @vitest-environment jsdom`.
  - Browser checks are standalone Playwright scripts in `e2e/`, for example `layout_guard.mjs` (`docs/LAYOUT-GUARD.md`). CI runs none of them.
  - **ESLint, React hooks rules only (25 Nov 2026):** `npm run lint:install` once, then `npm run lint` (CI's Website workflow and `scripts/preflight.sh` run it). It lives in `frontend/lint/` with its own packages, because typescript-eslint parses with TypeScript 5.9 and cannot use the app's TypeScript 7. `react-hooks/rules-of-hooks` is an error; `react-hooks/exhaustive-deps` warnings may not grow past `--max-warnings` in `package.json` (60 on 25 Nov; lower it when you fix some, never raise it). About 160 older `eslint-disable-line react-hooks/exhaustive-deps` comments remain.
- **Large files:**
  - `src/stress/stressLab.js` (untyped).
  - Pages: `AdvancedCharts.tsx`, `ScreenerPro.tsx`, `Dcf.tsx`, `EpsCalculator.tsx`, `Funds.tsx`.
  - The stock report is split across `stock/Sections*.tsx`.

## 5. Hosting and release

**Live:** `finlitventures.com` (main), with `www` redirecting to it and `app.` serving the same site with a canonical link to the main domain.

**Cloudflare** proxies the site (orange cloud). Live responses on 24 Nov 2026 carried `server: cloudflare` and `cf-ray` in front of `via: 1.1 Caddy`; on 17 Nov the records were still DNS only. It provides:
- the proxy: edge DDoS protection and the server's address kept out of DNS;
- DNS;
- Email Routing (MX and SPF records);
- the Worker relay in `deploy/amfi-relay/` for AMFI files, NSE/BSE pages and (task #654) Nasdaq's economic calendar, which refuse the AWS address. If the relay breaks, fund facts, company briefs and earnings calls stop updating.

Caddy trusts `CF-Connecting-IP` only from Cloudflare's published ranges (#515) and overwrites any `X-Forwarded-For` a visitor sends, so the login lock-out and per-visitor limits count real visitors and the address cannot be faked (verified 24 Nov). Keep true:
- SSL mode must be "Full (strict)" (checked in the Cloudflare dashboard; not visible from outside).
- `/api` must not be cached at the edge. Verified 24 Nov: `/api` answers come back `cf-cache-status: DYNAMIC` with `cache-control: no-store`.
- The EC2 security group (sg-047e835589b07f531) accepts ports 80/443 **only from Cloudflare's 15 IPv4 ranges** (24 Nov 2026), so nobody can reach Caddy directly by the server's address. If Cloudflare publishes new ranges (https://www.cloudflare.com/ips-v4/), add them for 80 and 443 (and to `trusted_proxies` in the Caddyfile).
- **SSH (22) only from EC2 Instance Connect** (`13.239.158.0/29`, Sydney; 25 Nov 2026): use AWS console → EC2 → finlit → Connect → EC2 Instance Connect. To SSH from a PC, add that PC's public IPv4 as a `/32` rule on port 22; never re-open `0.0.0.0/0`. Nothing automated uses SSH (deploys are pulled by the server).

**AWS:** one EC2 t3.small in Sydney (54.253.190.17; 2 GB of memory plus 2 GB swap). Docker Compose runs:

| Service | Role | Memory |
|---|---|---|
| Caddy | Ports 80 and 443; automatic HTTPS; security headers; holds requests 90 s during restarts; also serves the workspace through `/etc/caddy/extra/*.caddy` | |
| `app` | Research API, website files, and the site backend on port 8001 | 500 MB |
| `jobs` | Job supervisor | 800 MB |
| TimescaleDB | Database, about 1.8 GB on 17 Nov | |
| Redis | Cache only | |
| `backup` | Nightly `pg_dump` at 02:00 IST | |

Memory is the recurring fault (`docs/ops/MEMORY-AND-503.md`).

**Release:**
1. A PR is merged to `main`.
2. `platform-image.yml` builds `ghcr.io/yusra-khan532/finlit-app:<sha>`. It runs only when `finlit-platform/**` changes.
3. The server's timer runs `deploy/aws/auto-deploy.sh` about every 5 minutes:
   1. It runs `git ls-remote`, then waits until the checks that the push of that commit started are green (the checks gate, 25 Nov 2026: Platform CI, Security, Website, codeql; the image build is left to `deploy.sh`; scheduled checks never block it). A red commit is held, never deployed; a re-run that turns green, or a newer green commit, is deployed. Since 27 Nov 2026 it deploys the NEWEST GREEN commit among the branch's last 20 newer than the deployed one (`AUTO_DEPLOY_LOOKBACK`), so a newest commit whose 70-90 minute checks are still running, or red, no longer holds back an older green one (merges arriving faster than CI had stopped all deploys for hours); never backwards, a failed deploy is never retried, and `deploy.sh` is handed the exact commit (`DEPLOY_SHA`). Since 29 Nov 2026 it asks about the newest commit first, then the others OLDEST first, keeping the newest green one: green verdicts are kept, so each check moves forward. It asks GitHub at most `CI_ASK_MAX` times per check (default 12, with the server's token), and that limit is now really kept. If the history copy (`state/git-cache`) cannot be read, git's reason is logged and the copy is made again (at most once an hour); a copy owned by another user, for example after a run with sudo, is left alone and a copy of the gate's own is used. `auto-deploy.sh skip-ci` deploys without waiting (emergencies only, logged); `CI_GATE=off` in `/opt/finlit/auto-deploy.conf` turns the gate off. Then it takes a backup.
   2. `deploy.sh` pulls the prebuilt image, waiting up to 20 minutes, or builds it locally.
   3. It tags the old image `previous` and starts the new one.
   4. It waits for `/api/ping` and `/api/health`.
   5. It moves the jobs container only when job code changed and no long job is running.
4. A failed deploy rolls back to `previous`, and its SHA is never retried.

**Fragile points:**
- **GitHub account move (planned for about April–May 2027):** the deploy path is tied to `Yusra-Khan532/Financial-Portfolio` and `ghcr.io/yusra-khan532/finlit-app`. Every place to change, and the order, is in `docs/ops/GITHUB-ACCOUNT-MOVE.md`. Until then the account is on GitHub Pro (decided 28 Nov 2026) for more Actions jobs at once.
- ~~Nothing waits for CI~~: since 25 Nov 2026 a commit is deployed only once its checks are green (above). The server picks the gate up after the first deploy that carries it (the installed `auto-deploy.sh` replaces itself after a successful deploy).
- A commit outside `finlit-platform/` gets no image, so the 2 GB server builds the image itself.
- `tsc` runs only in the frontend workflow.

**CI** (`.github/workflows/`):

| Workflow | What it runs |
|---|---|
| `platform-ci.yml` | Backend pytest with Postgres and Redis; deploy script tests; site-api pytest |
| `platform-frontend.yml` | Typecheck, Vitest, npm audit, build |
| `platform-security.yml` | pip-audit, npm audit, bandit (`backend/finlit` only), gitleaks |
| `platform-smoke.yml` | `scripts/smoke.sh` against the live site every 6 hours |
| `platform-image.yml` | Builds the server image |

Before a push: `bash scripts/preflight.sh`.

**Live checks (public):**
- `/api/health` gives `{ok, version}` and `/version.json` gives the build time; together they show which commit is live.
- `/api/jobs/status`: every job, overdue and failing lists, the canary, disk and database size.

## 6. Team workspace (https://workspace.finlitventures.com)

- The team's task tracker. Its source is not in this repository; it runs on the same server.
- Statuses: todo → in progress → done → verified, or reopened with a "rework" note.
- The API answers to this session: `GET /api/tasks`, `/api/members`, `/api/stats`. The writes are `/api/tasks/{id}/status`, `/api/tasks/{id}/updates` and `/api/tasks/{id}/checklist`. **Anything written appears as the team's account, so write only when asked.**
- People:

  | Who | Role |
  |---|---|
  | Pranshu | Lead and founder; reopens tasks as lead |
  | Chinmay | Main task writer and checker |
  | Nishant | Screener, Prism and data tasks |
  | Pranjal | Large design packs, sent as zip files whose content is the specification |
  | Claude | The member who builds and marks tasks done |

- Pace (6–17 Nov): about 17 tasks a day. Median 11.5 h from created to done, and 6.4 h from done to verified.
- Large tasks often have no text, only a zip pack. Step 0 is a word-for-word checklist from its README or CHECKLIST, attached to the task.

## 7. Open questions to settle (as of 17 Nov 2026)

- #206 asks to recolour the whole site from a photo, which conflicts with the final-pages pack and the site-green work (#161). Ask the founder before building.
- #210 (Prism CAGR ladders and PEG fallback) looks already shipped in PR #503 (Prism 3.6.19) but is still todo. Check it live, then mark it done.
- #191 (Zerodha, Upstox, Groww connection), #212 (superinvestor portfolios from FinEdge) and #211 ("claude integration check") need scoping first.
- ~~Should Cloudflare's proxy be turned on?~~ Done (on by 24 Nov 2026), and the EC2 security group is limited to Cloudflare's ranges (above).
- Cheap safety fixes worth doing between tasks:
  - ~~deploy only after CI passes~~ (done 25 Nov 2026, the checks gate in `auto-deploy.sh`);
  - one central plan-check dependency on the backend;
  - ~~ESLint for React hooks~~ (done 25 Nov 2026, `frontend/lint/`);
  - the layout guard in CI.
- Out-of-date docs:
  - `TEAM-DEPLOY.md`: misses the prebuilt image and the separate jobs container.
  - `ops/MEMORY-AND-503.md`: old memory limits.
  - `prism/DEPLOY.md`, `current-site-inventory.md`, `platform-plan.md`: Render, Neon and Vercel era.
  - `technicals/INCIDENT-2026-10.md`: status out of date.
  - The README's caching claims: stock API replies are now `private, no-cache`.
