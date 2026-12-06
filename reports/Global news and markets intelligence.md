# Map world events to Indian stocks, with evidence

FinLit Ventures can build a "Global Desk" that beats TradingView News Flow and the Bloomberg Terminal on one question neither answers well for an Indian retail investor. The question is which Indian sectors and companies a world event reaches, through which channel, and on what evidence. FinLit can do this on its current small server for **roughly $375–550 a month in new data and model costs**. About half the building blocks already exist, but they are scattered:

- an India-only filings feed with a local sentiment model;
- a public end-of-day world tracker;
- an invite-only Trading Lab with world cues and Google News headlines;
- a versioned 35-sector macro sensitivity engine;
- the exposure fields in Stress Lab;
- the human-written News Journal;
- nine unmerged `lab-global-*` branches, including GDELT news tone and GIFT Nifty.

What FinLit cannot do is copy Bloomberg's breadth. Licensed wire text, index values, futures, GIFT Nifty and PMIs all carry display fees or bans. The public world tracker already shows data whose licences are personal-use only, so that has to be fixed first.

The recommended path is **22 parts, ordered by dependency**:

- **Phase 1 is a licence-clean desk.** It uses official wires, GDELT, one paid news API and headline-plus-link display. It adds a rule-based "how this reaches India" card on every story, a world markets screen, an economic calendar with an India angle, and a pre-open brief.
- **Phases 2 and 3 add an impact engine backed by statistics and company exposure data.** Its company-level output stays factual and cited, because two rules draw the line at company-level direction calls sold for a fee: SEBI's research-analyst definition and the site's describe-never-advise rule.

## FinLit already owns half the plumbing, split across three silos

The Markets section today is India-only. The "Markets & economy" and "Results, IPOs & news" menu groups hold Sector Pulse, Sector Rotation, Market events & index, FII & DII flows, India economy, Results, Concall monitor, IPOs, News & filings and the News Journal. **There is no world or global menu item** ([nav.ts](../finlit-platform/frontend/src/lib/nav.ts)). The only public world view is the Dashboard and Markets-today "Global Markets tracker": a d3-geo globe plus **13 rows** (US, Europe and Asia indices, gold, Brent, the rupee, the US 10-year) built from daily closes and cached for an hour ([GlobalMarkets.tsx](../finlit-platform/frontend/src/components/dashboard/GlobalMarkets.tsx); [global_markets.py](../finlit-platform/backend/finlit/global_markets.py)). Near-live world cues sit only inside the invite-only Trading Lab: about 30 Yahoo chart symbols, Dhan quotes of Indian-listed international ETFs, and official Fed, Treasury and EIA series ([lab/global_cues.py](../finlit-platform/backend/finlit/lab/global_cues.py)).

"News" on FinLit means Indian exchange filings. They arrive through FinEdge only when a company's report is rebuilt, so latency is up to about a day. They are stored in `feed_items` with a **date (no time of day) and a single symbol**, sorted into 11 topics by regex, and scored by a local DistilRoBERTa int8 ONNX model that uses about 300 MB while it runs ([feed.py](../finlit-platform/backend/finlit/feed.py); [008_feed.sql](../finlit-platform/backend/finlit/migrations/008_feed.sql); [sentiment.py](../finlit-platform/backend/finlit/sentiment.py)). There is no named-entity extraction, no story clustering, no multi-ticker linking and no model-written summary. The only media headlines come from the Lab's `market-mood` job, which reads Google News RSS for 8 topics every 30 minutes and keeps 48 hours in a JSON blob ([lab/mood.py](../finlit-platform/backend/finlit/lab/mood.py)). Google News' own terms limit display to "your own personal use (i.e., non-commercial use)" ([Google News Terms](https://www.google.com/intl/en_us/terms_google_news.html)). The freshness check only calls news "late" after three days ([freshness.py](../finlit-platform/backend/finlit/jobs/freshness.py)). FinEdge itself ends on 20 Dec 2026 ([MAINTAINER-MAP.md](../finlit-platform/docs/MAINTAINER-MAP.md)), so the Indian filings lane is migrating at the same time.

**The public world tracker carries a live licensing problem.** Four of its rows are FRED copies of S&P, Nasdaq, Dow and Nikkei series that carry copyright notes. The others come from Twelve Data or EODHD free plans, which are licensed for personal or internal use only. The team recorded this flag itself ([GLOBAL-MARKETS.md](../finlit-platform/docs/GLOBAL-MARKETS.md)). FRED also stopped answering requests from a cloud machine on 28 Nov 2026 ([TRADING-LAB.md](../finlit-platform/docs/TRADING-LAB.md)). The founder's 26 Nov decision set display limits aside for the Lab only, and the same document says anything moved to a public page "needs this file's licence check again" ([GLOBAL-MARKETS.md](../finlit-platform/docs/GLOBAL-MARKETS.md)). Main also lacks:

- GIFT Nifty;
- an India 10-year G-sec feed (that tile shows a dash);
- crypto;
- stored world-index history;
- global yields beyond the US 2-year and 10-year

([JOBS.md](../finlit-platform/docs/JOBS.md)).

**The India side of an impact engine is mostly built.** The `macro` job loads official MoSPI, RBI, FBIL, EIA and World Bank series but no PMI, no event calendar and no world macro ([macro.py](../finlit-platform/backend/finlit/macro.py)). The Macro & Sector Outlook covers **35 sectors**. It has a versioned sensitivity matrix, look-ahead-safe history, immutable snapshots and the formula Contribution = Signal × Sensitivity × Weight. Its sensitivities are labelled "initial assumptions" and "Not validated" ([MACRO-OUTLOOK.md](../finlit-platform/docs/MACRO-OUTLOOK.md); [088_macro_outlook.sql](../finlit-platform/backend/finlit/migrations/088_macro_outlook.sql)). Stress Lab already models the per-company transmission channels the engine needs: crude raw-material share, imports, metals, export revenue, floating debt and pass-through. Its exposure table holds 22 sectors, 9 industries and 43 basic industries of judgement values, but **zero company rows** ([industry_exposure.json](../finlit-platform/backend/finlit_technicals/data/industry_exposure.json); [STRESS.md](../finlit-platform/docs/STRESS.md)). Every company also carries NSE's four-level taxonomy (12 macro sectors, 22 sectors, 59 industries, 197 basic industries) ([TAXONOMY.md](../finlit-platform/docs/TAXONOMY.md)), plus Discovery themes, index membership and mutual fund holdings. What is missing is revenue by geography, export and import shares, supply-chain links, and any rule base mapping events to sectors.

The AI layer is ready to extend:

- **FinLit AI** runs Claude (Sonnet by default since 5 Dec 2026; Haiku or Opus can be picked in the Console without a restart). It has 37 read-only tools that call FinLit's own routes in-process as the member, Anthropic web search for news, per-plan allowances, a 30-minute answer cache, prompt caching, and a post-filter that withdraws advice-like answers ([ASK-AI.md](../finlit-platform/docs/ASK-AI.md)).
- **No vector store exists**, and the MCP server has no news tool ([mcp/tools.py](../finlit-platform/backend/finlit/mcp/tools.py)).
- **Company briefs** are model-written drafts that a person publishes ([company_brief/service.py](../finlit-platform/backend/finlit/company_brief/service.py)).
- **The News Journal** (task #535, PR #1241, 5 Dec 2026) is the opposite: human-written world and market posts with region chips, dated sources, NewsArticle markup and a publish check that refuses advice wording. "Nothing is written by a model" ([NEWS-JOURNAL.md](../finlit-platform/docs/NEWS-JOURNAL.md); [newsjournal.py](../finlit-platform/backend/finlit/newsjournal.py)).

A stack of global Lab work was built and tested on 26–29 Nov 2026 but never merged. Main has since moved about ten days and more than 18 migrations. The handover document on `origin/lab-global-tone` records the founder saying on 27 Nov that "the Lab and the Markets page are internal only" and to "ignore the copyright things for now" ([HANDOVER-GLOBAL-MARKETS.md on origin/lab-global-tone](../finlit-platform/docs/HANDOVER-GLOBAL-MARKETS.md)). That decision does not cover a public product. The plan therefore sorts the branches by licence:

| Branch | What it holds | Usable on public pages? | Where it lands |
|---|---|---|---|
| `lab-global-tone` | GDELT DOC 2.0 world news tone for 14 topics, hourly `global-tone` job, `/api/lab/mood/tone` ("WIP, not reviewed") | Yes. GDELT allows commercial use with a citation | Part 5 |
| `lab-global-companies` | 39 large US companies from SEC XBRL, weekly job | Yes. US federal filings are public | Part 8 (global peer read-through) |
| `lab-global-em` | India vs 16 emerging markets from World Bank plus Yahoo indices | World Bank half only (CC BY 4.0) | Part 7 |
| `lab-global-nonus` | About 100 non-US companies via Yahoo; GIFT Nifty from NSE IX market-watch JSON | No; GIFT Nifty only after a licence | Stays in Lab; Part 11 if decision D3 is taken |
| `lab-global-trade`, `-trade-map` | India's trade from the UN Comtrade preview, WTO totals, world map | Comtrade is "out for public" | Phase 3 extension, on TradeStat/WTO |
| `lab-global-flow`, `-options`, `-mood` | Nasdaq screener and option chains, US sector headlines | No | Stay in Lab (task 397) |

The platform's limits shape every part:

- **Hardware.** One t3.small EC2 (2 GB RAM plus 2 GB swap) in Sydney behind Cloudflare. It runs a 500 MB app container, an 800 MB jobs container, TimescaleDB (about 1.8 GB of data on 17 Nov) and a cache-only Redis. The team's own note says "Memory is the recurring fault" ([MAINTAINER-MAP.md](../finlit-platform/docs/MAINTAINER-MAP.md)).
- **Jobs.** Jobs never stop or get weaker. Bulk jobs run one at a time, with up to two light jobs beside them. The sector job has first claim on mornings (03:30–07:30 IST) and weekend nights ([JOBS.md](../finlit-platform/docs/JOBS.md); [CLAUDE.md](../finlit-platform/CLAUDE.md)).
- **NSE access.** NSE refuses AWS and Cloudflare addresses, so exchange pages go through a Cloudflare Worker relay that only allows listed hosts ([worker.js](../finlit-platform/deploy/amfi-relay/worker.js)).
- **Plan checks.** Every route checks the member's plan itself; there is no central gate ([entitlements.py](../finlit-platform/backend/finlit/auth/entitlements.py)).

So the plan avoids an embedding model and a vector store in Phases 1 and 2, and declares every new fetcher as a light job with a measured memory weight.

| Existing asset | How the Global Desk reuses it |
|---|---|
| Sentiment model and `news-sentiment` job | Tone metadata on world headlines, scored in the same job, never shown as "impact" |
| `market-mood` job pattern (350 MB, 10 min, Google News RSS) | Template for light ingestion jobs; Google News itself stays Lab-only |
| `/api/feed` filter, count and cache shape; topic chips on `/news` | Shape of `/api/world/stories` and the desk filters |
| `global_markets.py`, `lab/global_cues.py`, `macro_points` `glob.*` keys | One consolidated world-series store (Part 1) |
| Macro & Sector Outlook tables and `known_series(as_of)` | Sector keys, look-ahead-safe statistics, world factors as new indicators |
| Stress Lab exposure fields and `industry_exposure.json` | Seed values and schema for company exposure (Part 13) |
| `document_pages` (annual reports and transcripts, 400 days) | Source text for cited exposure extraction |
| News Journal tables, admin page and publish check | Editorial "reviewed" layer and the pattern for the driver-library editor |
| `company_brief.core.ADVICE`, `ask/service.ADVICE` | Base of one shared wording linter |
| Console engine picker, usage counters, prompt caching | Model choice and cost caps for the AI layer |

## TradingView News Flow sets the bar; nobody links world news to Indian exposure

Bloomberg organises news and markets into small single-purpose screens:

- **TOP** is a curated front page that can be sliced by region or topic ("TOP Europe", "TOP Oil").
- **CN** shows the news tagged to a security.
- **N**, **NLRT** and **MYN** are saved searches, alerts and personal pages.
- **WEI, WB, WCR and GLCO** each put one asset class on one screen.
- **ECO** is the economic calendar.
- **WIRP** shows the market-implied path of policy rates.

([Bloomberg Quick Start: News](https://sites.ohio.edu/korte/wp-content/uploads/2024/03/Top%20Newsroom%20Functions%20for%20the%20Terminal.pdf); [Bloomberg WIRP](https://www.bloomberg.com/professional/insights/markets/bloomberg-pro-tips-explore-predicted-global-interest-rates-with-the-bloomberg-terminal)).

The part that makes "this event affects these companies" possible is licensed exposure data. Bloomberg maps suppliers and customers (SPLC) with a Geo-Exposure tab, and FactSet's GeoRev estimates revenue by country ([Bloomberg data spotlight](https://www.bloomberg.com/professional/insights/data/data-spotlight-using-company-research-data-to-navigate-shifting-macro-environment); [FactSet Insight](https://insight.factset.com/tariff-uncertainty-unveiling-hidden-revenue-and-supply-chain-risks)).

Since 2025 Bloomberg has added:

- three-bullet AI summaries on stories;
- an AI Summary of company news drawn from **more than 30,000 sources**;
- ASKB, an agent introduced on 23 Feb 2026.

([Bloomberg AI](https://professional.bloomberg.com/products/bloomberg-terminal/ai/); [Bloomberg ASKB](https://professional.bloomberg.com/products/bloomberg-terminal/ai/askb/)). The summaries also needed **at least 36 corrections** in their first ten weeks ([Washington Times](https://m.washingtontimes.com/news/2025/mar/29/bloombergs-use-ai-summaries-articles-leads-numerous-corrections/)). That is a warning for any site with less editorial capacity than Bloomberg.

Other leaders add patterns a small team can copy:

- **LSEG labels its AI by tier.** Reuters "Super Summaries" are reviewed by journalists. Public Technologies briefs carry a code meaning AI-generated without review, and each links to the original document ([LSEG press](https://www.lseg.com/en/media-centre/press-releases/2025/lseg-partners-with-reuters-to-launch-ai-driven-news-for-reliable-earnings-intelligence-on-thousands-of-companies); [LSEG PUBT update](https://www.lseg.com/en/data-analytics/products/workspace/updates/lseg-launches-public-technologies-news-briefs)).
- **TradingView plots economic events on the chart timeline** ([TradingView calendar help](https://www.tradingview.com/support/solutions/43000759911-economic-calendar-track-all-major-market-events/)).
- **Benzinga's "Why Is It Moving" admits when there is no cause:** "The Benzinga newsdesk does not see any company-specific news to justify the price action" ([Benzinga WIIM](https://www.benzinga.com/general/crowdsourcing/21/01/19099412/heres-why-nio-twitter-baidu-and-pinduoduo-stock-is-moving)).
- **Particle turns the day's articles into one story with entity pages** ([TechCrunch](https://techcrunch.com/2025/05/06/particle-brings-its-ai-powered-news-reader-to-the-web)).

Generic AI chat about stocks is already free in India. Google Finance launched in India in English and Hindi on 6 Nov 2025 ([Google blog](https://blog.google/products/search/new-google-finance-ai-deep-search/)). Perplexity Finance has covered NSE and BSE for free since 13 Aug 2025 ([Analytics India Mag](https://analyticsindiamag.com/ai-news-updates/perplexity-finance-expands-to-indian-stock-markets)). FinLit cannot stand out on chat.

**No Indian product found keeps a standing, live map from world events to Indian sectors and stocks.** What exists instead:

- **Zerodha Pulse** is a single newest-first list with no stock tagging, no filters and no global section ([Pulse](https://pulse.zerodha.com/)). Users complain that it aggregates "without much curation" ([TradingQnA](https://tradingqna.com/t/can-zerodha-fix-pulse/132342)).
- **Kotak Neo** tags news "positive" meaning "the news will have a positive impact on the market or on that particular stock" ([Kotak Neo](https://www.kotakneo.com/support/why-are-some-news-tagged-positive)). That predictive wording is closer to advice than FinLit's rules allow.
- **Groww's GR-1** (23 Oct 2026) shows "why it matters, its potential impact, and what to watch next" cards on **750 stocks**, with no explicit not-advice wording ([Groww](https://groww.in/updates/gr-1-ai-investing-assistant-groww)).
- **The press** covers the theme only when crude or the dollar spikes, for example "Which Indian sectors get impacted most when crude prices rise?" ([Business Today, Apr 2026](https://www.businesstoday.in/india/story/from-ril-to-airlines-which-indian-sectors-get-impacted-most-when-crude-prices-rise-528299-2026-04-30)).

That gap is FinLit's opening.

### TradingView News Flow is the benchmark to match, then beat

The founder's twelve News Flow screenshots show the current best retail news terminal. TradingView calls it a "daily hub" with company news from many providers and saved custom setups ([TradingView News Flow help](https://in.tradingview.com/support/solutions/43000728828-news-flow-your-daily-hub-for-financial-news/)). The layout is:

- **Feed table.** Columns for time (relative, then dated), stacked instrument logos, headline and provider.
- **Reading pane.** Provider, headline, time in GMT+5:30, read time, chips of the tagged instruments with live percentage change (CL1! −1.43%, UKOIL −2.27%), and the full licensed article text ([screenshot 01](../research_notes/Global%20news%20and%20markets%20intelligence/refs/tradingview-newsflow/tv-newsflow-01.webp)).
- **Feeds and filters.** Saved feeds ("BRENT", "SYRMA", "watch", "Full feed") switch from a dropdown with a Save button. A filter row offers Watchlist, Instrument, Market, Corporate activity, Country ("Top 20 economies" plus every country) and Provider. Providers include Reuters, Dow Jones Newswires, dpa-AFX, Moneycontrol, CNBC TV18, Economic Times, Mint and Business Line.
- **Flash marker and shortcut.** A lightning bolt flags breaking items, and Alt+Shift+F adds a filter.

The same screenshots show where News Flow is weak:

- **No clustering.** The BASF–Aether joint venture appears about six times in one feed, from Reuters, dpa-AFX, CNBC TV18, Business Line and Dow Jones ([screenshot 11](../research_notes/Global%20news%20and%20markets%20intelligence/refs/tradingview-newsflow/tv-newsflow-11.webp)).
- **Tagging by direct mention only.** A Brent story is tagged to Brent and WTI and never to the Indian refiners, paint makers or airlines exposed to crude.
- **Advice headlines pass straight through.** Examples: "Buy Syrma SGS Technology; target of Rs 2100: Motilal Oswal" and "Accumulate Syrma SGS Technology; target of Rs 1788" ([screenshot 08](../research_notes/Global%20news%20and%20markets%20intelligence/refs/tradingview-newsflow/tv-newsflow-08.webp)).
- **No importance ranking.** Crypto token-unlock items sit next to IMF news.
- **AI summaries without a label.** Quartr's AI summaries appear as ordinary headlines.
- **Missing context.** There is no price-reaction view, no story timeline, no historical analogs, no India-first ranking and no Hindi.

FinLit should copy News Flow's mechanics exactly and win on context. There is one honest limit: FinLit does not license Reuters or Dow Jones text. Its reading pane must therefore work with headline, source, time and link, plus FinLit's own factual summary and impact card. Full text appears only where the licence allows it: official releases and licensed APIs.

| Capability | TradingView News Flow (Dec 2026 screenshots) | FinLit Global Desk (target) | Part |
|---|---|---|---|
| Dense feed table and reading pane | Yes | Same layout; on phones it collapses to one column with the pane as a full-screen sheet | 6, 21 |
| Saved named feeds, Save button, dropdown | Yes | Yes, stored on the server per member, with a per-plan limit | 19 |
| Filter taxonomy (Watchlist, Instrument, Market, Corporate activity, Country, Provider) | Yes | Same six, plus Driver, Indian sector, Importance, Region, Official-only, Language | 6 |
| Instrument chips with live change | Yes, every instrument | Indian instruments from FinLit's licensed prices; world instruments only where the licence allows, otherwise the chip shows "EOD" | 6, 1 |
| Keyboard shortcuts | Alt+Shift+F | Alt+Shift+F, plus `/` search, j/k to move, Enter to open, s to save, ? for help | 6 |
| Full article text | Yes (licensed wires) | Only for official releases and licensed APIs; otherwise headline, link and FinLit's own factual line | 3, 4 |
| Duplicate handling | None (one story repeated about six times) | One story with "6 outlets · first reported 10:01 IST" and a coverage list | 4 |
| India impact | None | "How this reaches India" card: channel, sectors, companies with disclosed exposure, evidence, confidence tier | 10, 15 |
| Watchlist reach | Direct mention only | Direct, plus indirect through disclosed exposure ("linked through crude-linked raw materials") | 18, 19 |
| Ranking | Newest first; crypto noise | Importance score weighted for India relevance; crypto off by default | 6, 15 |
| Advice headlines | Shown as is | Hidden at ingestion, with a counter ("3 brokerage-call headlines hidden") | 4 |
| AI summaries | Unlabelled (Quartr) | Labelled "AI summary · not reviewed · sources", extractive, official sources only | 20 |
| Price reaction, timeline, analogs, explainers | No | Sector and stock reaction around the story time, story timeline, "last N times" analogs, driver library | 9, 14, 17 |
| Hindi | No | Hindi for FinLit's own text; machine-translated headlines labelled as such | 21 |

### The founder's two references: a primer and a cover image

kartavyabhushan.com's News tab is a launcher, not a newsroom. It has three parts ([kartavyabhushan.com/stocks#news](https://kartavyabhushan.com/stocks#news)):

- a Google News search builder that only creates links;
- a TradingView headline widget with five chips;
- link-out cards to SEBI, BSE and NSE.

Its strongest idea is the separate Pulse tab's hand-written "Impact guide": **12 drivers**, each with a cadence tag, ▲/▼/◆ typical effects, "Most sensitive" sectors and "Risks & caveats", under the banner "Context, not calls" ([kartavyabhushan.com/stocks#pulse](https://kartavyabhushan.com/stocks#pulse)). The guide is static and not connected to the live news.

The rest of the site has clear weaknesses:

- Because the headlines sit in a third-party iframe, the site cannot tag, filter, summarise or translate them.
- Its useful "hide tip-style stories" list ("stocks to buy", "target price", multibagger, "stocks to watch", "top picks") only applies to the Google link it builds.
- The headline grid does not stack at 390 px, so headlines are cut to three or four words.

([Founder-references notes](../research_notes/Global%20news%20and%20markets%20intelligence/user_references.md)).

The Instagram reel by @eursgd (10 Nov 2026) could not be watched while logged out. Its caption reads "The ultimate Bloomberg Terminal alternative. Comment "Terminal" for access", and its cover shows a four-monitor Bloomberg setup ([Instagram oEmbed](https://www.instagram.com/api/v1/oembed/?url=https://www.instagram.com/reel/DfkS44xS98W/)). The plan does not depend on it. The one usable signal is the look: dense, dark, multi-panel. Part 21 delivers that look on desktop without breaking phones.

### What fits a small Indian retail platform

| Idea | Seen at | Verdict for FinLit | Part |
|---|---|---|---|
| Region and topic front page with editor or rule-ranked top stories, plus a breaking strip | Bloomberg TOP / First Word, LSEG Top News | Adopt now; the official wire is the breaking strip | 6 |
| One-screen cross-asset monitors | WEI, WCR, WB, GLCO, Koyfin | Adopt now, licence-clean ("lite") | 7 |
| Calendar filtered by importance, with events plotted on charts | ECO, Investing.com, TradingView | Adopt now, with an India angle line | 8 |
| Explainer library | Bloomberg QuickTake, kartavyabhushan Impact guide | Adopt now; becomes the evidence base | 9 |
| Morning brief of 3–5 items | Moneycontrol First Tick, Zerodha Daily Brief, Finimize | Adopt now, built from data | 11 |
| Story clusters with coverage count | Particle, Pulse indentation | Adopt now | 4 |
| News tagged to each stock | Bloomberg CN, Trendlyne, TradingView | Adopt, plus indirect exposure | 18 |
| AI labelled by review tier, with source links | LSEG, Bloomberg | Adopt | 15, 20 |
| Honest "no cause found" line | Benzinga WIIM | Adopt for links, never to explain price moves | 18 |
| Licensed exposure graphs, real-time wires, audio squawk | SPLC, GeoRev, Reuters, Benzinga | Out of reach; approximate exposure from annual reports | 13 |
| "Positive impact" tags, "stocks to watch", "time for rotation" | Kotak Neo, press | Avoid | 0 |

## Official feeds, GDELT and two paid plans cover the desk; index values are the fee trap

**Official sources are the legally safest base of the news feed.** They are free, structured and timestamped, and most answered from a cloud address on 6 Dec 2026:

- **US:** Fed press, monetary-policy and speech RSS; USTR; OFAC; SEC 8-K Atom (only with a declared User-Agent, at most 10 requests a second).
- **Other central banks:** ECB, Bank of England, Bank of Japan.
- **India:** RBI press releases and notifications, SEBI, PIB, and NSE online announcements.

([Federal Reserve RSS](https://www.federalreserve.gov/feeds/feeds.htm); [SEC EDGAR access](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data); [Global news sources notes](../research_notes/Global%20news%20and%20markets%20intelligence/global_news_sources.md)).

Reuse rights differ by publisher:

- **US federal works are public domain** ([17 U.S.C. §105](https://www.law.cornell.edu/uscode/text/17/105)).
- **PIB** material "may be reproduced free of charge" with prominent acknowledgement ([PIB copyright policy](https://pib.gov.in/Content/102_2_Copyright-Policy.aspx)).
- **ECB** press releases permit reproduction with the source acknowledged ([ECB disclaimer](https://www.ecb.europa.eu/home/disclaimer/html/index.en.html)).
- **RBI, Bank of England and Bank of Japan** reuse terms were not retrieved. Until they are, FinLit should show a headline, a link and its own summary for these.
- **IMF, OPEC, the White House and the World Bank** returned 403 or 404 on their RSS and need page polling later.

**GDELT is the only free, licence-clean, multilingual 15-minute world index.** Its datasets are available for "unlimited and unrestricted use for any academic, commercial, or governmental use" with a citation and link ([GDELT terms](https://www.gdeltproject.org/about.html)). It covers 65 machine-translated languages, but its DOC API returned HTTP 429 to requests sent six seconds apart and asks for one request every five seconds ([GDELT DOC 2.0](https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/)). GDELT is therefore a metadata and tone layer, not a text source.

**Publisher RSS is a grey zone.** Bloomberg, BBC, FT, SCMP, Al Jazeera, Economic Times and Mint feeds worked on 6 Dec. But:

- Nikkei limits its RSS to "personal, noncommercial use" ([Nikkei Asia RSS](https://info.asia.nikkei.com/rss)).
- Dow Jones bars RSS content in "any commercial product" without consent ([Cision/Dow Jones](https://cision.com/legal/service-appendices/dowjones)).
- Reuters has had no public RSS since mid-2020 ([Feeder KB](https://feeder.co/knowledge-base/rss-content/reuters-rss-feeds/)).
- Moneycontrol's feed was stale (newest item from April 2024).

**Paid news APIs give FinLit access to articles, not the right to republish them.** NewsAPI.org forbids using its service "to reproduce or republish copyrighted material" ([NewsAPI.org terms](https://newsapi.org/terms)). Perigon says a subscription "does not itself grant permission to republish" ([Perigon pricing](https://perigon.io/pricing)). The candidates:

| Provider | Price | What it offers | Licence notes |
|---|---|---|---|
| NewsAPI.ai (Event Registry) | **$150 a month for 10K tokens**, $220 for 20K | Full text, event clustering, 150,000+ outlets, 50+ languages ([NewsAPI.ai plans](https://newsapi.ai/plans)) | Pricing page is silent on licence |
| GNews Essential | **€49.99 a month** | Full content, history since 2020 ([GNews pricing](https://gnews.io/pricing)) | States commercial use |
| Marketaux | $29–$199 a month | Entity tags ([Marketaux](https://www.marketaux.com/pricing)) | NSE/BSE ticker coverage unconfirmed |
| Finnhub | — | Company news "only available for North American companies" ([Finnhub swagger](https://finnhub.io/static/swagger.json)) | — |
| Tiingo | — | — | Bars showing its data to anyone else ([Tiingo pricing](https://www.tiingo.com/about/pricing)) |

**Market data has a clear fee trap.** Almost every cheap API tier is licensed for personal or internal use:

- Twelve Data individual plans are "licensed for personal or internal use" ([Twelve Data pricing](https://twelvedata.com/pricing)).
- FMP display needs "a specific Data Display and Licensing Agreement" ([FMP pricing](https://site.financialmodelingprep.com/api/pricing-md)).
- EODHD's $499 internal plan says displaying data outside the company "is not permitted" ([EODHD commercial](https://eodhd.com/commercial-pricing)).

The cheapest published plan that includes "External display data access" is **Twelve Data Venture at $149 a month, or $124 billed annually**. It covers EOD global equities and ETFs and real-time US stocks, but "EOD prices – external distribution" is custom-priced ([Twelve Data business](https://twelvedata.com/pricing-business)).

Delayed US stock and ETF last-sale data carries no CTA display-unit fees. Index values get no such relief: "the same contract requirements that apply in respect of real-time index information also apply when such information has been delayed" ([CTA policy](https://ctaplan.com/publicdocs/ctaplan/Policy_Delayed_Market_Data.pdf)). Other fees:

- **CME** ended free delayed-website packages on 1 Apr 2025 ([CME fee list](https://www.cmegroup.com/market-data/files/june-2026-market-data-fee-list.pdf)).
- **ICE** charges $3,000 for public display of delayed Brent futures ([ICE Futures Europe policy](https://www.ice.com/publicdocs/futures/ICE_Futures_Europe_Market_Data_Policy.pdf)).
- **FTSE Russell** bars websites outright ([FTSE Russell terms](https://www.ice.com/publicdocs/FTSE_Russell_Real-Time_Delayed_Data_end_users_terms.pdf)).
- **NSE** charges **₹1,20,000 a year per display medium** for a 15-minute-delayed one-minute snapshot, and website and app are charged separately ([NSE tariff](https://nsearchives.nseindia.com//web/mediaattachment/2026-04/Download_1_min_Snapshot_15_minute_delayed_Tariff.pdf)).
- **NSE IX** (GIFT Nifty) data is sold through NSE Data & Analytics ([NSE index feed spec](https://nsearchives.nseindia.com//web/mediaattachment/2026-05/Realtime_Index_Feed_Data_v1.29.pdf)).
- **NSE's non-display policy** covers machine use of real-time, delayed, snapshot and EOD data ([NSE non-display policy](https://nsearchives.nseindia.com/web/sites/default/files/inline-files/Non_Display_Policy.pdf)).

TradingView widgets carry their own exchange licensing. They may only stream delayed data (FX and crypto are real-time) and cannot be exported ([TradingView widget FAQ](https://www.tradingview.com/widget-docs/faq/data/)). That makes them the cheap legal route for index and futures visuals, but TradingView's commercial widget terms still need a read. The same logic suggests a likely risk in today's always-on MCX loop: one MCX vendor says public sites may show only data delayed by at least one day, with exchange approval ([TrueData](https://truedata.in/market-data-apis)). This is a vendor summary, not MCX's rulebook, so it belongs in the Part 0 licence review.

**Macro and the calendar run almost entirely on free official data.** The free sources and their terms:

- **Treasury Fiscal Data** is open with no token ([Fiscal Data API](https://fiscaldata.treasury.gov/api-documentation/)).
- **EIA** is public domain ([EIA reuse](https://www.eia.gov/about/copyrights_reuse.php)).
- **The World Bank Pink Sheet** is CC BY 4.0 ([World Bank licences](https://datacatalog.worldbank.org/public-licenses)).
- **ECB statistics** may be reused unmodified with "Source: ECB statistics." ([ECB reuse policy](https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html)).
- **BLS** allows 500 queries a day, but its website blocks scripts ([BLS API FAQ](https://www.bls.gov/developers/api_faqs.htm)).
- **MoSPI** has an API and an official MCP server ([MoSPI MCP](https://mcp.mospi.gov.in/)).
- **FOMC dates** are published through 2027 ([Fed FOMC calendars](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm)).
- **Fed rate odds**: the Atlanta Fed's Market Probability Tracker publishes them with downloadable history ([Atlanta Fed MPT](https://www.atlantafed.org/research-and-data/data/market-probability-tracker)). CME's FedWatch API has no published price.

The licensed pieces are PMIs and consensus forecasts. S&P Global's PMI headline is free, but its bulletins prohibit reproduction without permission ([S&P Global PMI](https://prod.azure.ihsmarkit.com/marketintelligence/en/mi/products/pmi.html)). Consensus forecasts need a vendor licence.

| Layer | Recommended source | Cost | Licence status | Display rule |
|---|---|---|---|---|
| Official wire | Fed, ECB, BoE, BoJ, RBI, SEBI, PIB, USTR, OFAC, SEC 8-K, NSE RSS | Free | Public domain or reuse with acknowledgement (RBI/BoE/BoJ unverified) | Full text or summary where the licence allows; else headline and link |
| World coverage and tone | GDELT DOC 2.0 (port of `lab-global-tone`) | Free | Commercial use with citation | Volume and tone trends; links |
| Media coverage and clusters | NewsAPI.ai 10K | $150/mo | Confirm display in writing | Headline, source, time, link; body used internally only |
| Fallback media API | GNews Essential | €49.99/mo | Commercial use stated | Same |
| Publisher RSS | ET, Mint, BBC, FT, SCMP, Al Jazeera (after permission); never Nikkei or Dow Jones | Free | Grey; needs permission | Headline and link only |
| US ETFs, ADRs, global ETFs | Twelve Data Venture | $124–149/mo | External display included; confirm in writing | "Delayed 15 min" or "EOD" label |
| Index and futures visuals | TradingView widgets | Free | TradingView carries exchange licences; read the widget terms | Branded, no storage |
| Rates, FX, energy, metals | Treasury, Fed H.10/H.15, NY Fed, EIA, ECB, BoE (OGL), World Bank, FBIL | Free | Public domain, OGL or CC BY | Attribution strings on the sources page |
| Calendar | Official schedules plus BLS, BEA, MoSPI, ECB actuals | Free | Official | No consensus; PMI headline with link |
| GIFT Nifty, India 10Y, PMI history, freight, crypto | NSE IX, FBIL/CCIL, S&P Global, Baltic/Drewry, CoinGecko | Paid or unknown | Licence required | Not shown until a founder decision |

## The impact engine should trace channels and disclosed exposure, not sentiment

About ten channels carry world events into Indian equities. Each has documented Indian episodes:

- **Crude oil.** The RBI's rule of thumb is that a $10 a barrel rise adds about **$12.5 billion to the current account deficit and about 49 basis points to headline CPI** ([RBI Mint Street Memo 17](https://www.rbi.org.in/scripts/msm_mintstreetmemos17.aspx)). In the March 2026 Hormuz shock, Brent went from $78 to $112.2, India VIX reached 22.8 and FPIs took out $10.8 billion in under three weeks ([RBI Bulletin, Mar 2026](https://www.rbi.org.in/Scripts/BS_ViewBulletin.aspx?Id=24043)).
- **US demand.** When Accenture cut its outlook in June 2026, the Infosys ADR fell about 10% overnight ([Business Today](https://www.businesstoday.in/amp/markets/stocks/story/infosys-tcs-hcl-tech-shares-why-accentures-softer-guidance-is-alarm-bell-for-indian-it-investors-537937-2026-06-19)).
- **AI disruption fears.** Nifty IT fell **5.51% on 12 Feb 2026** ([Business Today](https://www.businesstoday.in/markets/stocks/story/nifty-it-crashes-over-5-as-ai-disruption-us-rate-cut-concerns-515910-2026-02-12)).
- **US tariffs.** The 50% US tariff of August 2025 hit textiles, gems, shrimp and organic chemicals, while pharma and smartphones were exempt ([Al Jazeera](https://aljazeera.com/economy/2025/8/27/trumps-india-tariffs-take-effect-which-sector-will-be-hit-whats-exempt)).
- **China supply.** China supplies **65–86%** of key API import categories ([NITI Trade Watch via Upstox](https://upstox.com/news/business-news/latest-updates/india-s-pharma-china-problem-isn-t-over-niti-aayog-flags-heavy-api-dependence/article-195889/)).
- **Shipping.** CRISIL found the Red Sea disruption hit capital goods and fertilisers hardest and pharma and metals least ([CRISIL](https://crisil.com/content/crisilratings/en/home/newsroom/press-releases/2024/01/red-sea-crisis-to-have-differential-impact-across-sectors.html)).

The same event often moves sectors in opposite directions. Higher crude raises costs for paints, tyres and airlines and raises realisations for upstream producers. Administered fuel pricing changes how exposed oil marketers are ([RBI WP 01/2023](https://rbi.org.in/Scripts/PublicationsView.aspx?id=21626)). **That is why plain sentiment fails and the engine must store a channel, a mechanism and a regime flag per rule.**

The statistics are real but modest:

- **Weak correlations.** Brent's correlation with Indian sector indices runs only **0.11–0.20** ([RBI WP 01/2023](https://rbi.org.in/Scripts/PublicationsView.aspx?id=21626)).
- **Noisy next-day transmission.** Nifty closed in the same direction as the prior day's S&P 500 **59.7% of the time** but matched large moves only 33.7% of the time ([Groww Digest](https://digest.groww.in/p/what-if-the-indian-markets-were-not)).
- **Studies that contradict each other.** Two Russia–Ukraine event studies on Indian sectors reached opposite signs ([Bhattacharjee et al.](https://emerald.com/insight/content/doi/10.1108/JES-03-2023-0136); [Saini et al.](https://ideas.repec.org/a/ids/ijdipe/v9y2023i1p93-111.html)).
- **Drifting coefficients.** IT margin sensitivity to the rupee moved from about 20–25 basis points per 1% in 2019 to 50–110 basis points in 2026 appreciation scenarios ([Bajaj Broking](https://www.bajajbroking.in/share-market-news/rising-rupee-indian-it-firms-face-potential-margin-pressure-of-up-to-110-bps)).

The honest output is therefore three numbers with a sample period, never a point forecast:

1. Direction consistency: a hit rate with N.
2. Typical size: the interquartile range of moves.
3. How much of the sector's daily variance the factor explains (R²).

The method stack follows from this:

- **Rolling betas.** 250-day and 750-day regressions of sector and stock excess returns on factor changes, with Newey-West errors and a flag when the sign flips in more than 30% of windows.
- **Analog engine.** Non-overlapping past episodes of a trigger such as "Brent weekly change ≥ +5%", reporting N, median, interquartile range and hit rate at t+1, t+5 and t+20, and saying "N too small" below 8.
- **Event-study CARs** with placebo dates for tagged corporate events such as USFDA import alerts.

([Impact mapping notes](../research_notes/Global%20news%20and%20markets%20intelligence/impact_mapping_and_compliance.md)).

Factors should come from free official series, not licensed index or futures feeds, because computing on those is "non-display" use that exchanges license separately ([NSE non-display policy](https://nsearchives.nseindia.com/web/sites/default/files/inline-files/Non_Display_Policy.pdf); [LME non-display FAQ](https://www.lme.com/-/media/files/data/market-data-licencing/non-display/lme-non-display-licence-guidance-and-faqs-july-2026.pdf)).

**Company-level statements need company-level evidence.** Ind AS 108 requires every listed entity to disclose revenue from its home country and from foreign countries, with material countries shown separately, and whether any single customer is 10% or more of revenue ([IFRS 8 entity-wide disclosures](https://standards.aasb.gov.au/node/408)). The rest comes from annual-report narrative: import dependence, hedging, and the USFDA status of each plant. Claude's Citations feature returns the quoted text and page for PDF facts. It cannot share a request with structured outputs, so extraction takes two passes ([Anthropic Citations](https://platform.claude.com/docs/en/build-with-claude/citations)). A sector rule becomes a company statement only when that company's disclosed exposure passes a threshold, and the card then cites the page. Many Indian companies disclose only "India / outside India". That limits coverage, and the card must say so rather than guess.

**The pipeline should use AI for structure and selection, not for facts.** Bloomberg's corrections show that summaries invent dates and mischaracterise facts. Apple paused its news summaries after merged alerts produced false headlines ([TechCrunch](https://techcrunch.com/2025/01/16/apple-pauses-ai-notification-summaries-for-news-after-generating-false-alerts)). The FinRetrieval benchmark found that tool access, not model capability, decides accuracy ([FinRetrieval](https://arxiv.org/pdf/2603.04403)). The engine's stages:

1. **Classify.** A small model classifies each story into a fixed taxonomy of 40–80 event types and scores India relevance and novelty.
2. **Link.** Tickers come only from a deterministic alias table; the model may only choose among candidate IDs.
3. **Gate.** Only stories that pass an importance gate reach the larger model.
4. **Reason.** That model reasons over retrieved rule, statistic and exposure rows, and may cite only evidence IDs present in its context. Uncited claims are dropped, and every number is filled from SQL.

Evaluation must replay only news published after the model's training cutoff. Look-ahead memorisation measurably inflates LLM news backtests ([Glasserman & Lin](https://arxiv.org/abs/2309.17322); [Gao, Jiang & Yan](https://arxiv.org/html/2512.23847v1)).

Cost is small at Haiku 5.5's $0.10/$0.50 per million tokens with 50% off for batches ([Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)):

- **Classification:** 5,000 stories a day comes to about **$0.57 a day**.
- **Reasoning:** about 50 gated stories a day with 20,000 tokens of context each on Sonnet adds roughly $2–5 a day.

Total model spend is an estimated $100–180 a month.

Confidence tiers need explicit criteria:

- **High:** a documented mechanism, plus the company's own disclosure, plus a beta sign stable in at least 80% of windows, plus an analog N of at least 10 with a hit rate of at least 70%.
- **Low:** a mechanism with no stable statistics.

The starter rule base below rewrites the researchers' sector matrix in mechanism language rather than "good/bad". This is how it should appear on FinLit.

| World trigger | Channel | Where costs or prices move (mechanism) | Where demand or flows move | Evidence strength |
|---|---|---|---|---|
| Brent up sharply | Input cost, import bill, rupee | Input costs rise for paints, tyres, airlines, chemicals; realisations rise for upstream oil | Rate-sensitive sectors via yields | High for cost direction, medium for price reaction |
| Rupee weakens vs dollar | Translation, export pricing | Import costs rise for importers and dollar borrowers | Rupee revenue rises for IT, pharma exporters, textiles | Medium |
| US IT peer guidance cut | US demand read-through | — | US demand signal for Indian IT services | Medium (repeated, both signs) |
| Fed hawkish surprise or US 10Y up | Flows, rupee, local yields | Funding costs for NBFCs and real estate | FPI flows for the broad market | Medium for flows, low for sector split |
| China steel exports or Indian safeguard duty | Price competition or protection | Steel costs for autos and capital goods when a duty applies | Domestic steel realisations | Medium |
| China API disruption | Input supply | Input costs for formulators dependent on China | Domestic API makers | Medium |
| US tariff change on India | Export demand | — | Textiles, gems, shrimp, organic chemicals | High for exposure |
| Red Sea or Hormuz disruption | Freight, transit time | Freight costs for capital goods, fertilisers, agri exporters | Freight forwarders | Medium |
| Gold up | Collateral value | — | Loan capacity of gold-loan NBFCs | Medium |
| USFDA import alert | US revenue at the named plant | — | The named company's US sales from that site | High for the named firm |

## Copyright and SEBI both stop at company-level direction sold for a fee

**On copyright, the safe pattern is facts, short attributed headlines, links and FinLit's own analysis.** Copying that substitutes for the original is not protected:

- **Indian law.** India allows fair dealing "for reporting of current events and current affairs" ([CAM blog](https://corporate.cyrilamarchandblogs.com/2025/06/fair-dealing-in-the-digital-age-navigating-copyright-for-news-and-online-content-in-india/)). In 2026 the Delhi High Court held that wholesale reproduction of ANI news videos was not fair dealing ([LiveLaw](https://www.livelaw.in/high-court/delhi-high-court/wholesale-reproduction-of-news-videos-not-fair-dealing-delhi-high-court-grants-relief-to-ani-in-copyright-suit-against-rsy-news-553191)). On 24 Jul 2026 the same court refused ANI an interim injunction against OpenAI on a prima facie fair-dealing view, but that ruling concerns model training, and the suit is pending ([LiveLaw](https://www.livelaw.in/high-court/delhi-high-court/delhi-high-court-rejects-ani-copyright-suit-open-ai-chatgpt-542736)).
- **United States.** Dow Jones' suit against Perplexity, which targets exactly the "AI summary of news" product, survived dismissal ([Loeb & Loeb](https://www.loeb.com/en/insights/publications/2025/08/dow-jones-and-company-inc-v-perplexity-ai-inc)).
- **European Union.** The EU exempts only hyperlinks and "very short extracts", read strictly ([Kluwer Copyright Blog](https://legalblogs.wolterskluwer.com/copyright-blog/taking-freedom-of-information-seriously-the-very-short-extracts-limitation-in-article-15-cdsm-directive-and-how-not-to-implement-it-part-1/)).

FinLit should therefore:

- show the headline (or its own neutral one-liner), source, time and link;
- never copy ledes, descriptions or images;
- run AI summaries only over public-domain or reuse-permitted official sources, or over facts synthesised across many sources, never as a paragraph-by-paragraph rewrite of one article;
- respect robots.txt and paywalls;
- keep a takedown address.

A site that curates news and writes commentary may also be a "publisher of news and current affairs content" under Part III of the IT Rules 2021. That brings a Code of Ethics, a three-level grievance mechanism and intimation to the Ministry of Information and Broadcasting ([PRS](https://prsindia.org/billtrack/the-information-technology-intermediary-guidelines-and-digital-media-ethics-code-rules-2021)). Counsel should confirm whether this applies.

**On securities law, the risk turns on "opinion concerning securities" provided "for consideration".**

- **What counts as research.** SEBI's RA Regulations define a research report as communication with "an opinion concerning securities … providing a basis for investment decision". The definition excludes "commentaries on economic, political or market conditions", "discussions on the broad-based indices", "statistical summaries of financial data of the companies" and "technical analysis relating to the demand and supply in a sector or the index".
- **Who must register.** A research analyst is anyone who "for consideration" provides research services, including to "the general public". Buy, sell or hold calls, price targets, model portfolios and trading calls are named research services ([SEBI RA Regulations, Oct 2026](https://www.sebi.gov.in/sebi_data/attachdocs/oct-2026/1792127227860.pdf)).
- **Public-media advice.** Widely available public-media advice is outside the Investment Adviser rules. But SEBI's FAQ routes public-media opinions on securities into the RA rules ([SEBI IA Regulations](https://www.sebi.gov.in/sebi_data/attachdocs/aug-2026/1785912187595.pdf); [SEBI IA FAQs](https://www.sebi.gov.in/sebi_data/faqfiles/aug-2025/1755174193178.pdf)).
- **Partner risk.** Regulation 16A bars SEBI-regulated brokers and AMCs from "any direct or indirect association" with unregistered persons who advise or make return claims. "Association" includes referrals and IT integration ([SEBI Intermediaries Regulations](https://www.sebi.gov.in/sebi_data/attachdocs/oct-2026/1792753250139.pdf)). FinLit's content standard therefore governs its partnerships too.
- **Disclaimers are not a shield.** The Avadhut Sathe order impounded about ₹546 crore despite routine "no tips" disclaimers, because "the essence of the communication is to convince/induce … to invest" ([SEBI order](https://www.sebi.gov.in/sebi_data/attachdocs/dec-2025/ORDER_1764842991.pdf)).
- **Price data and "education".** The May 2026 circular imposes a 30-day lag on price data used for investor education ([Outlook Money](https://www.outlookmoney.com/invest/sebi-revises-norms-for-sharing-and-usage-of-price-data-for-educational-purposes)). FinLit should therefore present itself as a licensed data and analytics platform, not as "education only".
- **AI rules.** SEBI's AI guidelines were still pending in November 2026, with emphasis on disclosure, accountability and a human in the loop ([YourStory](https://yourstory.com/2026/11/sebi-issue-ai-usage-guidelines-investor-protection)). FinLit should adopt that substance now.

FinLit's own rule is stricter still. It says "describe, never advise", bans buy, sell, hold, reduce, avoid, accumulate, target, "best", multibagger and top pick, and fixes a disclaimer ([CLAUDE.md](../finlit-platform/CLAUDE.md)). For world cues it already says "Facts only: 'US 10-year yield up 0.08 points', never 'bad for Indian banks'" ([GLOBAL-MARKETS.md](../finlit-platform/docs/GLOBAL-MARKETS.md)).

Five design rules follow from the law and the house rule together:

1. **Mechanism direction only.** Arrows describe what happens to costs, realisations, demand or flows ("input costs rise for paint makers"), never to a sector's or stock's price. kartavyabhushan's ▲/▼ markers on sectors do not survive this rule.
2. **Price history as statistics.** Historical price behaviour appears only as statistics with N, range and period.
3. **Company output is cited facts.** Company-level output is limited to disclosed exposure with page citations, and is never ranked by expected gain or loss.
4. **The richest sector material is free.** Channels, sector maps and explainers are free, where the "for consideration" trigger is weakest. Paid plans add depth of evidence, not direction.
5. **No public accuracy claims without counsel.** Any published "accuracy" of the engine could read as a performance claim, so it stays internal until counsel clears it.

The banned-word linter must also be context-aware. "Target" is legitimate in "the RBI's 4% inflation target" and must be banned only in "target price" or "target of Rs".

## Twenty-two parts build the Global Desk one pull request at a time

### Recommended path

**The decision: build licence-clean, India-first and evidence-first, in three phases, and do not buy a terminal-class wire.**

- **Phase 1 (Parts 0–12) is the minimum lovable Global Desk.** It joins kartavyabhushan's two disconnected halves: a live clustered feed where every story carries a rule-based "how this reaches India" card, plus a licence-clean world markets screen, an economic calendar with an India angle, a driver library and an automated pre-open brief. It needs only two purchases, NewsAPI.ai and Twelve Data Venture. It adds no embedding model and no vector store, so it fits the t3.small.
- **Phase 2 (Parts 13–18) adds the evidence engine.** It brings cited company exposure, factor statistics and analogs, gated LLM reasoning, a compliance gate, sector heat, and Global links on every stock, sector and fund.
- **Phase 3 (Parts 19–21) personalises and polishes.** It adds saved feeds and exposure alerts, FinLit AI and MCP tools, the dense multi-panel terminal layout and Hindi.

The reasons for this order:

- Licensing and SEBI risk grow with each step from headlines toward company-level output, so the riskiest layer comes last and behind counsel.
- The rule base and exposure data are the moat. Google, Perplexity and Groww already supply free chat.
- Every Phase 1 part is useful on its own if later phases slip.

Every part follows the same platform conventions:

- **Tables:** new tables start at migration 172.
- **Jobs:** each job is declared in [jobs/registry.py](../finlit-platform/backend/finlit/jobs/registry.py) with an SLA, memory weight and time limit, and shows in `/api/jobs/status`.
- **Outbound fetches:** they use `netguard.PinnedTransport` with an honest FinLit User-Agent ([netguard.py](../finlit-platform/backend/finlit/netguard.py)).
- **Routes:** routes live under `/api/world/*`, each with its own entitlement check and a Vite dev-proxy entry, cached in Redis and never at Cloudflare.
- **Navigation:** a new "World" group sits in [lib/nav.ts](../finlit-platform/frontend/src/lib/nav.ts) MENU, on the ticker-strip page list and in the phone HUBS, with new rows in [goliveData.js](../finlit-platform/frontend/src/landing/goliveData.js).
- **Models:** the model is chosen through the Console engine picker, with no model names in code.
- **Proof of done:** tests, green CI, desktop and phone screenshots in light and dark, a live check after auto-deploy, and one branch and PR per part. The tables below list only what is specific to each part.

Size key:

- **S:** one layer, one focused PR.
- **M:** backend and frontend in one PR.
- **L:** to be split into two PRs, marked a and b.

### Plan placement (recommendation)

| Capability | Free | MF + ETF ₹1,700 | Equity ₹3,300 | Combined ₹4,499 | Gold ₹5,500 | Platinum ₹10,000 |
|---|---|---|---|---|---|---|
| Global Desk feed, story pages, official wire, GDELT tone | Yes | Yes | Yes | Yes | Yes | Yes |
| World markets screen, economic calendar, driver library | Yes | Yes | Yes | Yes | Yes | Yes |
| "How this reaches India" card: channels and sectors | Yes | Yes | Yes | Yes | Yes | Yes |
| Pre-open brief and evening wrap | Headline version | Headline | Headline | Headline | Full, with sector heat and watchlist section | Full |
| Saved feeds | 1 | 3 | 3 | 5 | 10 | 25 |
| Fund exposure to world drivers | — | Yes | — | Yes | Yes | Yes |
| Global links tab: direct and indirect stories, cited exposure facts | Sector part only | — | Yes | Yes | Yes | Yes |
| Sector heat from world events, sector analog explorer | — | — | — | — | Yes | Yes |
| Exposure alerts on watchlist and portfolio | — | Daily digest (funds) | Daily digest | Daily digest | Intraday | Intraday |
| Stock-level factor sensitivities and analogs (after Part 16) | — | — | — | — | — | Yes |
| "Ask about this story" (FinLit AI allowance) | — | — | — | 60/month | 100/month | 300/month |

The placement follows today's pattern:

- News & filings, FII/DII flows and India economy are free.
- Sector Pulse, Sector Rotation and Market events are Gold and Platinum.
- Stress Lab is Platinum-only.
- FinLit AI is Gold 100, Platinum 300 and Combined 60 questions a month.

([goliveData.js](../finlit-platform/frontend/src/landing/goliveData.js)). Keeping channel-level content free also keeps it away from the "for consideration" trigger.

### Parts at a glance

| # | Part | Size | Phase | Depends on |
|---|---|---|---|---|
| 0 | Foundations: decisions, licence register, wording rules | S | 1 | — |
| 1 | World data store and licence clean-up of the public tracker | M | 1 | 0, D1 |
| 2 | Entities, aliases and the driver/event taxonomy | M | 1 | 0 |
| 3 | Official wire and the news core tables | M | 1 | 0, 2 |
| 4 | Media coverage lane, advice filter and story clustering | M | 1 | 3, D2 |
| 5 | GDELT coverage and tone (port `lab-global-tone`) | S | 1 | 2 |
| 6 | Global Desk: feed, filters, reading pane, story pages | L (6a/6b) | 1 | 3, 4 |
| 7 | World markets screen | M | 1 | 1 |
| 8 | Economic calendar and world macro tiles | M | 1 | 1, 2 |
| 9 | Driver library and channel rule base | M | 1 | 2 |
| 10 | Story impact cards v1 (rule-based) | M | 1 | 4, 9 |
| 11 | India pre-open brief and evening wrap | M | 1 | 1, 6, 8, 10 |
| 12 | Quality harness, gold set and freshness monitoring | M | 1 (then continuous) | 3, 10 |
| 13 | Company exposure data layer | L (13a/13b) | 2 | 2 |
| 14 | Factor statistics: betas, analogs, event studies | L (14a/14b) | 2 | 1 |
| 15 | Impact engine v2: LLM classification, linking, gated reasoning | L | 2 | 10, 12, 13, 14 |
| 16 | Compliance hardening and counsel gate | S | 2 | 0, 15 |
| 17 | Sector heat from world events and the analog explorer | M | 2 | 10, 14 |
| 18 | Global links on stocks, sectors and funds | M | 2 | 13, 15, 16 |
| 19 | Saved feeds, alerts and exposure digests | M | 3 | 6, 18 |
| 20 | FinLit AI and MCP integration | M | 3 | 6–18 |
| 21 | Terminal layout, Hindi and phone polish | M | 3 | 6–18 |

### Part-by-part specification

#### Part 0 — Foundations: decisions, licence register, wording rules (S)

| Field | Specification |
|---|---|
| Goal | Fix the rules every later part obeys before any code ingests a headline |
| User sees | A public "Sources and licences" page with every attribution string (FRED disclaimer sentence, "Source: ECB statistics.", UK OGL, CC BY 4.0, GDELT citation, e-Stat credit), a "Report a problem / takedown" contact, and a "How FinLit uses AI" note |
| Data and licence | Creates the licence register: one row per candidate source with display class (full text / summary with attribution / headline and link / metadata only / internal only / Lab only), evidence URL, attribution text and review date. Reviews today's public `/api/global-markets` and MCX `/api/commodity-prices` against it |
| Backend | Migration 172 `world_sources`. One shared `wording.py` linter built from `company_brief.core.ADVICE` and `ask/service.ADVICE`, adding should, opportunity, stop-loss, "target price"/"target of Rs", "likely to rally/crash", multibagger, top picks, "stocks to buy/watch", and ranking phrases, with an allowlist ("inflation target", "best-known"). `docs/WORLD.md`: this plan, the decision log, and the triage of `lab-global-*` branches |
| Frontend | Sources page, takedown contact, AI note; "World" menu group added behind a feature flag |
| Plan | Public pages |
| Guardrails | The founder's 26–27 Nov licence decisions are recorded as Lab-scoped; a public surface may only show what its register row allows |
| Proof of done | Linter tests (banned list, allowlist, real headlines from TradingView screenshots); register seeded with at least 40 sources, each with evidence; counsel brief sent and logged |
| Depends on | — |
| Size | S |
| Risks | Linter false positives on central-bank language; mitigated by the allowlist and a test corpus |

#### Part 1 — World data store and licence clean-up of the public tracker (M)

| Field | Specification |
|---|---|
| Goal | One licence-clean store for world prices, rates and FX feeding every screen; public pages stop showing personal-licence data |
| User sees | The Dashboard and Markets-today tracker shows source, "Delayed 15 min" or "EOD", and an as-of time on every row. Rows without a clean source show a dash with the reason, as the India 10Y tile already does |
| Data and licence | Treasury yield curve and Fiscal Data (open); Fed H.15/H.10 and NY Fed EFFR (public domain); EIA (public domain); ECB (unmodified, attributed); World Bank Pink Sheet (CC BY 4.0); FBIL rupee (existing); Twelve Data Venture for US ETFs, ADRs and global ETFs after written confirmation (decision D1); TradingView widgets for index visuals. Removed from public pages: FRED SP500/NASDAQCOM/DJIA/NIKKEI225, free Twelve Data and EODHD keys, Yahoo |
| Backend | Move the official fetchers from `lab/global_cues.py` into a shared `world/series.py` used by both Lab and public; keep `macro_points` `glob.*` keys; new `world_quotes_daily` (symbol, date, close, prev, source, licence_class); light job `world-markets` (AFTER_CLOSE and MORNING, SLA 30 h) plus a Redis-only delayed refresher during US hours where the licence allows; `global_markets.py` reads the store; new datasets in `freshness.py` |
| Frontend | `GlobalMarkets.tsx` shows source, delay and as-of per row, and licence dashes |
| Plan | Free (as today) |
| Guardrails | CTA/Nasdaq delay labels; no raw downloads; register check on every row |
| Proof of done | Test that every public row maps to a register row whose display class allows it; test of the no-key dash; live `/api/global-markets` rows carry `source`, `delay`, `as_of` |
| Depends on | 0; decision D1 |
| Size | M |
| Risks | Without Venture, index rows fall back to widgets only; storage terms of vendors unread |

#### Part 2 — Entities, aliases and the driver/event taxonomy (M)

| Field | Specification |
|---|---|
| Goal | A deterministic dictionary so stories link to Indian symbols and world drivers without a model inventing tickers |
| User sees | Nothing directly; a Console page lists aliases and unresolved mentions |
| Data and licence | `companies` and `company_classification` (NSE/BSE codes, ISIN), ADR map (INFY, WIT, HDB, IBN, RDY), PSU abbreviations (HAL, BEL, BDL), brands to listed parent (editor-entered), countries (reusing FinLit AI's country table), commodities (MCX specs), central banks, factors |
| Backend | Tables `entities` (kind: company, country, commodity, central bank, factor, sector, index, person), `entity_aliases` (alias, language, entity, source, confidence), `world_drivers` (codes for about 25 drivers), `event_types` (40–80 types, a crosswalk from CAMEO/ACLED plus corporate and macro types); matcher module (exact, normalised, fuzzy) with an unresolved-mention log |
| Frontend | Console alias review page |
| Plan | Internal |
| Guardrails | Later model calls may only choose among candidate IDs from this table |
| Proof of done | 300-headline fixture with expected links; exact-match precision ≥ 0.95; ambiguity tests (ITC, L&T, Tata, Titan) need context words |
| Depends on | 0 |
| Size | M |
| Risks | Short-name ambiguity; aliases drift after renames (load exchange name-change files via the relay) |

#### Part 3 — Official wire and the news core tables (M)

| Field | Specification |
|---|---|
| Goal | Authoritative, timestamped world and India items every few minutes: the breaking strip and the anchors for clustering |
| User sees | Through Part 6, an "Official" lane and breaking strip: Fed, ECB, BoE, BoJ, RBI press and notifications, SEBI, PIB, USTR, OFAC, selected SEC 8-Ks, NSE announcements |
| Data and licence | US federal public domain; PIB and ECB reusable with acknowledgement; RBI/BoE/BoJ shown as headline, link and FinLit summary until their terms are checked; SEC with a declared role-mailbox User-Agent at ≤ 10 req/s |
| Backend | Tables `news_items` (canonical URL with unique hash, title, title SimHash, `published_at` timestamptz, fetched_at, language, country, region, kind, display_class, tip_flag, sentiment, story_id), `news_stories` (first/last seen, lead item, official anchor, region, importance, coverage count, status), `news_item_entities` (item, entity, method, confidence). Light job `world-wire` every 5 min 06:00–24:00 IST and 15 min otherwise, using ETag/If-Modified-Since and robots.txt, with per-source health (newest item age, last success) written to `world_sources`. NSE via its RSS, or the existing relay if AWS is refused. Tone scored inside the existing `news-sentiment` job (no second model in memory). Items kept 180 days unless they lead or anchor a story; under 10 MB a day |
| Frontend | None (Part 6) |
| Plan | — |
| Guardrails | No publisher body text stored; full official text only where the register allows |
| Proof of done | Parser fixtures (RSS/Atom variants, RBI bursts), dedup test, health test; live: `world-wire` in jobs status with items from ≥ 10 sources within 24 h |
| Depends on | 0, 2 |
| Size | M |
| Risks | Feeds go stale silently (Moneycontrol's did); IP blocks; bursty releases |

#### Part 4 — Media coverage lane, advice filter and story clustering (M)

| Field | Specification |
|---|---|
| Goal | Broad global and Indian media coverage, clustered into one story per event, with advice headlines removed |
| User sees | Through Part 6: "6 outlets · first reported 10:01 IST" with the outlet list; "3 brokerage-call headlines hidden under FinLit's no-advice rule" |
| Data and licence | NewsAPI.ai 10K tokens ($150/mo) after written confirmation that headline, link and short snippet may be displayed (decision D2); GNews Essential (€49.99/mo, commercial use stated) as fallback. Publisher RSS headline and link only, and only for publishers that permit it; Nikkei and Dow Jones excluded; Google News stays Lab-only |
| Backend | Light job `world-news` every 10–15 min with 1–3 broad queries filtered locally (a 5-minute single query is 8,640 calls a month and fits 10K tokens); URL canonicalisation; MinHash/SimHash titles; clustering within 48 h requiring title similarity plus a shared entity or the provider's event ID, with the official item as anchor; ingestion-time tip filter (kartavyabhushan's list plus the Part 0 linter) sets `tip_flag`; language detection; machine-translated headlines labelled |
| Frontend | None (Part 6) |
| Plan | — |
| Guardrails | Provider body text used only internally for tagging, if its terms allow; never displayed |
| Proof of done | Fixture: the six BASF–Aether headlines become one story; the Syrma "Buy …; target of Rs 2100" headlines are flagged and hidden; quota tests; a trial-key measurement of daily India-plus-global volume (unmeasured in the research) |
| Depends on | 3; decision D2 |
| Size | M |
| Risks | Over-merging distinct events (Apple's merged alerts) is mitigated by requiring entity agreement; API terms; unknown volume |

#### Part 5 — GDELT coverage and tone, ported from `lab-global-tone` (S)

| Field | Specification |
|---|---|
| Goal | Licence-clean, multilingual coverage-volume and tone trends per driver |
| User sees | Sparklines such as "Coverage of Red Sea shipping 4× its 30-day average" in the desk side rail and on driver pages |
| Data and licence | GDELT DOC 2.0, commercial use with citation and link; one request per 5 s |
| Backend | Rebase `origin/lab-global-tone` (`gtone.py`, hourly job, `/api/lab/mood/tone`) onto main; rename the job `world-tone`; topics become Part 2 drivers; public route `/api/world/tone` carrying the GDELT citation; 429 backoff |
| Frontend | Sparkline component reused by Parts 6, 9 and 21 |
| Plan | Free |
| Guardrails | Described as coverage and tone, never as a prediction |
| Proof of done | Branch tests updated; spacing test (≥ 5 s); live data for all drivers |
| Depends on | 2 |
| Size | S |
| Risks | GDELT's manifest was intermittently empty on 6 Dec; shared-IP 429s |

#### Part 6 — Global Desk: feed, filters, reading pane, story pages (L: 6a feed and filters, 6b reading pane and story page)

| Field | Specification |
|---|---|
| Goal | A news screen of TradingView News Flow's class, ranked India-first |
| User sees | `/world` with a dense table: time (IST, relative and absolute), entity chips, story headline, outlet count, driver tag, importance. Region tabs: World, US, Europe, China, Japan, Middle East, Emerging markets, India. A breaking strip from the official wire. Filter chips with TradingView's six categories (Watchlist, Instrument, Market, Corporate activity, Country with "Top 20 economies", Provider) plus Driver, Indian sector, Importance, Official-only and Language. Reading pane: headline, source, time, chips with % change where licensed, official full text or FinLit's factual line, other coverage, story timeline, "Read at publisher". Shortcuts `/`, j/k, Enter, Alt+Shift+F, Esc. "Updated HH:MM IST" and a hidden-advice counter |
| Data and licence | Parts 3–5 |
| Backend | `/api/world/stories` (filters; `Cache-Control: public, max-age=60` like `/api/feed`; Redis), `/api/world/stories/{id}`, `/api/world/counts`; importance v1 = official anchor + coverage count + India relevance (Indian entities and drivers) + recency; entitlement checks; dev-proxy prefix |
| Frontend | `pages/World.tsx`, `pages/WorldStory.tsx`, `components/world/*`, `lib/world.ts`; menu, ticker strip, phone HUBS; on phones a single column with the pane as a full-screen sheet (avoiding kartavyabhushan's squeezed grid) |
| Plan | Free, signed in or not; watchlist and portfolio filters need sign-in |
| Guardrails | Media items shown only as headline, source, time and link; story lines in FinLit's own words from multi-source facts; no NewsArticle authorship markup for aggregated stories (unlike Journal posts); fixed disclaimer plus the AI note |
| Proof of done | API tests (filters, gates, cache headers), keyboard tests, UI tests, four views, live check with real clusters |
| Depends on | 3, 4 (5 optional) |
| Size | L |
| Risks | Thin day-one content without the paid API; density on small phones |

#### Part 7 — World markets screen (M)

| Field | Specification |
|---|---|
| Goal | One cross-asset screen (WEI/WCR/WB/GLCO-lite) with an India "why it matters" line on every tile |
| User sees | `/world/markets` tabs:<br>**Equities:** TradingView overview widget for indices, plus a table of ETF proxies (SPY, QQQ, EWJ, EWT, EWY, FXI, EEM, XLE, SOXX) with 1D/1W/1M.<br>**Indian ADRs:** INFY, WIT, HDB, IBN, RDY beside their NSE price, with implied premium or discount.<br>**Currencies:** H.10, ECB and FBIL daily rates; widget for intraday.<br>**Rates:** Treasury curve, EFFR, ECB, BoE, JGB; India 10Y as a dash with reason.<br>**Commodities:** EIA Brent and WTI, World Bank monthly metals, agri and palm oil, MCX via Dhan.<br>**Volatility:** widget.<br>The existing globe is coloured by proxy move or session status. Every tile shows source, delay and as-of |
| Data and licence | Part 1 store; widgets; World Bank half of `lab-global-em` (its Yahoo half stays in the Lab) |
| Backend | `/api/world/markets` from the store, Redis 300 s |
| Frontend | `pages/WorldMarkets.tsx`; reuse the d3-geo globe from `GlobalMarkets.tsx` |
| Plan | Free |
| Guardrails | Delay labels, attributions, TradingView branding kept, no export, "DXY" labelled as the Fed broad dollar index when that is the source |
| Proof of done | Tile-to-register tests; weekend and US-holiday states; live check during US hours |
| Depends on | 1 (India-angle lines arrive with 9) |
| Size | M |
| Risks | Widget commercial terms unread; Indian indices and GIFT Nifty availability inside widgets unconfirmed |

#### Part 8 — Economic calendar and world macro tiles (M)

| Field | Specification |
|---|---|
| Goal | An ECO-style calendar filtered to what reaches India, with an India angle on every event |
| User sees | `/world/calendar` in list and week views. Filters: country (IN, US, EA, CN, JP, GB and more), importance (set by FinLit for India relevance), category. Each row: IST time, country, event, actual, prior (no consensus), India angle, driver link. Also: FOMC, RBI MPC, ECB and BoJ dates; global peer results (Accenture, Nvidia, TSMC, ASML) linked to the IT/EMS read-through driver; PMI headline with S&P Global attribution and link; "Fed path odds" link to the Atlanta Fed tracker; event markers on Nifty and stock charts; world macro tiles with India angle |
| Data and licence | Official schedules (Fed, ECB, BoJ, RBI press releases, MoSPI release calendar; BLS dates entered by editors because its site blocks scripts); actuals from BLS, BEA, Treasury, ECB, e-Stat and MoSPI APIs; SEC XBRL peer facts from a port of `lab-global-companies` |
| Backend | Table `econ_events` (country, code, title, scheduled_at, importance, driver, india_angle, source_url, actual, prior, unit, status); Console page for the yearly seed; light job `world-calendar` (MORNING, AFTER_CLOSE, every 30 min on release days); world factors (US10Y, broad dollar, EFFR, gold) added to `macro_indicator_defs` so the Macro & Sector Outlook can use them, still labelled "Not validated" |
| Frontend | `pages/WorldCalendar.tsx`; chart-marker component for existing charts |
| Plan | Free |
| Guardrails | No consensus until licensed; no stored PMI history; attributions |
| Proof of done | Timezone and US daylight-saving tests; schedule import tests; actual-fill tests; live check on a release day |
| Depends on | 1, 2 (angles from 9) |
| Size | M |
| Risks | Manual entry of about 200–300 events a year; BLS blocking |

#### Part 9 — Driver library and channel rule base (M)

| Field | Specification |
|---|---|
| Goal | The evidence base: evergreen explainers and versioned driver → channel → sector rules |
| User sees | `/world/drivers` with about 25 cards. The 12 kartavyabhushan drivers, plus US yields, broad dollar, gas/LNG, gold, palm oil, base metals, China steel and trade defence, China API supply, US tariffs, EU CBAM, Red Sea/Hormuz shipping, USFDA actions, global IT peer guidance, AI capex and disruption, OPEC. Each card: what it is, cadence, channels, the sectors where costs, realisations, demand or flows move, dated episodes with sources, caveats and regime notes, related calendar events, and who last reviewed it and when |
| Data and licence | Human-written from cited sources (RBI, CRISIL, the press) |
| Backend | Tables `world_channels` and `driver_sector_rules` (driver, channel, sector key into the NSE taxonomy and `sector_master`, mechanism enum {input cost, realisation, export demand, domestic demand, flows/rates, regulation}, regime flag, strength, evidence jsonb, rule version, last validated, reviewer). Immutable versions with an audit log modelled on `macro_audit_log`. Console editor modelled on `NewsJournalAdmin.tsx` (MFA, audited). Publish check like the Journal's (dated https sources, linter) |
| Frontend | `pages/WorldDrivers.tsx` and driver detail pages |
| Plan | Free (lowest SEBI risk, strong for search) |
| Guardrails | Never model-written, like the Journal; mechanism language only |
| Proof of done | Publish-check tests; 25 drivers seeded with at least two dated sources each |
| Depends on | 2 |
| Size | M (content-heavy) |
| Risks | Editorial time; stale rules (the last-validated date is shown and a review reminder fires) |

#### Part 10 — Story impact cards v1, rule-based (M)

| Field | Specification |
|---|---|
| Goal | Every story shows how it can reach India: deterministic, transparent, cheap |
| User sees | A "How this reaches India" card in the pane and on the story page: matched drivers with "matched because" (terms and entities), channels, sectors with mechanism lines, links to sector pages and "companies classified in this sector", caveats, as-of; "No India link found" when nothing matches |
| Data and licence | Parts 2–5 and 9 |
| Backend | Light job `world-tag` every 10 min: driver tags from entity hits, keyword rules, provider concepts and GDELT themes into `story_drivers` (story, driver, method, matched terms, score); `/api/world/stories/{id}/impact` |
| Frontend | Impact card component reused by Parts 11, 17 and 18 |
| Plan | Free; company lists shown when signed in |
| Guardrails | No company-level direction words; the explanation of why the tag matched is visible |
| Proof of done | Driver-tag precision ≥ 0.85 on the Part 12 gold set before release; UI tests |
| Depends on | 4, 9 |
| Size | M |
| Risks | Keyword misfires (palm oil vs crude) are fixed by entity disambiguation; low recall at first |

#### Part 11 — India pre-open brief and evening wrap (M)

| Field | Specification |
|---|---|
| Goal | A First Tick / Daily Brief equivalent, built automatically from FinLit's data before the 09:00 pre-open |
| User sees | `/world/brief` and a Dashboard card: overnight US (ETF proxies), Asia (widget), Brent (EIA prior day; MCX crude as already shown on the site), USD/INR (FBIL), US 10Y, prior-day FPI flows, the top 3–5 overnight stories with their "how it reaches India" lines, and today's calendar with India angles. An evening wrap follows at 20:30 IST. GIFT Nifty appears only if decision D3 is taken |
| Data and licence | Parts 1, 6, 8, 10 |
| Backend | Light job `world-brief` at 07:50 IST (after the sector job's morning window) and 20:30 IST; table `world_briefs`; template-built with every number from SQL; labelled "Automated brief" (AI prose arrives in Part 20) |
| Frontend | Brief page, Dashboard card |
| Plan | Free headline version; Gold and Platinum get the full version once Parts 17–18 exist |
| Guardrails | No opening calls ("Nifty set to open higher"), no forecasts; GIFT Nifty is described as a market-implied level only if licensed |
| Proof of done | Fixtures for weekends, US holidays and missing data; live on two consecutive weekday mornings |
| Depends on | 1, 6, 8, 10 |
| Size | M |
| Risks | Without GIFT Nifty the brief is weaker than the press briefs on the opening cue |

#### Part 12 — Quality harness, gold set and freshness monitoring (M, continuous)

| Field | Specification |
|---|---|
| Goal | Prove tagging, linking and later engine quality, and catch staleness before users do |
| User sees | A public "Methodology and corrections" page; a Console "World health" panel |
| Data and licence | A labelled gold set: 300 stories at first, growing to 1,000, each labelled by two annotators for driver, entities and India relevance |
| Backend | CI regression tests against the gold set; freshness datasets per source and lane (official wire 30 min, media 1 h, tone 3 h, markets EOD 30 h, calendar daily) in `freshness.py`; a corrections log; an AI cost panel reading the Redis usage counters. From Part 15 onward: offline calibration that freezes the engine version, replays only post-cutoff news, scores sector mechanism tags against sector excess return over the Nifty 500 at t+1 and t+5, and compares against no-move, sentiment-only and beta-only baselines (binomial CIs, Brier score, calibration) |
| Frontend | Methodology page, Console panel |
| Plan | Public methodology; internal metrics |
| Guardrails | Calibration sets confidence tiers internally; hit rates are not published as marketing until counsel clears it (performance-claim risk) |
| Proof of done | Gold-set CI job green; freshness alerts fire in a staging test |
| Depends on | 3, 10 |
| Size | M |
| Risks | Annotation effort; labels drift as the taxonomy changes (version the taxonomy) |

#### Part 13 — Company exposure data layer (L: 13a schema, defaults and review UI; 13b cited extraction)

| Field | Specification |
|---|---|
| Goal | Company facts that let a sector rule become a company statement only when disclosed exposure passes a threshold |
| User sees | Through Part 18: facts such as "58% of FY26 revenue from North America (annual report, p. 212)" |
| Data and licence | Ind AS 108 entity-wide disclosures; annual reports already in `document_pages`; NSE/BSE XBRL; Stress Lab industry defaults labelled as judgement |
| Backend | **13a:** `company_exposure` (symbol, fy, type, metric, value, unit, basis, source_doc_url, page, cited_text, extracted_by, extracted_at, verified_by, confidence). Types: revenue_geo, export_share, customer_concentration, input_import_share, fx_hedge, usfda_sites, debt_fx, pricing_regime. Industry defaults seeded with basis "industry default". Console verification queue. Stress Lab reads company rows when present, which closes its 50-company to-do.<br>**13b:** job `exposure-extract` via Message Batches in weekday NIGHT windows. Pass one uses Citations (quoted span and page); pass two uses structured outputs to normalise. Any value without a span is rejected. Human verification for the top 500 companies |
| Frontend | Console review UI |
| Plan | Data layer |
| Guardrails | Unverified values are never shown as facts; defaults are labelled |
| Proof of done | Hand-checked set of 50 companies: ≥ 95% accuracy on accepted values, with correct rejection when a figure is not disclosed |
| Depends on | 2 |
| Size | L |
| Risks | Many firms disclose only "India / outside India"; PDF limits (32 MB, 600 pages); reviewer time |

#### Part 14 — Factor statistics: betas, analogs, event studies (L: 14a factors and betas; 14b analogs and event studies)

| Field | Specification |
|---|---|
| Goal | Honest history: how sectors and stocks have co-moved with world factors, with N, ranges and stability |
| User sees | Through Parts 17–18: statistics blocks with sample period and "past co-movement, not a forecast" |
| Data and licence | Free official factor series from Part 1 and FinLit's own Indian price store; no licensed index or futures data used for computation |
| Backend | **14a:** `factor_betas` (entity, factor, window 250/750, beta, Newey-West SE, t, R², sign stability, as_of) for 35 sectors and the top 500 stocks; bulk job `impact-stats` in weekday NIGHT windows (the sector job owns mornings and weekend nights); look-ahead-safe through `known_series(as_of)`.<br>**14b:** `analog_triggers` (Brent ≥ +5% in a week, US10Y +25 bp in a week, rupee −2% in a month, broad dollar +2%), `analog_stats` (N, median, IQR, hit rate at t+1/t+5/t+20 against the Nifty 500; "N too small" below 8), `event_study_stats` (CAR windows, placebo dates, sign test) for USFDA alerts, peer guidance cuts and tariff announcements. Immutable snapshots |
| Frontend | None |
| Plan | Sector statistics Gold and Platinum; stock statistics Platinum after Part 16 |
| Guardrails | No causal language; sample period on every number |
| Proof of done | Synthetic series with known betas recovered; reproducible snapshots; measured memory weight in the jobs container below a set budget |
| Depends on | 1 |
| Size | L |
| Risks | Regime shifts; small samples; memory on the 2 GB box (compute incrementally) |

#### Part 15 — Impact engine v2: LLM classification, linking and gated reasoning (L)

| Field | Specification |
|---|---|
| Goal | Event typing instead of keyword tags, and evidenced sector and company cards for the stories that matter |
| User sees | A richer card: event type and magnitude, channel per sector, "companies with disclosed exposure" with cited facts, a confidence tier with its criteria, an evidence list, and the label "AI-assisted · reviewed" or "AI-assisted · not reviewed" |
| Data and licence | Parts 9, 13, 14 |
| Backend | Light job `world-classify` every 30 min via Message Batches with the Console's small model: event type, actors, geography, factor, magnitude, scheduled or not, novelty, India relevance. Entity linking limited to candidate IDs from Part 2. Importance gate: relevance ≥ threshold AND (factor move ≥ 1–2σ OR priority type OR names a listed company). Reasoning with the Console's default model over retrieved rules, statistics and exposure rows; only cited evidence IDs survive; numbers filled from SQL; sign checked against the rule; "insufficient evidence" fallback. Linter plus a small-model wording check. `impact_cards` audit table (engine version, model, prompt hash, evidence IDs, output, lint result, status, reviewer). Console review queue for top-tier events. Daily spend cap and kill switch on Redis counters |
| Frontend | Card v2 in the pane and on story pages |
| Plan | Free sees the sector part; company rows for Equity, Combined, Gold and Platinum; evidence detail for Gold and Platinum |
| Guardrails | Tiers by explicit criteria; AI labelled; human review for high-attention events; describe-only |
| Proof of done | On the gold set: event-type accuracy ≥ 0.85, entity-link precision ≥ 0.95, zero uncited claims in 200 sampled cards, zero linter escapes; spend within the cap for 7 days |
| Depends on | 10, 12, 13, 14 |
| Size | L |
| Risks | Cost creep, latency, reviewer load at peak events |

#### Part 16 — Compliance hardening and counsel gate (S)

| Field | Specification |
|---|---|
| Goal | Put counsel's written opinion into code and copy before company-level statistics and alerts reach paid members |
| User sees | An approved disclaimer variant on world pages (the fixed disclaimer kept verbatim, plus "not registered with SEBI as an IA or RA" and an AI-use line); a Code of Ethics and grievance page if counsel finds IT Rules Part III applies |
| Data and licence | Provider written confirmations filed in the register |
| Backend | Linter and templates updated to counsel's boundary; audit-log retention; feature flags for stock-level statistics and alert wording |
| Frontend | Disclaimer, grievance and ethics pages |
| Plan | All |
| Guardrails | Gates Platinum stock statistics (Parts 14 and 18), alert wording (Part 19) and any public metric |
| Proof of done | Opinion on file; flags flipped only after sign-off; tests that the gated content is absent while flags are off |
| Depends on | 0 (brief), 15 |
| Size | S |
| Risks | Counsel may narrow company-level content further; the plan stays useful at sector level regardless |

#### Part 17 — Sector heat from world events and the analog explorer (M)

| Field | Specification |
|---|---|
| Goal | See at a glance which Indian sectors today's world drivers touch, and what history shows |
| User sees | `/world/sectors`: a grid of sectors against active drivers (24 h / 7 d), with intensity from importance-weighted stories plus factor-move size, ordered by taxonomy rather than by expected gain. Clicking a cell filters the desk. Sector Pulse breadth state shown alongside. Analog explorer: pick a trigger and see a sector table with N, median, IQR, hit rate and period |
| Data and licence | Parts 10/15 and 14 |
| Backend | `/api/world/sector-heat`, `/api/world/analogs` with Redis caching |
| Frontend | Heat grid and analog table components |
| Plan | Gold and Platinum (matching Sector Pulse and Rotation) |
| Guardrails | Labelled "exposure map, not a forecast"; no "most impacted" or "best placed" columns |
| Proof of done | Snapshot tests; four views; live |
| Depends on | 10, 14 |
| Size | M |
| Risks | Users read intensity as direction; mitigated by copy and the mechanism legend |

#### Part 18 — Global links on stocks, sectors and funds (M)

| Field | Specification |
|---|---|
| Goal | A CN-style tab on every stock, plus sector and fund views, including indirect exposure |
| User sees | A stock-page "Global links" tab with:<br>• direct stories that name the company;<br>• indirect stories labelled with the link ("linked through crude-linked raw materials, FY26 annual report p. X");<br>• cited exposure facts;<br>• drivers the company is exposed to;<br>• Platinum statistics as history once Part 16 clears;<br>• an honest empty state: "No world story linked in the last 7 days".<br>A sector-page block. A fund page showing the share of holdings in sectors exposed to each active driver (from `mf_holdings` and `mf_industry`) |
| Data and licence | Parts 13–15 |
| Backend | `/api/stocks/{SYM}/global`, `/api/sectors/{slug}/global`, `/api/funds/{id}/global` with their own plan checks |
| Frontend | New tab in the company page, sector block, fund block |
| Plan | Equity, Combined, Gold and Platinum for stocks (Free sees the sector part); MF+ETF, Combined, Gold and Platinum for funds; Platinum statistics |
| Guardrails | Facts and mechanisms only; no "beneficiary"; never explains a price move |
| Proof of done | Tests for direct and indirect link labelling; four views; live on 10 well-known exposures such as Infosys, Asian Paints, ONGC, Muthoot and Sun Pharma |
| Depends on | 13, 15, 16 (a sector-only v1 can ship right after Part 10) |
| Size | M |
| Risks | Thin disclosure coverage; stale exposure values between annual reports |

#### Part 19 — Saved feeds, alerts and exposure digests (M)

| Field | Specification |
|---|---|
| Goal | TradingView-style saved feeds and Bloomberg NLRT-style alerts tied to holdings' exposure |
| User sees | A Save button and feed dropdown on the desk; feed management; an in-site inbox and a daily digest (email if FinLit's mail setup supports it, which the codebase notes do not record) saying, for example, "A high-importance story about Brent crude touches 2 holdings with crude-linked inputs"; quiet hours; one alert per story |
| Data and licence | Parts 6 and 18 |
| Backend | `world_saved_feeds` (member, name, filters jsonb), `world_alert_rules`, light job `world-alerts` every 10 min; plan limits from the placement table |
| Frontend | Feed switcher, manager, inbox |
| Plan | As in the placement table |
| Guardrails | Alert text describes and never prompts action; counsel-approved templates |
| Proof of done | Tests for dedup, plan limits and quiet hours; live with a test member |
| Depends on | 6, 18 |
| Size | M |
| Risks | Alert fatigue; delivery infrastructure unknown |

#### Part 20 — FinLit AI and MCP integration (M)

| Field | Specification |
|---|---|
| Goal | Grounded answers about any story, driver or exposure |
| User sees | "Ask about this story" with context preloaded; labelled AI summaries of official releases; an optional labelled AI paragraph in the Gold brief |
| Data and licence | Parts 6–18; summaries only of public-domain or reuse-permitted official text |
| Backend | New tools in `ask/tools.py` that call `/api/world/*` in-process as the member, so plan gates apply; MCP tools `get_world_news`, `get_story_impact`, `get_driver`, `get_company_global_links` in `mcp/tools.py`; routing note prefers FinLit tools over web search for world news; existing ADVICE post-filter, allowances and 30-minute cache |
| Frontend | Story-page entry point |
| Plan | Combined 60, Gold 100, Platinum 300 questions a month |
| Guardrails | "AI summary · not reviewed · sources"; extractive; never a rewrite of one media article |
| Proof of done | 40-question evaluation set graded the way FinLit AI's existing evaluation set is; zero advice escapes; cost per answer logged |
| Depends on | 6–18 |
| Size | M |
| Risks | Users treat answers as calls; mitigated by tools that return only described facts |

#### Part 21 — Terminal layout, Hindi and phone polish (M)

| Field | Specification |
|---|---|
| Goal | The dense multi-panel look the founder's references evoke, without breaking phones |
| User sees | **Desktop workspace:** feed, reading pane, markets strip, calendar rail, sector heat mini-panel and tone sparkline, with resizable panels, a density toggle, `?` shortcut help and dark mode as a first-class theme.<br>**Phone:** a World hub with bottom tabs (Desk, Markets, Calendar, Drivers, Brief).<br>**Hindi:** a toggle for FinLit-written text, plus machine-translated headlines labelled as such |
| Data and licence | Existing parts; translations only of FinLit text and short headlines |
| Backend | Translation table for driver and card templates |
| Frontend | Workspace layout using `check-ui` tokens |
| Plan | All plans see the layout; panels keep their own gates |
| Guardrails | No squeezed two-column grids on phones |
| Proof of done | Four views plus a low-end phone performance budget |
| Depends on | 6–18 |
| Size | M |
| Risks | Widget weight on phones; translation quality |

### Phased roadmap

| Phase | Parts | What ships | Why this order |
|---|---|---|---|
| 1. Minimum lovable Global Desk | 0–12 | Clustered, India-ranked world feed; official breaking strip; advice headlines hidden; rule-based "how this reaches India" card on every story; licence-clean world markets; calendar with India angle; 25-driver library; pre-open brief and evening wrap; quality harness | Licence-clean, free-tier, describe-only. It already beats kartavyabhushan by joining news to the impact guide, and beats News Flow on clustering, India context and advice hygiene |
| 2. Evidence engine | 13–18 | Cited company exposure; betas, analogs and event studies; gated LLM cards with confidence tiers; counsel gate; sector heat and analog explorer; Global links on stocks, sectors and funds | Needs the Phase 1 data and gold set; company-level content waits for counsel |
| 3. Personal, AI and terminal | 19–21 | Saved feeds, exposure alerts and digests; FinLit AI and MCP tools; multi-panel terminal and Hindi | Builds on everything; highest engagement value once the content is trustworthy |
| Later extensions | — | GIFT Nifty (if licensed); India's trade with the world on TradeStat/WTO; supply-chain edges from annual-report related-party notes; related-story semantic search (needs pgvector and likely a t3.medium); PMI history and consensus (if licensed); CFTC positioning; freight (if licensed) | Each depends on a purchase or an infrastructure decision |

### Features the impact engine unlocks

| Feature | What the member gets | Parts |
|---|---|---|
| Impact card on every story | Driver, channel, sectors, companies with disclosed exposure, caveats, evidence | 10, 15 |
| Story clusters with coverage count and timeline | One story per event, "first reported", outlet list, updates over time | 4, 6 |
| Breaking official wire | Fed, RBI, SEBI, USTR, OFAC items within minutes | 3, 6 |
| Advice-headline neutralising | Tip-style and brokerage-call headlines hidden and counted | 0, 4 |
| Sector heat from world events | Which sectors today's drivers touch | 17 |
| "Global links" tab on each stock | Direct and indirect world stories, cited exposure, drivers | 18 |
| Fund exposure to world drivers | Share of a fund's holdings in exposed sectors | 18 |
| Morning India pre-open brief and evening wrap | Overnight world, top stories with India lines, today's calendar | 11 |
| Watchlist and portfolio exposure alerts | Alerts when a driver touches holdings' disclosed exposure | 19 |
| Historical analogs | "Last N times Brent rose 5% in a week" with N, median, range, hit rate | 14, 17 |
| Event explainers library | 25 evergreen drivers with dated episodes | 9 |
| Calendar with India angle and chart markers | FOMC, RBI MPC, US CPI, peer results plotted on Indian charts | 8 |
| Indian ADR tracker | INFY, WIT, HDB, IBN, RDY with NSE comparison | 7 |
| Coverage and tone trends | GDELT volume and tone per driver | 5 |
| Price reaction around the story | Sector and stock moves around the story time, as history | 6, 14 |
| Honest "no link found" | No invented causes | 10, 18 |
| Ask about this story | Grounded FinLit AI answers | 20 |
| Saved feeds and the terminal desk | News Flow-style feeds and a multi-panel desktop | 19, 21 |

### Decisions and purchases only the founder can make

| # | Decision | Recommended option | Cost (from the research) | Why | Unblocks |
|---|---|---|---|---|---|
| D1 | Market-data display licence | Buy **Twelve Data Venture**, annual billing, after written confirmation that public subscription display in India is covered for US ETFs, ADRs and global ETFs; use TradingView widgets for index visuals | $124/mo annual ($149 monthly); EODHD Enterprise and Massive Business are $2,499/mo | Cheapest published plan with "External display data access" | 1, 7, 11 |
| D2 | News API | Buy **NewsAPI.ai 10K** after written confirmation of headline, link and snippet display; GNews Essential as fallback | $150/mo (20K: $220); GNews €49.99/mo | Clustering, 150k outlets, 50+ languages; GNews states commercial use | 4, 6 |
| D3 | GIFT Nifty | Request an NSE IX delayed-data quote; do not scrape NSE IX for public pages; launch the brief without it | NSE IX tariff not published; NSE's comparable delayed snapshot is ₹1,20,000/yr per medium | The strongest pre-open cue, but sold by NSE Data & Analytics | 11 |
| D4 | Legal review | Commission Indian securities and media counsel: RA boundary for company-level content in paid plans, publishing accuracy metrics, IT Rules Part III status, the display pattern and provider terms | Fee not researched | Disclaimers did not protect the Sathe content; partner rules (Reg 16A) depend on it | 16 (and 14, 18, 19) |
| D5 | Plan placement | Approve the placement table above | Revenue effect not modelled | Free channel content is low-risk and good for search; depth sells Gold and Platinum | 6–21 |
| D6 | Disclaimer variant | Keep the fixed disclaimer verbatim; add "not SEBI-registered" and an AI-use line on world pages | None | The fixed disclaimer speaks of a company's financial health, which does not fit world news | 0, 16 |
| D7 | RA registration | Do not register now; stay describe-only | — | Registration is only needed for company-level directional calls, which the plan avoids | — |
| D8 | Publisher permissions | Email ET, Mint, BusinessLine, BBC, FT, SCMP and Al Jazeera for headline-and-link permission | None | Turns a grey zone into written permission | 4 |
| D9 | PMI, consensus, freight, crypto | Do not buy in Phases 1–2; PMI as headline with link; Fed odds via the Atlanta Fed | ICE Brent display $3,000; Drewry API about $12,350/yr (date unclear); CoinGecko $35/mo | Low India value per rupee compared with the core | Extensions |
| D10 | India 10Y G-sec feed | Ask FBIL/CCIL about terms; keep the dash meanwhile | Unknown | No free feed exists; terms not found | 7 |
| D11 | Server size | Stay on t3.small through Phase 2 (no embeddings); revisit t3.medium only for semantic search | Not researched | Memory is the recurring fault; the plan avoids new resident models | Extensions |

The recommended recurring spend is Twelve Data Venture ($124–149), NewsAPI.ai ($150–220) and Claude usage (about $100–180, estimated from the token pricing above). That totals **about $375–550 a month**, plus one-off counsel fees.

## Conclusion

The founder asked for something "20 times" better than Bloomberg. Honestly, FinLit will not beat Bloomberg or TradingView on speed, breadth or licensed wire text, and should not spend its budget trying. It can beat both on the one thing neither does for Indian investors: showing, with citations and honest sample sizes, how a story in Washington, Riyadh or Beijing travels through crude, the rupee, flows, tariffs or supply chains to a named Indian sector and a company's own disclosed exposure. Here the law and the product point the same way. The wording that keeps FinLit clear of SEBI's research-analyst net (mechanisms, exposure facts and history, never direction) is also the wording that earns trust after Bloomberg's corrections and Apple's paused summaries.

The quickest win is not new code. It is fixing the licence status of the public tracker and the MCX display, and porting the already-tested GDELT and SEC branches, before building anything that makes those exposures larger. After that, the moat is editorial and data work: the driver rule base, the cited exposure table and an evaluation gold set. No competitor can copy those by buying a feed, and they compound with every story FinLit tags.
