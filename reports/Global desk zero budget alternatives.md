# Free sources build the entire Global Desk

**The answer: FinLit can build all 22 parts of the Global Desk, plus five supporting parts, for zero cash. Every feature of the paid design survives, and the free version comes out ahead in eighteen places.**

**What it replaces.** The paid design cost roughly $375–550 a month and bought three things. Each has a free replacement:

| Paid purchase | Free replacement |
|---|---|
| Twelve Data Venture (market prices) | Yahoo's chart endpoint, which the invite-only Trading Lab already polls; official central-bank and statistics series; TradingView's free widgets |
| NewsAPI.ai (news) | GDELT's 15-minute bulk files, machine-translated from 65 languages; Indian and global publisher feeds; official wires |
| Most Claude spend (AI) | A four-layer cascade with at least five-fold quota headroom: rules, then small open models on the existing server, then free quotas from Groq, Gemini, Cloudflare Workers AI, SambaNova and OpenRouter behind an automatic fallback router, then a facts-only card |

**The figures the paid design left out are also free.** Each comes from a public source, with a FinLit-computed fallback:

| Figure | Free public source |
|---|---|
| GIFT Nifty | NSE IX's own market-watch JSON; the code already sits on an unmerged Lab branch |
| Brent futures | The same Yahoo endpoint |
| Consensus forecasts | Nasdaq's public economic-calendar JSON |
| PMI headlines | Release pages, fetched on release day |
| Freight | IMF PortWatch's open chokepoint service, plus Drewry and SCFI |
| Fed rate odds | The Atlanta Fed's downloadable Market Probability Tracker |

**Compute stays free.** The existing t3.small keeps serving pages once it leaves AWS's default "Unlimited" credit mode, which bills for surplus CPU. The public GitHub repository supplies free 4-vCPU, 16 GB runners at no charge for the nightly statistics.

**The real cost is fragility.** Several sources are unofficial endpoints or free tiers that change without notice:

- FRED stopped answering FinLit's cloud server on 28 Nov 2026.
- GitHub Models and Cerebras's permanent free tier disappeared in 2026.
- Google stopped publishing its Gemini free-tier quotas.

So every figure gets at least two sources, a health check and a computed fallback.

**Credits are optional.** AWS Activate's $1,000 (usable for Claude on Bedrock), Cloudflare's $10,000, Microsoft's $1,000 plus $4,000, and Madhya Pradesh's startup benefits (unlocked by DPIIT recognition) pay for polish. Nothing depends on them.

## Every paid line has a free source and a fallback

Each item is judged against what the paid design delivered:

- **Better:** the reader gets more.
- **Equal:** the reader would not notice the difference.
- **Weaker but workable:** a small, visible difference.

Every item also records four things:

- what FinLit uses;
- how FinLit fetches it: an official API, a public JSON endpoint behind a public page, an RSS or Atom feed, a bulk file, or a page fetched through the existing Cloudflare relay;
- how often it is refreshed;
- its limits, and the fallbacks behind it.

### Engineering rules for every source

The same rules apply across all sources. Most are carried over from the codebase.

- **Identify the bot.** Each fetcher sends a named FinLit User-Agent and uses ETag and If-Modified-Since.
- **Poll politely.** Fetchers poll at a modest rate and cache in Redis.
- **Never bypass a bot wall.** The codebase already forbids this ([GLOBAL-MARKETS.md](../finlit-platform/docs/GLOBAL-MARKETS.md)), and it is practical: sources behind bot walls break without warning and get the server's address banned.
- **Use the relay for blocked hosts.** Hosts that refuse AWS addresses go through the Cloudflare Worker relay. It already forwards nseindia.com, BSE and AMFI pages behind a host allowlist and a shared key, and stores nothing ([worker.js](../finlit-platform/deploy/amfi-relay/worker.js)).
- **Show items the same way.** Every news item shows the headline, FinLit's own one-line summary, a link to the source and the source's name. Stories from many outlets are clustered into one.

FinLit's own text keeps the site's house style: describe, never advise ([CLAUDE.md](../finlit-platform/CLAUDE.md)).

### What the reader sees differently

Only five things on the page differ from the paid design, and three of them add something the paid design never had:

1. Media items carry FinLit's own one-line summary instead of a publisher snippet or thumbnail.
2. The prose on the top 50 impact cards comes from open models. When free quotas run out, a facts-only card replaces it.
3. PMI history starts on launch day and is backfilled where release archives allow. Sub-indices are partial.
4. India's calendar forecasts come from surveys, because the free consensus feed is US-heavy.
5. Fed odds refresh daily rather than live.

### Summary of items

| # | Item (earlier cost) | Free source and method | Refresh | Verdict |
|---|---|---|---|---|
| 1 | World market prices: Twelve Data Venture, $124–149 a month ([Twelve Data business](https://twelvedata.com/pricing-business)) | Yahoo chart JSON (the Lab's method), official series (Treasury, Fed, EIA, ECB, World Bank), TradingView widgets for on-page display | 5 min in market hours; official series daily | Better on coverage; reliability handled by fallbacks |
| 2 | News: NewsAPI.ai, $150–220 a month ([NewsAPI.ai plans](https://newsapi.ai/plans)) | GDELT bulk files, Indian and global publisher RSS, Google News RSS topics, Currents Free, official wires | 5–15 min | Better |
| 3 | AI: Claude, about $100–180 a month ([Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)) | Rules, small open models, free LLM quotas via a router, facts-only floor; Bedrock credits for the top tier | Continuous | Equal on bulk work; weaker but workable on top-card prose |
| 4 | GIFT Nifty (not in the paid design) | NSE IX market-watch JSON and daily bhavcopy | 1–2 min in sessions | Better than the paid design |
| 5 | Brent futures (ICE display, $3,000; not bought) | Yahoo Brent futures, EIA daily spot, MCX crude via Dhan | 5 min; daily | Equal |
| 6 | Consensus forecasts (not in the paid design) | Nasdaq economic-calendar JSON, official nowcasts and surveys, TradingView calendar widget | Daily, plus release windows | Equal for the US; weaker but workable for India |
| 7 | PMI (not in the paid design) | Release pages and calendar actuals on release day; own history from launch; India activity pulse | Monthly per series | Equal on headlines; weaker but workable on sub-indices |
| 8 | Freight (not in the paid design) | IMF PortWatch chokepoint service, Drewry WCI, SCFI, GDELT shipping coverage | Weekly; 15 min for coverage | Better |
| 9 | Fed rate odds (not in the paid design) | Atlanta Fed Market Probability Tracker download, FOMC dots, FinLit Treasury-bill path | Daily | Equal for a daily desk |
| 10 | Server upgrade to t3.medium | t3.small in standard credit mode; batch work on GitHub Actions, Kaggle and, optionally, Oracle | — | Better |
| 11 | Semantic search (pgvector plus a bigger server) | pg_trgm and full-text search in the existing database; cluster-lead vectors in Neon Free | — | Equal |

### Market prices: Yahoo, official series and widgets replace Twelve Data

**How it works today.** The Trading Lab already gets near-live world cues from about 30 Yahoo chart symbols, Dhan quotes and official Fed, Treasury and EIA series ([lab/global_cues.py](../finlit-platform/backend/finlit/lab/global_cues.py)). Yahoo's chart endpoint answered from a cloud address on 6 Dec 2026, for example `query1.finance.yahoo.com/v8/finance/chart/INDA` ([Yahoo chart API](https://query1.finance.yahoo.com/v8/finance/chart/INDA?range=5d&interval=1d)). The public tracker uses a weaker mix: FRED copies plus free Twelve Data and EODHD keys, cached for an hour ([global_markets.py](../finlit-platform/backend/finlit/global_markets.py)).

**The plan.** Merge both into one world data store fed by one method. Yahoo supplies indices, futures, ETFs and ADRs. Primary official publishers supply rates, FX, energy and metals. TradingView widgets show live prices on the page.

**What widgets can and cannot do.** Widgets load in the visitor's browser, so they cost the server nothing. They also cannot be read by FinLit's code. Their market list has no NSE, NSE IX, MCX, CME or ICE, so those figures come from FinLit's own fetchers ([TradingView Asia/Pacific markets](https://www.tradingview.com/widget-docs/markets/asia-pacific.md); [North America](https://www.tradingview.com/widget-docs/markets/north-america.md)).

| Item 1 | World market prices (replaces Twelve Data Venture) |
|---|---|
| What FinLit uses | **Yahoo chart symbols:**<br>• indices: S&P 500, Nasdaq, Dow, Nikkei, FTSE, Hang Seng, Euro Stoxx;<br>• futures: Brent, WTI, gold, silver, copper;<br>• US ETFs: SPY, QQQ, EWJ, EWT, EWY, FXI, EEM, XLE, SOXX;<br>• India ETFs: INDA, EPI, SMIN;<br>• Indian ADRs: INFY, WIT, HDB, IBN, RDY.<br>**Official series:**<br>• the Treasury daily par yield curve ([Treasury CSV](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_yield_curve&field_tdr_date_value=2026&page&_format=csv));<br>• Fed H.10, H.15 and the broad dollar index ([FRED DTWEXBGS](https://fred.stlouisfed.org/series/DTWEXBGS));<br>• EIA spot prices;<br>• the ECB data API (EUR/USD 1.0801 on 4 Dec) ([ECB API](https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?lastNObservations=3&format=csvdata));<br>• Bank of England, and the Bank of Japan's new API ([BoJ API notice](https://www.boj.or.jp/en/statistics/outline/notice_2026/not260218a.htm));<br>• the World Bank Pink Sheet ([World Bank commodity markets](https://www.worldbank.org/en/research/commodity-markets));<br>• CFTC positioning ([CFTC API](https://publicreporting.cftc.gov/resource/6dca-aqww.json?$limit=1)).<br>**TradingView widgets** for live display: real-time FX, crypto and CFD indices and commodities; delayed US stocks via Cboe One; Sensex and Hang Seng at end of day ([TradingView worldwide](https://www.tradingview.com/widget-docs/markets/worldwide.md)) |
| How FinLit fetches it | **Yahoo:** chart JSON per symbol through `netguard.PinnedTransport`, as the Lab does.<br>**Official sources:** CSV and JSON files.<br>**Widgets:** embedded `<script>` or web-component tags, one per tile |
| How often | **Yahoo:** every 5 minutes during each market's hours for about 15 headline symbols, every 15 minutes for the rest. That is under 10 requests a minute at the busiest hour.<br>**Official series:** after each daily release.<br>**End-of-day snapshot:** into `world_quotes_daily` after each close |
| Limits | **Yahoo:** an undocumented endpoint with no service level and no published rate limit. It can change shape or refuse cloud addresses without notice; FRED did exactly that to FinLit on 28 Nov ([TRADING-LAB.md](../finlit-platform/docs/TRADING-LAB.md)).<br>**Widgets:** their numbers cannot be read, stored or exported ([widget data FAQ](https://www.tradingview.com/widget-docs/faq/data.md)), and they need JavaScript |
| Fallbacks | **FRED's keyless daily CSV** (`fredgraph.csv`) through the relay. It covers SP500, NASDAQCOM, DJIA, NIKKEI225 and 10 years of daily S&P history ([FRED SP500](https://fred.stlouisfed.org/series/SP500)).<br>**The free Twelve Data and EODHD keys** the tracker already uses.<br>**IEX's delayed TOPS feed,** free for both access and non-display ([IEX fee schedule](https://www.iex.io/resources/trading/fee-schedule)), and IEX HIST, free "on a T+1 basis" ([IEX market data](https://iextrading.com/trading/market-data/)).<br>**An Alpha Vantage free key** (25 requests a day) for emergencies ([Alpha Vantage support](https://www.alphavantage.co/support/)) |
| Verdict | **Better on coverage.** Venture covered EOD global equities and real-time US stocks ([Twelve Data business](https://twelvedata.com/pricing-business)). Yahoo adds index levels, futures and intraday history, and widgets add real-time FX and crypto.<br>**Weaker but workable on reliability:** handled by four fallback sources and a health check per symbol |
| On the page | Each tile shows the source name, "delayed" or "end of day", and an as-of time.<br>A "Live" strip of TradingView widgets sits above the tiles for real-time FX, crypto and CFD indices.<br>A tile whose sources all fail shows its last value greyed, with its age |

Brent shows the pattern in one row. The paid design never bought ICE Brent; it used EIA's daily spot and MCX crude. The free design adds intraday futures.

| Item 5 | Brent crude |
|---|---|
| What FinLit uses | **Brent front-month futures** from the Yahoo chart endpoint, for intraday.<br>**EIA's daily Brent spot** as the official close and the input to statistics. The EIA daily XLS `RBRTEd.xls` downloaded on 6 Dec ([EIA Brent XLS](https://www.eia.gov/dnav/pet/hist_xls/RBRTEd.xls)).<br>**MCX crude via Dhan,** as the site already shows.<br>**A TradingView Brent CFD widget** for live display |
| How FinLit fetches it | **Futures:** chart JSON.<br>**EIA:** the XLS or the EIA API.<br>**MCX:** Dhan quotes, as today |
| How often | **Futures:** every 5 minutes while ICE trades.<br>**EIA:** daily.<br>**MCX:** unchanged |
| Limits | Yahoo futures are delayed and unofficial. Front-month rolls create jumps in futures history, so statistics use EIA spot. EIA publishes after the day ends |
| Fallbacks | FRED's DCOILBRENTEU through the relay ([FRED DCOILBRENTEU](https://fred.stlouisfed.org/series/DCOILBRENTEU)); World Bank monthly prices |
| Verdict | **Equal** to an ICE display for a retail desk; better than the paid design, which had no intraday Brent |
| On the page | Brent tile showing "Brent futures [price] (+x%) · delayed · [time]". Beneath it: "EIA spot close [date]" and "MCX crude [price]" |

### News: GDELT, publisher feeds and official wires replace NewsAPI.ai

**GDELT's bulk files are a much bigger source than its throttled API.** The earlier plan treated GDELT as a tone layer only, because its DOC API throttles. The 15-minute bulk files are a different product:

- **Size of one slice.** One English Global Knowledge Graph (GKG) slice at 19:15 UTC on 6 Dec 2026 was 2.1 MB zipped. It held 504 articles, every one with a page title; 74 were located in India and 103 carried an economic theme ([GDELT GKG file](http://data.gdeltproject.org/gdeltv2/20261206191500.gkg.csv.zip)).
- **Daily volume.** That is roughly 50,000 English articles a day before filtering, and the slice came from a Sunday.
- **Other languages.** The translingual slice adds 6.4 MB zipped per 15 minutes, machine-translated from 65 languages ([GDELT translation manifest](https://data.gdeltproject.org/gdeltv2/lastupdate-translation.txt)).

**Indian business press comes in directly.** ET Markets, Mint, The Hindu and BusinessLine feeds all answered on 6 Dec:

- ET Markets returned 50 items, newest 14:19 IST ([ET RSS](https://economictimes.indiatimes.com/rss.cms)).
- Mint markets returned 35 ([Mint RSS](https://www.livemint.com/rss)).
- The Hindu's economy feed and BusinessLine's markets feed returned 60 each ([BusinessLine RSS](https://www.thehindubusinessline.com/rssfeeds/)).

The Lab's `market-mood` job already reads Google News RSS for 8 topics every 30 minutes ([lab/mood.py](../finlit-platform/backend/finlit/lab/mood.py)). That pattern becomes a discovery lane for outlets with no feed of their own.

| Item 2 | News coverage (replaces NewsAPI.ai) |
|---|---|
| What FinLit uses | **Primary:** GDELT 2.0 English and translingual GKG, filtered by:<br>• economic themes (ECON_, EPU_, WB_, SANCTIONS, ENV_OIL, from GDELT's 59,315-theme lookup ([GKG themes](https://data.gdeltproject.org/api/v2/guides/LOOKUP-GKGTHEMES.TXT)));<br>• India and watch-list locations;<br>• a 300–800-domain allow-list.<br>**Indian publisher RSS:** ET, Mint, The Hindu, BusinessLine, Hindustan Times, NDTV Profit via FeedBurner (20 items).<br>**Global publisher RSS:** BBC, FT, SCMP, Al Jazeera, Bloomberg.<br>**Google News RSS** topic queries.<br>**Currents Free** ([Currents pricing](https://currentsapi.services/en/product/price)).<br>**Official wires** (Part 3) as cluster anchors |
| How FinLit fetches it | **GDELT:** read `lastupdate.txt` and `lastupdate-translation.txt` ([GDELT manifest](https://data.gdeltproject.org/gdeltv2/lastupdate.txt)), download the GKG zips, stream-parse them, keep the filtered rows (URL, page title, domain, themes, locations, organisations, tone), then delete the zip.<br>**Feeds:** fetched with ETag.<br>**Currents:** REST |
| How often | **GDELT:** every 15 minutes.<br>**Publisher RSS:** every 5–10 minutes.<br>**Google News:** every 30 minutes.<br>**Currents:** every 6 minutes (240 of its 250 daily requests). |
| Limits | **GDELT** gives titles and metadata, not article text. Its DOC API returned 429 to five of seven calls on 6 Dec and asks for one request per 5 seconds ([GDELT DOC API](https://api.gdeltproject.org/api/v2/doc/doc?query=%22red%20sea%22%20shipping&mode=timelinevol&timespan=7d&format=json)). The bulk manifest was empty earlier that day. Content farms such as aol.co.uk appear in the raw stream. Downloads total about 820 MB a day zipped.<br>**Feeds that failed:** Moneycontrol's RSS index returned 410, Business Standard 403, Financial Express 404. The Hindu's first items had empty dates. Reuters has had no public RSS since 2020.<br>**Currents** returns 20 results per request with 30 days of history |
| Fallbacks | **Newscatcher Free:** 10,000 credits every 30 days ([Newscatcher pricing](https://www.newscatcherapi.com/pricing)).<br>**NewsData.io free:** 200 credits a day, with a 12-hour delay ([NewsData.io pricing](https://newsdata.io/pricing)).<br>**Marketaux and TheNewsAPI free:** 25 requests a day of 3 articles each.<br>**GDELT's DOC API** for enrichment.<br>**Wikipedia "Current events"** as a daily human-curated seed ([Wikipedia API](https://en.wikipedia.org/w/api.php?action=parse&page=Portal:Current_events/2026_December_5&prop=wikitext&format=json&formatversion=2)). |
| Verdict | **Better.** More languages (65 translated against NewsAPI.ai's 50-plus), Indian business press directly, and official anchors. FinLit builds its own clustering, which it controls |
| On the page | **Feed row:** "10:01 IST · [Brent] [ONGC] · [headline] · 6 outlets".<br>**Reading pane:** FinLit's one-line summary on top, then each outlet's headline as a link with the outlet's name and time, then the story timeline |

The display pattern is a product choice, not a gap: headline, own summary, link and source name. It keeps pages light, avoids storing article bodies, and suits clustering, where one story carries six outlets.

### AI: the Claude bill becomes a four-layer cascade

The full arithmetic is in the architecture section. The verdict rests on a consistent research finding: fine-tuned small models match or beat zero-shot LLMs on financial entity extraction and classification.

- FinBERT2's fine-tuned models beat "leading LLMs by 9.7%-12.3% on average" across five financial classification tasks ([FinBERT2](https://arxiv.org/pdf/2506.06335)).
- On FiNER-ORD, fine-tuned models outperformed zero-shot GPT-4o across entity categories ([FiNER-ORD](https://arxiv.org/pdf/2302.11157)).
- In a 2025 study, LLaMA 3.1 "often over-tags words that merely imply a named entity" ([Lu et al. 2025](https://arxiv.org/pdf/2501.02237)).

Free models are genuinely weaker at one thing: long-form causal reasoning. The design neutralises this. The causal chain comes from FinLit's own rules, exposure rows and statistics, and the model only writes prose around that fixed skeleton.

| Item 3 | AI classification, linking and card writing (replaces Claude) |
|---|---|
| What FinLit uses | **Layer 1:** deterministic rules and the entity dictionary.<br>**Layer 2:** small open models on the server: spaCy, GLiNER small v2.1, fastText language ID, MinHash, a bge-small classifier, and the existing sentiment model.<br>**Layer 3:** free LLM quotas behind the Part 23 router. Groq goes first for cards; Gemini Flash-Lite goes first for batched classification.<br>**Layer 4:** a facts-only card when every quota is spent |
| How FinLit fetches it | Local inference inside the jobs container; HTTPS calls to providers through the router |
| How often | Classification every 10–30 minutes in batches; cards when a story passes the importance gate |
| Limits | **Free tiers moved repeatedly in 2026:**<br>• GitHub Models was "fully retired" on 30 July ([GitHub Docs](https://docs.github.com/en/github-models/use-github-models/prototyping-with-ai-models));<br>• Cerebras now needs a card for a one-time $5 credit ([Cerebras](https://inference-docs.cerebras.ai/support/rate-limits));<br>• Google "removed the free-tier RPM/RPD tables" ([aiplug.work](https://aiplug.work/en/blog/gemini-free-tier-limits));<br>• OpenRouter calls free models "usually not suitable for production use" ([OpenRouter FAQ](https://openrouter.ai/docs/faq)).<br>**Gemini quotas are per project.** Company briefs and earnings calls already use Gemini, so the desk shares their quota ([company_brief/service.py](../finlit-platform/backend/finlit/company_brief/service.py)).<br>**Gemini's free tier uses inputs to improve Google's products** ([Gemini pricing](https://aistudio.google.com/docs/pricing)). It therefore receives only public text, never member questions or portfolios |
| Fallbacks | **Cloudflare Workers AI:** Gemma 4 26B, Llama 3.3 70B, Qwen3-30B.<br>**SambaNova:** 20 requests a day.<br>**OpenRouter free models:** 50 a day.<br>**Claude on Amazon Bedrock,** paid by AWS Activate credits, for top-tier cards and one-off verification |
| Verdict | **Equal** for classification, linking and clustering. **Weaker but workable** for the prose on the top 50 cards, and equal for as long as Bedrock credits last |
| On the page | The card reads "AI-assisted · not reviewed", as planned. When quotas run out, it reads "Summary unavailable right now; the facts below are complete" above the drivers, channels, exposure facts and statistics |

### GIFT Nifty, consensus, PMI, freight and rate odds all have free public sources

The paid design launched without five figures: GIFT Nifty, consensus, PMI, freight and rate odds. The free design brings all five in, each from a public source with a computed fallback behind it.

| Item 4 | GIFT Nifty |
|---|---|
| What FinLit uses | NSE IX's own JSON behind its market-watch page, plus its daily futures bhavcopy |
| How FinLit fetches it | **Live price:** `nseix.com/api/derivatives-watch?…type=live`.<br>**Open or closed:** `/api/derivatives-market-status`.<br>**Daily settlement:** the "Bhavcopy Futures" CSV listed under `/api/daily-reports` ([NSE IX daily reports](https://www.nseix.com/api/daily-reports)). On 4 Dec, its `FUTIDXNIFTY29-DEC-2026` row showed previous settlement 25,770, settlement 25,835.5 and 43,333 contracts ([NSE IX bhavcopy](https://www.nseix.com/api/content/daily_report/G_T_Bhavcopy_FO_041226.CSV)).<br>**Network access:** nseix.com answered scripted requests from a cloud address on 6 Dec, unlike nseindia.com.<br>**Existing code:** the unmerged `lab-global-nonus` branch already implements this for Global cues ([current codebase notes](../research_notes/Global%20news%20and%20markets%20intelligence/current_codebase.md)) |
| How often | Every 1–2 minutes while NSE IX is open; the bhavcopy once after the close |
| Limits | The JSON is undocumented and can change shape. NSE IX could start refusing AWS addresses as nseindia.com does |
| Fallbacks | **Network:** add nseix.com to the relay allowlist, or use an Oracle Always Free VM as a second egress.<br>**Computed proxy:** an "Overnight India proxy," built from Yahoo moves in INDA, EPI, SMIN and the five ADRs, weighted by their Nifty sector shares and corrected for the rupee.<br>**Display:** a TradingView strip of the same ETFs and ADRs |
| Verdict | **Better than the paid design,** which launched the brief without GIFT Nifty. **Equal** to the press briefs |
| On the page | **Pre-open brief:** "GIFT Nifty (NSE IX) [level] · [change] vs Nifty's last close · as of 08:05 IST".<br>**Stale-data rule:** if the feed is more than 15 minutes old, the tile flips to "Overnight India proxies" and lists each instrument's move. No "set to open higher" wording |

| Item 6 | Consensus forecasts in the calendar |
|---|---|
| What FinLit uses | **Nasdaq:** its public economic-calendar JSON, which returned "Actual", "Consensus" and "Previous" columns on 6 Dec ([Nasdaq economic events](https://api.nasdaq.com/api/calendar/economicevents?date=2026-12-07)).<br>**Nowcasts and surveys:**<br>• the Cleveland Fed's daily inflation nowcasts for CPI and PCE ([Cleveland Fed nowcasting](https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting));<br>• the NY Fed Staff Nowcast ([NY Fed nowcast](https://www.newyorkfed.org/research/policy/nowcast));<br>• the Philadelphia Fed survey ([Philadelphia Fed SPF](https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/survey-of-professional-forecasters));<br>• the Fed's projections;<br>• the RBI's bi-monthly Survey of Professional Forecasters, which gave 2026-27 GDP of 6.6% in a 2026 round ([RBI SPF](https://www.rbi.org.in/scripts/PublicationsView.aspx?id=24072)).<br>**On-page display:** the TradingView Economic Calendar widget. Copying its embed code needs a free TradingView sign-in ([TradingView calendar widget](https://www.tradingview.com/widget-docs/widgets/calendars/economic-calendar.md)) |
| How FinLit fetches it | **Nasdaq:** a daily pull of the next 14 days, then polling every 5 minutes in the 30 minutes after each scheduled release to fill actuals.<br>**Nowcasts:** page and file fetches, daily |
| How often | Daily, plus release windows |
| Limits | The Nasdaq endpoint is undocumented and may change. Its coverage of India and smaller economies was not measured. Some events carry no consensus. Trading Economics' guest access is gone (HTTP 410) ([Trading Economics API](https://api.tradingeconomics.com/calendar?c=guest:guest&f=json)). Investing.com's calendar returned 403 to scripts |
| Fallbacks | Nowcasts and surveys fill the forecast cell. Where nothing exists, FinLit shows "surprise versus prior" |
| Verdict | **Equal** for the US and major economies. **Weaker but workable** for India, where forecasts are survey-based. **Better** than the paid design, which had no forecast column |
| On the page | **Row layout:** "[time] IST · US · CPI (Nov) · Actual · Consensus · Prior · Nowcast · India angle".<br>**Indian rows:** "Survey: RBI SPF median" in the forecast cell.<br>**Second tab:** holds the TradingView calendar |

| Item 7 | PMI |
|---|---|
| What FinLit uses | **Headline PMIs:** ISM manufacturing and services ([ISM report page](https://www.ismworld.org/supply-management-news-and-reports/reports/ism-pmi-reports/services/november/)) and S&P Global's flash and final PMIs, including HSBC India ([S&P Global PMI](https://prod.azure.ihsmarkit.com/marketintelligence/en/mi/products/pmi.html)). They come from the release pages and from the Nasdaq calendar's "Actual" column.<br>**India activity pulse** computed beside them, from:<br>• GST collections ([GST statistics](https://www.gst.gov.in/download/gststatistics));<br>• IIP via the MoSPI API ([MoSPI API](https://api.mospi.gov.in/));<br>• power demand from Grid-India ([Grid-India](https://grid-india.in/));<br>• auto retail from FADA ([FADA](https://www.fada.in/)) |
| How FinLit fetches it | The calendar triggers a fetch on each release day. FinLit parses the headline number and stores it, so a monthly history builds from launch. It backfills earlier months by walking archived monthly report pages where they are still online; ISM's URLs follow a month pattern, which is untested for backfill |
| How often | Monthly per series, on its scheduled release day |
| Limits | Sub-indices (new orders, prices) are only partly in press releases. Release-page layouts change, so parsers need fixtures. Grid-India timed out from a US address and may need an Indian egress |
| Fallbacks | Nasdaq calendar actuals; OECD activity series; the India activity pulse alone |
| Verdict | **Equal** on headlines. **Weaker but workable** on sub-indices and early history. **Better** for India, because the pulse uses hard data |
| On the page | A "Surveys" tile with each PMI headline, its change and a 12-month sparkline once history accrues. Beside it, the "India activity pulse" chart labelled "Computed by FinLit from GSTN, MoSPI, Grid-India and FADA" |

| Item 8 | Freight |
|---|---|
| What FinLit uses | **IMF PortWatch daily chokepoint transits.** On 29 Nov these were Suez 41, Bab el-Mandeb 23, Strait of Hormuz 3, Malacca 204, Cape of Good Hope 66, Panama 28 and Gibraltar 132 ([PortWatch query](https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Chokepoints_Data/FeatureServer/0/query?where=1%3D1&outFields=date,portname,n_total,capacity&orderByFields=date%20DESC&resultRecordCount=8&f=json)).<br>**Drewry's World Container Index,** weekly: "rose 7% to $4,308 per 40ft container" on 3 Dec ([Drewry WCI](https://www.drewry.co.uk/supply-chain-advisors/supply-chain-expertise/world-container-index-assessed-by-drewry)).<br>**The Shanghai Containerized Freight Index (SCFI),** weekly ([SSE SCFI](https://en.sse.net.cn/indices/scfinew.jsp)).<br>**GDELT's coverage volume** for Red Sea, Hormuz and Suez shipping |
| How FinLit fetches it | **PortWatch:** an ArcGIS REST query with no key. Fields include container, dry-bulk and tanker counts and capacity.<br>**Drewry:** its page, behind a free login session.<br>**SCFI:** the page loads its values by script, so FinLit calls the same JSON request the page makes.<br>**GDELT:** counts from the bulk files |
| How often | **PortWatch:** weekly (HDX lists a 7-day update; coverage runs from 2019 to 29 Nov 2026) ([HDX PortWatch](https://data.humdata.org/dataset/daily-chokepoint-transit-calls-and-shipment-volume-estimates)).<br>**Drewry and SCFI:** weekly.<br>**GDELT:** every 15 minutes |
| Limits | PortWatch lags about a week. The 3 Hormuz transits on 29 Nov were not interpreted and should be checked against IMF notes. Freightos' FBX page showed a bot check, so it is not used. The SCFI JSON call is still to be identified |
| Fallbacks | GDELT coverage index; Drewry alone |
| Verdict | **Better.** The paid design had no freight data. A Drewry feed alone would have cost thousands of dollars a year |
| On the page | A "Shipping lanes" tile with daily transit bars for Hormuz, Bab el-Mandeb, Suez and Malacca against their 2025 averages; "Drewry WCI $4,308 / 40ft, +7% w/w"; "SCFI [value]"; and a sparkline "Coverage of Red Sea shipping, x× its 30-day average" |

| Item 9 | Fed rate odds |
|---|---|
| What FinLit uses | **The Atlanta Fed's Market Probability Tracker,** which publishes market-implied policy-rate probabilities from CME options with downloadable history ([Atlanta Fed MPT](https://www.atlantafed.org/research-and-data/data/market-probability-tracker)).<br>**The FOMC's median dot path** from the Fed's projections.<br>**A FinLit-computed path** implied by Treasury bill yields.<br>**For India:** the RBI survey and the RBI's Treasury-bill auction results |
| How FinLit fetches it | **Tracker:** a daily file download.<br>**Bills:** the Treasury CSV.<br>**Fed projections:** four times a year.<br>**RBI:** press releases |
| How often | Daily |
| Limits | Daily rather than intraday. The download format may change. The bill path is a heuristic that mixes expectations with term premia |
| Fallbacks | Treasury-bill path plus the dots; a link to CME FedWatch |
| Verdict | **Equal** to FedWatch for a daily desk; weaker intraday |
| On the page | A "Policy path" tile with probability bars for the next three FOMC meetings, captioned "Atlanta Fed tracker, as of [date]". Below them, a chart with the dots (solid) and the FinLit bill path (dashed). |

Prediction-market odds are left out. Polymarket has been blocked in India since May 2026, and Kalshi was reported to be next ([CoinDesk](https://www.coindesk.com/markets/2026/05/22/india-cracks-down-on-prediction-markets-polymarket-goes-dark-kalshi-could-be-next)), so neither is a dependable source for an Indian site.

### Server and semantic search need no purchase

| Item 10 | Server upgrade |
|---|---|
| What FinLit uses | **The current server:** the t3.small, switched from Unlimited to standard credit mode.<br>**Batch compute moved off the server:**<br>• GitHub Actions, free for this public repository;<br>• Kaggle, for the yearly batch;<br>• optionally, Oracle Always Free |
| How it works | **Standard GitHub-hosted runners** in public repositories are free and do not draw from included usage ([GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)). A public-repository Linux runner has "4 CPU / 16 GB RAM / 14 GB SSD" ([GitHub runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)).<br>**AWS** lets an instance switch credit mode at any time ([AWS Unlimited mode](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/burstable-performance-instances-unlimited-mode-concepts.html)) |
| Limits | **Batch only:** Actions runs jobs that start and finish, with queue delays, so it suits nightly batch work and never serves pages.<br>**Public logs:** workflow logs in a public repository are public, so jobs print counts only |
| Verdict | **Better.** A free 4-vCPU, 16 GB runner exceeds the t3.medium the paid plan considered. Live pages also speed up when heavy jobs leave the box |
| On the page | No visible change |

| Item 11 | Semantic search |
|---|---|
| What FinLit uses | **Keyword search:** Postgres pg_trgm and full-text search on the existing database, for duplicate titles, fuzzy names and keyword search ([PostgreSQL 16 pg_trgm](https://www.postgresql.org/docs/16/pgtrgm.html)).<br>**Embeddings:** only for cluster-lead stories, 1,000–2,000 a day, stored in Neon's free Postgres. Neon lists "pgvector, PostGIS, TimescaleDB, and more" on all plans, with 1 GB per project and compute that "suspends after 5 min" ([Neon pricing](https://neon.com/pricing)) |
| How FinLit fetches it | **On the server:** bge-small ONNX.<br>**Or:** Workers AI's embeddinggemma-2, at 154 neurons per million tokens ([Workers AI pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/)) |
| Limits | **Database size:** the database container is capped at 640 MB, and the `timescale/timescaledb:2.17.2-pg16` image documents no pgvector ([docker-compose.aws.yml](../finlit-platform/deploy/aws/docker-compose.aws.yml); [timescaledb-docker](https://github.com/timescale/timescaledb-docker)).<br>**Vector storage:** ninety days of every story as `halfvec(384)` would be about 0.7 GB before indexes. Embedding only cluster leads keeps it to 70–140 MB.<br>**Cold starts:** Neon's slow the first query |
| Fallbacks | **Cloudflare Vectorize free:** about 13,000 vectors at 384 dimensions ([Vectorize pricing](https://developers.cloudflare.com/vectorize/platform/pricing/)).<br>**pgvector in the main database:** rebuild the image with pgvector after checking `pg_available_extensions`.<br>**Deterministic matching:** a "related" list from shared entities, drivers and time |
| Verdict | **Equal,** with no server upgrade |
| On the page | A "Related stories" rail on each story page. Vector similarity fills it when Neon answers; shared entities and drivers fill it when Neon does not |

### Smaller gaps close the same way

The earlier plan left several rows as dashes or kept them Lab-only. The free route fills every one.

| Item | Free source and method | Refresh | Verdict | On the page |
|---|---|---|---|---|
| World index levels | Yahoo chart symbols; FRED CSV through the relay for history | 5 min; daily | Equal | Index tiles with "delayed" and as-of time |
| US VIX | Cboe's public daily history CSV (last row 4 Dec: close 21.67) ([Cboe VIX CSV](https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv)); Yahoo for intraday | Daily; 5 min | Equal | "VIX 21.67 · close 4 Dec" |
| India VIX | NSE's page through the existing relay, as the site's other NSE fetches work. Fallback: FinLit's 20-day realised volatility of the Nifty | 5 min in market hours | Equal | "India VIX [value] · NSE" |
| India 10-year G-sec | CCIL's tenor-wise indicative yields page ([CCIL yields](https://www.ccilindia.com/web/ccil/tenorwise-indicative-yields)), through the relay if AWS is refused; RBI's weekly statistical supplement as backup. FBIL's site needs reCAPTCHA, so it is skipped | Daily | Better (replaces the dash) | "India 10Y [yield] · CCIL · [date]" |
| Crypto | Coinbase Exchange public ticker (BTC-USD answered on 6 Dec) ([Coinbase ticker](https://api.exchange.coinbase.com/products/BTC-USD/ticker)); CoinGecko Demo, 10,000 calls a month at 100 a minute, shown with "Powered by CoinGecko" ([CoinGecko pricing](https://www.coingecko.com/en/api/pricing)); TradingView widget. Binance refuses some regions | 5 min | Better (the paid plan had none) | Crypto tab, off by default in the feed |
| Gold | Yahoo gold futures; MCX gold via Dhan; World Bank monthly prices; XAUUSD widget. LBMA's historic tables moved to a members' portal ([LBMA](https://www.lbma.org.uk/articles/lbma-benchmark-prices-data-tables-are-moving)) | 5 min; monthly | Equal | Gold tile in dollars and rupees |
| MCX | Dhan quotes, as today; MCX's bhavcopy page returned 403 to scripts | Unchanged | Equal | Unchanged |
| Press releases | SEC 8-K Atom feed (40 entries) ([SEC 8-K feed](https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=8-K&count=40&output=atom)); EDGAR full-text search ([EDGAR search](https://efts.sec.gov/LATEST/search-index?q=%22tariff%22&forms=8-K&dateRange=custom&startdt=2026-12-01&enddt=2026-12-06)); PR Newswire RSS (20 items per feed); BSE notices XML (42 items) ([BSE notices](https://www.bseindia.com/data/xml/notices.xml)); NSE circulars RSS. Business Wire and GlobeNewswire returned 403, so FinLit retests them through the relay | 5–15 min | Equal | "Press release · [issuer] · [wire]" |
| Hindi translation | Self-hosted IndicTrans2, covering "all the 22 scheduled Indic languages" ([IndicTrans2](https://github.com/AI4Bharat/IndicTrans2)); Workers AI m2m100; Azure Translator F0 at "2 million characters … free per month" ([Azure Translator](https://azure.microsoft.com/en-us/pricing/details/translator/)); a Bhashini key after registration | Per card; nightly upgrade | Better | Hindi toggle, with machine translation labelled |

## One small server, free batch compute and a quota router carry the whole desk

The zero-budget architecture has four moving parts:

- **The t3.small** keeps serving pages and runs every light fetcher.
- **Free batch machines** take the heavy work: GitHub Actions first, then Kaggle and, optionally, Oracle.
- **A router** spreads AI calls across free quotas and falls back to a facts-only card.
- **A common adapter** sits in front of every source, so a free source can be swapped for another, or for a paid one, by adding one adapter and one config row.

### The t3.small stays, in standard credit mode

**The billing trap.** AWS launches T3 instances "in Unlimited mode by default". If average CPU over 24 hours "exceeds the baseline, the instance is billed for the additional usage at a flat additional rate per vCPU-hour", which is $0.05 in AWS's example ([AWS Unlimited mode](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/burstable-performance-instances-unlimited-mode-concepts.html)). Today's jobs rarely cross the baseline, but adding local models could. AWS lets an instance switch to standard mode at any time. In standard mode an overrun slows the box down instead of adding to the bill.

**What the desk adds to the box is small:**

| Local model | Daily work | CPU per day | Source |
|---|---|---|---|
| fastText language ID (917 kB) | Every story | Trivial | [fastText](https://fasttext.cc/docs/en/language-identification.html) |
| datasketch MinHash on titles and ledes | Every story; queries take about 0.03 ms | Trivial | [datasketch LSH](https://ekzhu.com/datasketch/lsh.html) |
| spaCy small NER | 10,000 stories of about 60 words | 1–2 minutes, scaled from spaCy's 10,014 words a second for its large model | [spaCy facts](https://spacy.io/usage/facts-figures) |
| bge-small ONNX embeddings | 1,000–2,000 cluster leads at 20–26 a second | 1–2 minutes | [markaicode](https://markaicode.com/vs/fastembed-vs-hugging-face/) |
| GLiNER small v2.1 (166M parameters, Apache-2.0) | Top ~300 clusters only, at 0.25–0.5 s each | 1–3 minutes | [GLiNER small](https://huggingface.co/urchade/gliner_small-v2.1); [int8 build](https://huggingface.co/Tazner/Gliner-small-edge-wo-int8-emb4) |
| Existing DistilRoBERTa sentiment | Unchanged | Unchanged | — |

**Totals.** That is about 15 CPU-minutes a day, roughly 0.5% of the box's 2,880 vCPU-minutes. Each model is under about 150 MB. They load one at a time inside the jobs container's 800 MB limit, in the job windows, and are released after the run, in line with the one-bulk-job rule ([docker-compose.aws.yml](../finlit-platform/deploy/aws/docker-compose.aws.yml)).

The GLiNER and embedding figures are third-party benchmarks on unstated hardware, so Part 24 begins with a 30-minute benchmark on the box itself.

### GitHub Actions runs the heavy batch work

**The allowance.** The repository is public, so its standard runners are free and do not draw on any included usage ([GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)). A public-repository Linux runner has 4 CPUs, 16 GB of RAM and a 14 GB SSD ([GitHub runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)). That is twice the CPU and eight times the memory of the t3.small. The repository already runs a nightly load test at 02:31 IST that also accepts `workflow_dispatch` ([platform-load.yml](../.github/workflows/platform-load.yml)).

**What runs there:**

- nightly factor statistics, analogs and event studies (Part 14);
- GLiNER and embedding backfills (Parts 4 and 15);
- IndicTrans2 batch translation (Part 21);
- heavier gold-set regression runs (Part 12);
- the yearly page pre-extraction for annual reports (Part 13).

**How it is triggered.**

- **Dispatch from the server.** The server's jobs runner calls GitHub's `workflow_dispatch` API when the NIGHT window opens. So every offloaded job is still declared in [jobs/registry.py](../finlit-platform/backend/finlit/jobs/registry.py) and still shows in `/api/jobs/status`.
- **Why not a schedule.** Scheduled workflows in a public repository "are automatically disabled when no repository activity has occurred in 60 days" ([GitHub Docs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows)). Dispatching from the server avoids that rule. A cron trigger stays only as a backup.

**How data moves.**

- **Inputs:** the runner downloads them from a signed, short-lived export URL on the site.
- **Results:** it posts them to an authenticated internal endpoint, which upserts them idempotently. It never connects to the database.

**Housekeeping rules.**

- **Logs:** workflow logs in a public repository are public, so jobs print counts and timings only, never rows, prompts or keys.
- **Keys:** they live in encrypted Actions secrets.
- **Artifacts:** no data artifacts are uploaded.
- **Batch only:** nothing that serves requests or stays always-on runs there.

### Kaggle, Oracle, Neon, BigQuery and Cloudflare each fill one gap

| Service | Free allowance | FinLit's use | Watch-outs |
|---|---|---|---|
| Kaggle | About 30 GPU-hours a week on T4 × 2, 12-hour sessions (third-party figures) ([aicreditmart](https://aicreditmart.com/ai-credits-providers/kaggle-free-gpu-tpu-30-hours-week-access-guide-2026/)) | **Yearly annual-report pass (Part 13b).** Part 24 pre-extracts the 2–5 relevant pages per report, about 10,000 pages, then an open 7–14B instruct model extracts cited exposure facts | **Quota:** figures conflict across sources.<br>**Alternative:** Gemini Flash-Lite's spare calls over about 5–10 days off-season. Annual reports are public, so the free tier's use of inputs does not matter |
| Oracle Always Free | Ampere A1 at "2 OCPUs and 12 GB of memory" after the 15 June 2026 halving; 10 TB a month outbound ([Oracle Always Free](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm); [InfoQ](https://www.infoq.com/news/2026/07/oracle-cloud-free-tier-limits/)) | **Optional always-on helper** for GLiNER, embeddings and IndicTrans2.<br>**A second egress address.**<br>**An Indian egress** if the home region is Mumbai or Hyderabad, for hosts such as Grid-India that time out from abroad | **Region:** instances must live in the home region, and "out of host capacity" errors occur.<br>**Idle reclaim:** Oracle reclaims a VM if, over 7 days, 95th-percentile CPU, network and memory are all under 20%. It must do steady real work.<br>**Status:** optional, never load-bearing |
| Neon Free | 1 GB per project, pgvector on all plans, compute "suspends after 5 min" ([Neon pricing](https://neon.com/pricing)) | Cluster-lead vectors for "Related stories" (Item 11). 1 GB holds about a million `halfvec(384)` rows before indexes | **Cold starts** slow the first query; the deterministic "related" list covers it |
| BigQuery sandbox | No card; "1 TiB of processed query data each month" and "a lifetime limit of 10 GiB of storage" ([BigQuery sandbox](https://docs.cloud.google.com/bigquery/docs/sandbox)) | **Monthly GDELT history queries,** stored in FinLit's own database. They feed driver episodes (Part 9) and coverage analogs (Parts 14 and 17) | **Cost per query:** always filter on `_PARTITIONTIME` and select few columns ([GDELT partitioned tables](https://blog.gdeltproject.org/announcing-partitioned-gdelt-bigquery-tables/)). Bytes per query are not yet measured |
| Cloudflare Workers Free | 100,000 requests a day, 10 ms CPU per call ([Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/)); Workers AI 10,000 neurons a day; Vectorize about 13,000 vectors at 384 dimensions | **The relay,** with a wider allowlist.<br>**Workers AI** as an AI fallback.<br>**Vectorize** as a fallback vector store | **Relay CPU:** relaying is I/O, so 10 ms of CPU is enough.<br>**Workers AI reset:** 00:00 UTC (05:30 IST) |

**Ruled out:**

- Hugging Face Gradio and Docker Spaces now "require a paid plan to create" ([HF Spaces](https://huggingface.co/docs/hub/spaces-overview)).
- Google Cloud's free e2-micro runs only in three US regions ([GCP free features](https://docs.cloud.google.com/free/docs/free-cloud-features)).
- Supabase Free pauses "after 1 week of inactivity" ([Supabase pricing](https://supabase.com/pricing)).

**The relay change.** The relay keeps its shape: host allowlist, shared `X-Relay-Key`, nothing stored. Its allowlist grows to cover hosts that refuse AWS addresses or scripted requests from cloud servers: `fred.stlouisfed.org`, `ccilindia.com`, `businesswire.com` and `globenewswire.com`, plus `nseix.com` in advance. New hosts are added as they start refusing. Each host gets a per-minute cap inside the Worker.

### Where each job runs

| Job | Part | Runs on | Schedule |
|---|---|---|---|
| `world-prices`: Yahoo, official series, FRED via relay | 1, 7 | Server, light | Every 5 min in each market's hours for ~15 headline symbols, 15 min for the rest; end-of-day snapshot after each close |
| `gift-nifty`: NSE IX live JSON and bhavcopy | 1, 11 | Server, light | Every 1–2 min while NSE IX is open; bhavcopy after the close |
| `world-calendar`: Nasdaq JSON, official schedules, nowcasts | 8 | Server, light | MORNING and AFTER_CLOSE; every 5 min in the 30 minutes after each scheduled release |
| `world-pmi` | 8, 26 | Server, light | On each release day |
| `world-freight`: PortWatch, Drewry, SCFI | 26 | Server, light | Daily check, weekly data |
| `rate-odds`: Atlanta Fed tracker, Treasury bills, RBI auctions | 26 | Server, light | Daily after the US close |
| `world-gdelt`: English and translingual GKG | 4, 5 | Server, light (streamed; only filtered rows kept) | Every 15 min |
| `world-wire` and `world-rss` | 3, 4 | Server, light | 5 min 06:00–24:00 IST, 15 min otherwise; Google News every 30 min |
| `world-cluster` and `world-tag` with local models | 4, 10 | Server, light | Every 10 min |
| `world-classify` and card writing via the router | 15, 23 | Server, light (network-bound) | Batches every 30 min; cards as stories pass the importance gate |
| `world-brief` | 11 | Server, light | 07:50 and 20:30 IST |
| `impact-stats`: betas, analogs, event studies | 14 | GitHub Actions, dispatched in the NIGHT window | Weekday nights |
| Embedding and GLiNER backfills | 4, 15 | GitHub Actions | Nightly |
| `world-translate`: IndicTrans2 | 21 | GitHub Actions nightly; Workers AI m2m100 for same-day cards | Nightly, plus per card |
| `exposure-extract` | 13b | Kaggle, or Gemini Flash-Lite's spare calls | Yearly after the annual-report season; new filings monthly |
| `gdelt-history` | 9, 14, 17 | BigQuery sandbox | Monthly |

### The AI cascade has five-fold headroom on a normal day

Each layer handles what it is best at and passes on only what it cannot settle:

1. **Rules** settle most stories without any model: the entity dictionary, keyword and theme rules, GDELT theme codes and the type of official source.
2. **Small local models** add language, duplicates, entities, embeddings and sentiment.
3. **Free LLM quotas** see only ambiguous stories, in batches, and the prose of the top cards.
4. **A facts-only card** is the floor when every quota is spent.

**The free providers:**

| Provider | Free allowance | Role | What it may see |
|---|---|---|---|
| Gemini Flash-Lite | 15 requests a minute and 500 a day per project. Measured from 429 responses in September 2026; Google "removed the free-tier RPM/RPD tables" ([aiplug.work](https://aiplug.work/en/blog/gemini-free-tier-limits)) | Batched classification, 25 stories a call; annual-report extraction | Public text only. The free tier is "Used to improve our products" ([Gemini pricing](https://aistudio.google.com/docs/pricing)). Company briefs and earnings calls share the project's quota, so the desk gets its own project |
| Gemini Flash | 5 a minute, 20 a day | Top cards batched 3–5 a call: 60–100 cards | Public text only |
| Groq gpt-oss-120b | 30 a minute, 1,000 a day, 8,000 tokens a minute, 200,000 tokens a day ([Groq rate limits](https://console.groq.com/docs/rate-limits)) | First card writer: about 100 cards of ~1,900 tokens, about 4 a minute | Groq "does not retain customer data" by default and offers zero data retention ([Groq data](https://console.groq.com/docs/your-data)) |
| Cloudflare Workers AI | 10,000 neurons a day, reset 00:00 UTC ([Workers AI pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/)) | Card fallback (Gemma 4 26B, ~22 neurons a card); classification fallback (Qwen3-30B, ~3.7 a story); Hindi (m2m100); embeddings (embeddinggemma, 154 neurons per million tokens) | Public text |
| SambaNova | 20 a minute, 20 a day, 200,000 tokens a day ([SambaNova limits](https://docs.sambanova.ai/docs/en/models/rate-limits)) | Last-resort cards | Public text |
| OpenRouter free models | 20 a minute, 50 a day ([OpenRouter limits](https://openrouter.ai/docs/api-reference/limits)) | Last-resort cards | Public text. The account's training opt-out stops routing to providers that train ([OpenRouter logging](https://openrouter.ai/docs/guides/privacy/provider-logging)) |
| Claude on Bedrock, paid by AWS Activate credits | $1,000 of credits | Top-10 cards and one-off checks while credits last | Anything |

**The daily arithmetic:**

| Task | Daily need | Free capacity | Headroom |
|---|---|---|---|
| Classifying ambiguous stories after rules and local models | Up to 2,000 stories, i.e. 80 Flash-Lite calls of 25 | Flash-Lite: 500 calls, or 12,500 stories. Workers AI Qwen3: ~2,700 stories with the whole pool | 6× on Gemini alone |
| Impact-card prose | 50 normal, 150 at peak events | Groq ~100 + Gemini Flash ~60 + Workers AI's budgeted ~50 + SambaNova 20 + OpenRouter 50 ≈ 280. About 690 if Workers AI's whole pool goes to cards | 5.6× normal; 1.9× at peak, or 4.6× using the whole Workers pool |
| Embeddings for cluster leads | 1,000–2,000 | bge-small on the server, or about 30 neurons of embeddinggemma | More than 30× |
| Hindi | 50 cards plus the brief, about 50,000 characters | IndicTrans2 nightly (no quota); m2m100 ~930 neurons same-day; Azure F0's 2 million characters a month, about 65,000 a day | IndicTrans2 has no ceiling |
| Annual reports, yearly | About 2,000 reports, 1–2 calls each | ~400 spare Flash-Lite calls a day | 5–10 days off-season |

**The Workers AI budget** is one shared pool per account, so the router splits it:

| Use | Neurons a day |
|---|---|
| Card fallback: 50 Gemma 4 cards | ~1,100 |
| Same-day Hindi: 50 cards on m2m100 | ~950 |
| Embeddings when the server is busy | ~200 |
| Classification fallback: ~1,000 stories on Qwen3-30B | ~3,700 |
| Spare | ~4,050 |
| **Total** | **10,000** |

**How the router behaves (Part 23).**

- **Reset clocks.** It keeps one Redis counter per provider per provider-day:
  - Workers AI resets at 05:30 IST.
  - Gemini resets at midnight Pacific: 13:30 IST in winter and 12:30 IST in summer.
  - Groq, SambaNova and OpenRouter are tracked from their response headers.
- **Morning reserve.** Gemini's day ends in the Indian afternoon, so the 06:30–08:00 IST brief window falls late in its quota day. The router holds back 20% of each provider's daily calls until the morning brief has run.
- **Failures.** A 429 or quota error moves the call to the next provider instead of retrying. Gemini's `quotaValue` field is read when present.
- **Validators.** Every output passes a JSON schema check. Entities must come from the Part 2 candidate list, numbers must match SQL, the sign must match the driver rule, and the wording linter must pass. A failure retries once on the next provider, then drops to the facts-only card.
- **Canaries.** A 20-story slice of the gold set runs through each provider daily, and a provider whose score drops is demoted automatically.
- **Model IDs** live in a Console table, never in code, matching the house rule on model names ([CLAUDE.md](../finlit-platform/CLAUDE.md)).
- **Caching.** Cards are written once per story version and stored, so page views cost nothing.
- **The data-handling rule.** Public text (headlines, official releases, annual reports) may go to any provider. Member text (questions, watchlists, portfolios) goes only to providers that do not train on it: Groq with zero data retention, Bedrock, or the engine FinLit AI already uses. It never goes to Gemini's free tier or to OpenRouter's free models.

The free-tier landscape moved repeatedly in 2026: GitHub Models was "fully retired" on 30 July ([GitHub Docs](https://docs.github.com/en/github-models/use-github-models/prototyping-with-ai-models)), and Cerebras now asks for a card for a one-time $5 credit ([Cerebras](https://inference-docs.cerebras.ai/support/rate-limits)). The design therefore keeps at least three independent providers per task, so losing any one changes nothing a reader sees.

### Source adapters make every source swappable

Part 22 gives every source the same three calls, each returning the same row shapes:

- `fetch(since)` returns new items or values;
- `normalise()` maps them to the canonical row;
- `health()` reports the last success, the newest item's age and the last error.

Every canonical row carries the same fields: source ID, kind, canonical URL or symbol, title or value, unit, `as_of`, delay class (live, delayed or end of day) and attribution text.

**Configuration.** Each source has a row in `world_sources` with:

- its priority within a fallback group;
- its refresh interval and back-off;
- whether it goes through the relay;
- its health thresholds.

**Resolution.** A resolver serves each figure from the first healthy adapter in its group, and the page shows that adapter's source name.

**Testing.** Contract tests replay recorded fixtures, so a layout change fails CI rather than production. A weekly Actions run hits each source once and flags drift.

| Figure | Free adapters now, in fallback order | Paid later, as one more adapter |
|---|---|---|
| World prices | Yahoo chart → FRED CSV via relay → Twelve Data free → EODHD free → IEX TOPS → Alpha Vantage | Twelve Data Venture, EODHD |
| News | GDELT GKG → publisher RSS → Google News RSS → Currents → Newscatcher → NewsData.io | NewsAPI.ai, GNews |
| GIFT Nifty | NSE IX JSON → NSE IX via relay or Oracle → overnight India proxy | An NSE IX data feed |
| Brent | Yahoo futures → EIA → FRED via relay → World Bank | ICE |
| Consensus | Nasdaq JSON → nowcasts and surveys → surprise versus prior | A vendor calendar |
| PMI | Release pages → Nasdaq actuals → India activity pulse | S&P Global or ISM data |
| Freight | PortWatch → Drewry → SCFI → GDELT shipping index | Drewry or Freightos data |
| Rate odds | Atlanta Fed tracker → Treasury-bill path plus dots | CME FedWatch API |
| AI | Router chain | Claude API |

## Credits and programmes fund polish, not the build

Nothing in the plan waits on a credit, but credits buy three useful extras:

- Claude prose on the very top cards, through Bedrock;
- headroom on Cloudflare and Azure;
- marketing for the launch.

Without venture backing, FinLit can realistically get the self-serve tiers. The large amounts ($100,000–350,000) need an Org ID or referral code from an accelerator or investor.

| Programme | What it gives | Who qualifies | Catches | Best use for the desk |
|---|---|---|---|---|
| AWS Activate Founders | $1,000, "up to $5,000" for select startups ([AWS credits](https://aws.amazon.com/startups/credits)) | "Pre-series B, founded in the last 10 years, AWS Account on Paid Tier Plan". AWS says "you'll hear back within 5–10 business days" | **Eligibility:** first-time Activate applicants only.<br>**Bedrock:** coverage of Anthropic models was announced in 2024 and is "subject to change without notice" ([AWS startups blog](https://aws.amazon.com/aws-startups/learn/aws-activate-credits-now-accepted-for-third-party-models-on-amazon-bedrock/)) | **Claude on Bedrock for the top cards.** At the earlier report's estimate of about 50 cards with 20,000 tokens of context on Sonnet, roughly $2.25 a day at list price, $1,000 lasts about 440 days. At the free design's leaner 1,900-token cards it lasts years |
| DPIIT recognition | Free. Three years of 100% tax exemption on profits, self-certification, and procurement relaxations ([DPIIT benefits playbook](https://www.startupindia.gov.in/content/dam/invest-india/HomePage/Startup-Playbook-Exclusive-Benefits-for-DPIIT-Recognised-Startups-in-India-April-2026.pdf)) | An incorporated startup | None material | **Unlocks other benefits:** the Madhya Pradesh policy, and India-specific credit offers such as a Startup India page's $5,000 AWS figure for DPIIT startups (seen only in a search snippet) ([Startup India – AWS](https://www.startupindia.gov.in/content/sih/en/reources/resource-partners/cloud-services/aws_services.html)) |
| Cloudflare for Startups, Tier 3 | $10,000, "valid for one year or until fully consumed" ([Cloudflare startups](https://www.cloudflare.com/startups/)) | "Bootstrapped or self-funded" and "Under $1M raised"; review "typically takes up to 48 hours" | **Exclusions:** "Workers AI is not covered by credits".<br>**Validity:** one year, with no extensions | **Workers Paid features:** higher CPU limits, Queues and more Vectorize. Also R2 for snapshot archives. Useful, not required |
| Microsoft for Startups | "$1,000 in credits (valid for 90 days), plus an additional $4,000 (valid for 180 days) after business verification"; up to $150,000 over time with usage ([Microsoft Learn](https://learn.microsoft.com/en-us/startups/overview); [Q&A](https://learn.microsoft.com/en-us/answers/questions/5780457/startup-credits)) | Apply at startups.microsoft.com; review in about three business days | **Short validity** | **Big backfills:** an Azure VM for a large job, and Azure Translator beyond the free tier. Time the application so the 90 days cover the backfill |
| Google for Startups Cloud, Start tier | "Up to $2,000" for a year ([Google Cloud startup benefits](https://cloud.google.com/startup/benefits?hl=en)) | **Conflicting:** the India page welcomes "bootstrapped startups", while the main page asks for "plans to seek venture funding soon" | **Exclusion:** a regulated-industry exclusion that may be read against a finance site.<br>**Domain:** website and email domains must match | **Gemini's paid tier,** which does not use inputs for training and has higher limits. It suits member-facing AI and BigQuery beyond the sandbox |
| Madhya Pradesh Startup Policy 2025 | ([MP Startup Policy 2025](https://invest.mp.gov.in/wp-content/uploads/2025/02/Start-up-Policy-Inner-page-1.pdf))<br>• EIR support: "₹ 10,000 per month" for 12 months.<br>• Online advertising: 100% reimbursement up to ₹3 lakh for one year.<br>• Rent: 50% up to ₹10,000 a month for 3 years, including incubator seats.<br>• Product development: 100% up to ₹15 lakh through government institutions.<br>• Seed grant: up to ₹30 lakh through empanelled incubators | DPIIT-recognised and incorporated in Madhya Pradesh. Advertising support needs incorporation within the last 2 years | **Reimbursement only:** FinLit spends first and claims later, so a short cash float is needed | **The desk's launch:** fund its advertising. Also a founder stipend and an incubator seat |
| Jabalpur incubators | The route to the ₹30 lakh seed grant, mentors, and possibly the partner codes that unlock larger cloud tiers | Candidates: Jabalpur Smart City incubation centre, IIITDM Jabalpur SITEC, LNCT ([StartupFeed](https://startupfeed.in/?p=13071); [Inc42](https://inc42.com/buzz/lnct-group-announces-inr-1-cr-seed-fund-for-madhya-pradesh-startups)) | **Partner status unknown:** which incubators hold AWS or Cloudflare partner status is not known | **The larger tiers:** turn $1,000 credits into larger tiers without giving up equity |
| FinTech Sandbox | Free institutional data, six months per data partner, one to five partners ([FinTech Sandbox FAQ](https://fintechsandbox.org/faq-page)) | Worldwide; "bootstrapped to Series A"; under $3M ARR; "two or more co-founders" | **Prototype only:** limited to prototypes and non-paying betas.<br>**Timing:** the process takes 3–7 weeks | **Trial before buying:** prototype any paid adapter (Part 22) on institutional data before deciding whether to buy |
| Twelve Data startup perk | "20% off Twelve Data plans for 12 months" ([Twelve Data startups](https://twelvedata.com/startups)) | Up to $1M raised, under 2 years old, 5 or fewer staff | **Only for paid plans:** it matters only if a paid adapter is ever added | **A later paid adapter,** if one is ever added |
| TradingView partner programme | 24–30% commission on new users' web subscriptions; reported rates conflict ([TradingView partner programme](https://www.tradingview.com/partner-program); [UpPromote](https://uppromote.com/affiliate-directory/tradingview/); [RevShare](https://www.revshare.so/programs/advertiser/tradingview-9e5ac499)) | Open | **Exclusions:** market-data add-ons do not earn commission, and refunds are deducted | **Income from the widget layer (Part 25)** |

**Also worth noting:**

- NVIDIA Inception has no fees and offers courses and partner pricing, but no cash ([NVIDIA startups](https://www.nvidia.com/en-in/startups/)).
- MeitY Startup Hub partners offer Vultr $2,500 for six months and E2E Networks ₹20,000 ([Vultr MSH](https://discover.vultr.com/meity-startup-hub-msh); [E2E](https://www.e2enetworks.com/meity-startup)).
- The central Seed Fund closed to new applicants on 31 May 2026 ([Schemes Playbook](https://www.startupindia.gov.in/content/dam/startupindia/homebanners/Startup-Schemes-Playbook-June-2026.pdf)).
- Claude for Startups says "our current cohort is now full" and offers a newsletter for the next one ([Claude for Startups](https://www.claude.com/programs/startups)).

**The application order follows what each one unlocks and when its clock starts:**

1. **AWS Activate Founders, now.** FinLit's AWS account is already on a paid tier, so it meets the condition AWS names. The reply comes within two weeks.
2. **DPIIT recognition, now.** It is free and unlocks items 5 and 6.
3. **Cloudflare Tier 3, when Phase 1b begins.** Its credits last a year, so that year should cover the launch.
4. **A TradingView account and the partner programme, with Part 25.** The account is needed anyway to copy the calendar widget code.
5. **Google Start, after DPIIT.** Apply as a bootstrapped Indian startup, and accept a refusal.
6. **Madhya Pradesh claims and an incubator application, after DPIIT.** Time the advertising claim to the launch.
7. **Microsoft for Startups, timed to the first large backfill,** because its first $1,000 lasts 90 days.
8. **FinTech Sandbox, only with two or more co-founders,** and before any paid adapter is considered.
9. **Keep watching** for the next Claude for Startups cohort, SEBI TechSprint 2027 ([SEBI TechSprint](https://globalfintechfest.com/gff-hackathons/sebi-techsprint)) and Google's new "Momentum" programme for Indian founders ([Google India blog](https://blog.google/intl/en-in/company-news/momentum-deepening-googles-commitment-to-indias-startups)).

## All twenty-two parts survive at zero budget, plus five supporting parts

The earlier plan's numbering, sizes and platform conventions all stay:

- new tables start at migration 172;
- every job is declared in `jobs/registry.py`;
- outbound fetches go through `netguard.PinnedTransport` with an honest User-Agent;
- routes live under `/api/world/*`, each with its own plan check;
- the model is chosen in the Console;
- the proof of done is unchanged, with one branch and one PR per part.

**What changes** is where each part gets its data and compute. Five new parts carry the free design:

- **Part 22, source adapters:** one interface for every source.
- **Part 23, free-quota AI router.**
- **Part 24, offload compute.**
- **Part 25, widget layer.**
- **Part 26, FinLit-computed gauges.**

Phases are re-cut so that everything needing no sign-up starts at once.

### Parts at a glance

| # | Part | Size | Phase | Depends on |
|---|---|---|---|---|
| 0 | Foundations: decisions, source register, wording rules | S | 0 | — |
| 1 | World data store and clean-up of the public tracker | M | 0 | 0, 22, 25 |
| 2 | Entities, aliases and the driver/event taxonomy | M | 0 | 0 |
| 3 | Official wire and the news core tables | M | 0 | 0, 2, 22 |
| 4 | Media lane, advice filter and story clustering | M | 1a | 3, 22 |
| 5 | GDELT coverage and tone (bulk files plus `lab-global-tone`) | S | 0 | 2 |
| 6 | Global Desk: feed, filters, reading pane, story pages | L (6a/6b) | 1a | 3, 4 |
| 7 | World markets screen | M | 1b | 1, 25, 26 |
| 8 | Economic calendar and world macro tiles | M | 1b | 1, 2, 25 |
| 9 | Driver library and channel rule base | M | 1a | 2 |
| 10 | Story impact cards v1 (rule-based) | M | 1a | 4, 9 |
| 11 | India pre-open brief and evening wrap | M | 1b | 1, 6, 8, 10, 25 |
| 12 | Quality harness, gold set and freshness monitoring | M | 1b, then continuous | 3, 10, 24 |
| 13 | Company exposure data layer | L (13a/13b) | 2 | 2, 23, 24 |
| 14 | Factor statistics: betas, analogs, event studies | L (14a/14b) | 2 | 1, 24, 26 |
| 15 | Impact engine v2: classification, linking, gated reasoning | L | 2 | 10, 12, 13, 14, 23 |
| 16 | Wording hardening and release flags | S | 2 | 0, 15 |
| 17 | Sector heat from world events and the analog explorer | M | 2 | 10, 14 |
| 18 | Global links on stocks, sectors and funds | M | 2 | 13, 15, 16 |
| 19 | Saved feeds, alerts and exposure digests | M | 3 | 6, 18 |
| 20 | FinLit AI and MCP integration | M | 3 | 6–18, 23 |
| 21 | Terminal layout, Hindi and phone polish | M | 3 | 6–18, 23, 24 |
| 22 | **New:** Source adapters | M | 0 | 0 |
| 23 | **New:** Free-quota AI router | M | 1b | 0, 22 |
| 24 | **New:** Offload compute | M | 0 | 0 |
| 25 | **New:** Widget layer | S | 0 | 0, 22 |
| 26 | **New:** FinLit-computed gauges | M | 1b | 1, 22 |

### What changes in each original part

| # | What changes at zero budget | What stays | Feature reduced? |
|---|---|---|---|
| 0 | **The source register.** `world_sources` gains one row per source with:<br>• fetch method;<br>• refresh;<br>• limits;<br>• fallback group and priority;<br>• health thresholds;<br>• attribution text.<br>**Decision log:** re-cut to the zero-budget decisions below.<br>**Lab branches:** triage of the nine `lab-global-*` branches for porting | **Wording linter:** the shared `wording.py` built from `company_brief.core.ADVICE` and `ask/service.ADVICE`.<br>**Docs:** `docs/WORLD.md` | No |
| 1 | **Fetchers:** Twelve Data Venture gives way to Yahoo chart symbols and official series behind adapters. The Lab's fetchers move from `lab/global_cues.py` into a shared `world/series.py` that serves public pages too.<br>**New sources:** FRED's keyless CSV via the relay; India 10Y from CCIL; VIX from Cboe's CSV.<br>**Refresh:** a 5-minute intraday refresher in market hours | **Storage:** `world_quotes_daily` and the `macro_points` `glob.*` keys.<br>**Freshness:** datasets in [jobs/freshness.py](../finlit-platform/backend/finlit/jobs/freshness.py) | No. More symbols than Venture, plus intraday futures |
| 2 | **Aliases:** Wikidata's CC0 multilingual aliases ([Wikidata](https://www.wikidata.org/wiki/Wikidata:Licensing)) and GDELT organisation names become alias candidates.<br>**Unresolved log:** GLiNER mentions feed it | **Tables:** `entities`, `entity_aliases`, `world_drivers`, `event_types`.<br>**Linking:** the deterministic matcher | No; better multilingual matching |
| 3 | **New feeds:**<br>• the Federal Register public-inspection feed (109 documents on 6 Dec) ([Federal Register API](https://www.federalregister.gov/api/v1/documents.json?per_page=5&order=newest&conditions%5Bterm%5D=tariff));<br>• SEC 8-K Atom;<br>• BSE notices XML and NSE circulars;<br>• PR Newswire;<br>• the BoJ API.<br>**Blocked hosts:** reached through the relay.<br>**Health:** each source reports to the register | **Tables:** `news_items`, `news_stories`, `news_item_entities`.<br>**Job:** `world-wire` every 5 minutes | No |
| 4 | **Sources:** GDELT's English and translingual GKG replaces NewsAPI.ai, filtered by economic themes, India and watch-list locations, and a domain allow-list. Publisher RSS, Google News RSS and Currents sit beside it.<br>**Clustering:** FinLit's own: MinHash, then entity agreement, then bge-small cosine ≥ 0.85 within 48–72 hours, anchored on the official item.<br>**Language ID:** fastText | **Pipeline:** tip filter, URL canonicalisation and machine-translation label.<br>**Display:** headline, own summary, link and source name | No |
| 5 | **Coverage counts:** per driver, from the GKG rows Part 4 already downloads. The throttled DOC API is now used only for enrichment | **Port:** `lab-global-tone`.<br>**Route:** `/api/world/tone` | No; the throttling problem is gone |
| 6 | **Reading pane:** opens with FinLit's one-line summary, then the outlet list | **Feed and filters:** routes, importance v1, filters, caching | No (no publisher thumbnails) |
| 7 | **Tiles:** from Yahoo and official series, plus a Live strip of TradingView widgets (Part 25).<br>**New tiles:** GIFT Nifty, India 10Y, US VIX and the computed gauges (Part 26).<br>**Lab port:** both halves of `lab-global-em` | **API:** `/api/world/markets`.<br>**India line:** a "why it matters for India" line on every tile.<br>**ADR tracker:** unchanged | No; real-time FX and crypto added |
| 8 | **Consensus column:** from Nasdaq's JSON, with nowcasts (Cleveland Fed, NY Fed) and surveys (Philadelphia Fed, RBI) as fallbacks.<br>**PMI:** a tile.<br>**Calendar tab:** a TradingView calendar tab.<br>**Lab port:** SEC XBRL peers from `lab-global-companies` | **Data:** `econ_events`, the India angle and official schedules.<br>**Manual entry:** BLS dates still entered by editors | India forecasts are survey-based |
| 9 | **New drivers:** freight and chokepoint drivers fed by PortWatch.<br>**Episodes:** dated episodes drawn from GDELT history in BigQuery | **Rule base:** rule tables, Console editor, audit log, publish check | No |
| 10 | **Tag input:** GDELT theme codes added. Otherwise unchanged, since it was already rule-based with no AI cost | **Job and route:** `world-tag` and the impact route | No |
| 11 | **New lines:** GIFT Nifty, or the overnight India proxy; Fed odds; shipping.<br>**Prose:** optional AI prose through the router, with the template as the floor | **Schedule:** 07:50 and 20:30 IST.<br>**Numbers:** every number from SQL.<br>**Label:** "Automated brief" | No; it now has the opening cue the paid design lacked |
| 12 | **Router checks:** canaries and per-provider scores.<br>**Source health:** a health board for every adapter.<br>**Regression:** heavier runs on Actions.<br>**Cost panel:** the AI cost panel becomes a quota panel | **Quality base:** gold set, calibration method, freshness datasets, corrections log | No |
| 13 | **13b extraction:** moves from Claude with Citations to Gemini Flash-Lite or an open model on Kaggle.<br>**Quote check:** every extracted quote is checked by exact string match against the stored page text and page number before it is saved | **13a:** schema, industry defaults, Console verification queue, Stress Lab hook | No; verification is stricter than trusting a model's citation |
| 14 | **Compute:** runs on a 4-vCPU, 16 GB Actions runner instead of the 2 GB box.<br>**New factors:**<br>• futures and world index levels;<br>• CFTC positioning;<br>• freight;<br>• the computed gauges.<br>**Coverage:** can widen beyond the top 500 stocks | **Method:** look-ahead-safe `known_series(as_of)`, N and ranges shown, "N too small" below 8 | No; more factors and more stocks |
| 15 | **AI:** the router replaces Claude.<br>• Rules and local models go first.<br>• Gemini Flash-Lite does batched classification.<br>• Groq writes the cards.<br>• Validators check every output, and the facts-only card is the floor.<br>• Bedrock credits are optional for the top 10 | **Gates:** importance gate, candidate-only entity linking, cited evidence IDs, numbers from SQL, sign check, linter | Top-card prose weaker but workable |
| 16 | **Renamed:** "Wording hardening and release flags".<br>**Linter:** a final linter pass and the fixed disclaimer.<br>**Release flags:** stock-level statistics and alert wording ship behind feature flags that flip on the founder's sign-off | **Audit:** audit-log retention | No |
| 17 | **Analog explorer:** gains GDELT coverage history and chokepoint analogs | **Routes:** `/api/world/sector-heat` and `/api/world/analogs` | No |
| 18 | Unchanged | **Routes:** `/api/stocks/{SYM}/global`, sector and fund routes, plan checks | No |
| 19 | **Delivery:** through the email and in-app notification paths FinLit already runs, so no new provider is needed | **Data:** `world_saved_feeds`, `world_alert_rules`, `world-alerts`, plan limits | No |
| 20 | **Pre-answered questions:** each card carries three to five questions written with it. They answer instantly, at zero marginal cost, and no member text leaves the site.<br>**Free-text questions:** run on FinLit AI's existing engine within existing plan allowances, or on Groq with zero data retention.<br>**Never on free tiers that train on inputs** | **Tools:** world tools in `ask/tools.py` and MCP tools in `mcp/tools.py`.<br>**Guards:** ADVICE post-filter and the 30-minute cache | No |
| 21 | **Hindi:** IndicTrans2 nightly on Actions, m2m100 for same-day cards, Azure F0 as backup.<br>**More languages:** the other 21 scheduled languages become possible | **Layout:** the terminal layout and phone polish | No; wider language reach |

### Specifications for the five new parts

#### Part 22 — Source adapters (M)

| Field | Specification |
|---|---|
| Goal | One interface so any source, free now or paid later, plugs in without touching a screen |
| User sees | The source name and delay class on every value; nothing else changes when a fallback takes over |
| Data | Every source in this report |
| Backend | **Code:** a `world/adapters/` package with a base class (`fetch`, `normalise`, `health`) and one module per source.<br>**Configuration:** `world_sources` rows hold priority, fallback group, refresh, back-off, relay flag, delay class, attribution text and health thresholds.<br>**Resolution:** a resolver serves each figure from the first healthy adapter, and every stored value records its `source_id`.<br>**Tests:** contract tests replay recorded fixtures, and a weekly Actions run hits each source once and flags drift |
| Frontend | A Console "Sources" page showing health, last success, newest item age and the fallback in use, with a manual disable switch |
| Plan | Internal |
| Proof | Kill the primary adapter in staging: the tile switches source within one refresh, and its label changes |
| Depends | 0 |
| Risks | **Shape changes:** undocumented endpoints change without notice, so every figure has fixtures and a fallback group.<br>**Over-polling:** prevented by per-host caps |

#### Part 23 — Free-quota AI router (M)

| Field | Specification |
|---|---|
| Goal | Spread AI work across free quotas so no single provider's limit or outage stops the desk |
| User sees | The "AI-assisted · not reviewed" label as planned, or the facts-only card |
| Data | **Data class** per provider: public data only, or member data too |
| Backend | **Code:** `ai/router.py`.<br>**Provider table:** a Console table holding model ID, caps, reset clock, data class and priority per task.<br>**Quota tracking:** Redis counters per provider-day; 429 handling; the 20% morning reserve.<br>**Quality:** validators (schema, candidate IDs, numbers from SQL, sign versus rule, linter) and daily gold-set canaries.<br>**Floor:** the facts-only fallback.<br>**Cache:** a card cache keyed by story version |
| Frontend | A Console quota panel: calls used and left per provider, the current fallback, and canary scores |
| Plan | Internal |
| Proof | Exhaust a provider in staging and watch cards continue on the next one. Force every provider to fail and watch facts-only cards render |
| Depends | 0, 22 |
| Risks | **Shifting free tiers:** limits changed repeatedly in 2026, so every task keeps at least three providers.<br>**Quality drift:** caught by canaries |

#### Part 24 — Offload compute (M)

| Field | Specification |
|---|---|
| Goal | Run heavy batch work on free machines while the server keeps serving pages |
| User sees | Nothing, except faster pages and wider statistics |
| Data | Signed exports of the inputs each job needs |
| Backend | **Dispatch:** an `offload-dispatch` job in the registry calls `workflow_dispatch` in the NIGHT window.<br>**Workflows:** `.github/workflows/offload-*.yml` for statistics, backfills, translation and regression.<br>**Endpoints:** a signed export endpoint and an authenticated, idempotent results endpoint.<br>**Other runners:** a Kaggle notebook for annual reports, and an optional Oracle helper on the same contract.<br>**Logs:** print counts only.<br>**First task:** a 30-minute model benchmark on the t3.small |
| Frontend | Offloaded jobs appear in the Console jobs page and `/api/jobs/status` like any other |
| Plan | Internal |
| Proof | A dispatched run writes results that the next page load shows. A failed run leaves the previous results in place and raises a freshness alert |
| Depends | 0 |
| Risks | **Runner queue delays:** a results deadline triggers an on-box fallback at reduced scope, such as betas for the top 100 only.<br>**Public logs:** a lint step fails any workflow that prints rows |

#### Part 25 — Widget layer (S)

| Field | Specification |
|---|---|
| Goal | Live display of real-time FX, crypto, CFD indices and the economic calendar at zero server cost |
| User sees | A "Live" strip above the world-markets tiles and a calendar tab, both theme-matched to light and dark |
| Data | TradingView's free widgets, with default branding ([TradingView widgets](https://www.tradingview.com/widget/)) |
| Backend | None beyond config: a symbol map in `world_sources` and the partner referral ID |
| Frontend | **Components:** lazy-loaded web components or script tags for Ticker Tape, Market Overview and Economic Calendar.<br>**Phones:** widgets load on tap.<br>**Fallback:** if a widget is blocked, a static tile from FinLit's own data shows instead |
| Plan | Free |
| Proof | Lighthouse budget unchanged on phones; the fallback tile renders when the widget script is blocked |
| Depends | 0, 22 |
| Risks | **Page weight:** handled by lazy loading.<br>**Missing exchanges:** widgets lack NSE, NSE IX and MCX, which FinLit's own tiles cover |

#### Part 26 — FinLit-computed gauges (M)

| Field | Specification |
|---|---|
| Goal | Compute from free inputs the figures vendors sell, plus India-specific gauges no vendor sells |
| User sees | Tiles labelled "Computed by FinLit from [sources]", with a methodology link |
| Data | **Overnight India proxy:** from INDA, EPI, SMIN and five ADRs, weighted by Nifty sector shares and corrected for the rupee.<br>**Dollar gauge:** from the Fed broad dollar index and ECB, BoE and BoJ rates.<br>**India import-weighted commodity basket:** Brent, gold, edible oil, coal and fertiliser from the World Bank Pink Sheet, weighted by India's import shares, which `lab-global-trade` already fetches.<br>**Policy path:** the Atlanta Fed tracker, dots and Treasury-bill path, plus RBI T-bill auctions and the RBI survey.<br>**India activity pulse:** GST, IIP, power demand and auto retail.<br>**Shipping-lane stress index:** PortWatch transits against their 2025 averages, Drewry WCI and GDELT shipping coverage.<br>**India VIX fallback:** realised volatility.<br>**Indian ADR premium** |
| Backend | **Code:** `world/gauges.py`.<br>**Versioning:** each gauge stores its formula version and inputs.<br>**Schedule:** intraday where the inputs allow, nightly otherwise.<br>**Testing:** gold tests per formula |
| Frontend | Tiles in Part 7, lines in Part 11, factors in Part 14 and a methodology page |
| Plan | Free |
| Proof | Each gauge reproduces by hand from its stored inputs for three dates |
| Depends | 1, 22 |
| Risks | **Misreading:** a reader may take a computed gauge for an official figure, so every gauge carries its label.<br>**Formula errors:** caught by gold tests |

### The roadmap starts with what needs no sign-up

| Phase | Parts | What ships | Why this order |
|---|---|---|---|
| 0. Start now | 0, 22, 24, 25, 1, 2, 3, 5; port the nine `lab-global-*` branches | **Ingestion:** the source register and adapters, the offload pipeline, and the widget strip.<br>**Data:** the shared world data store on public pages, entities, the official wire, and GDELT coverage from the bulk files.<br>**Lab code:** already-built Lab code rebased onto main | Every source here is keyless or already in the codebase, so nothing waits on a sign-up or a decision beyond D1–D3 |
| 1a. The feed | 4, 6a/6b, 9, 10 | A clustered, India-ranked world feed; an official breaking strip; tip headlines hidden; a rule-based "how this reaches India" card on every story; the driver library | Uses Phase 0 data, with no AI quota needed |
| 1b. Markets and brief | 7, 8, 26, 11, 12, 23 | **Markets screen:** world markets with GIFT Nifty, VIX and India 10Y, plus computed gauges.<br>**Calendar:** consensus, nowcasts and PMI.<br>**Brief:** a pre-open brief with the opening cue.<br>**Quality and AI:** the quality harness and the router | The router arrives just before Phase 2 needs it |
| 2. Evidence engine | 13–18 | Cited company exposure; betas, analogs and event studies on Actions; gated AI cards; release flags; sector heat; Global links | Needs Phase 1 data, the gold set and the router |
| 3. Personal, AI and terminal | 19–21 | Saved feeds and exposure alerts, story questions and FinLit AI tools, the terminal layout, Hindi | Builds on everything |
| Later | — | A paid adapter, only where a free source has proved unreliable or members ask for something free sources cannot give | Each is one adapter and one config row |

**The Lab branches.** Porting them is the fastest win:

| Branch | Already contains | Feeds part |
|---|---|---|
| `lab-global-tone` | GDELT tone | 5 |
| `lab-global-companies` | SEC XBRL peers | 8 |
| `lab-global-em` | World Bank and Yahoo emerging-market data | 7 |
| `lab-global-nonus` | Yahoo non-US companies, plus GIFT Nifty from NSE IX | 1, 7, 11 |
| `lab-global-trade`, `lab-global-trade-map` | Trade weights | 26 |
| `lab-global-flow`, `lab-global-options`, `lab-global-mood` | (contents not listed) | Triaged in Part 0 and reused where they feed tiles or drivers |

### Plan placement and decisions, re-cut for zero budget

**Plan placement** stays as in the earlier report, with two additions:

- the Live widget strip and the computed gauges are free for everyone;
- pre-answered story questions are visible to every plan, while free-text "Ask about this story" questions keep the Combined 60, Gold 100 and Platinum 300 monthly allowances.

| # | Decision | Recommended option | Cost | Unblocks |
|---|---|---|---|---|
| D1 | Market-data source | The free adapter chain: Yahoo chart, official series, FRED via relay, then free keys | $0 | 1, 7, 11 |
| D2 | News lanes and display | GDELT bulk, publisher RSS, Google News RSS and Currents. Show the headline, FinLit's own summary, a link and the source name | $0 | 4, 6 |
| D3 | GIFT Nifty | NSE IX JSON, then the relay or Oracle, then the overnight India proxy | $0 | 11 |
| D4 | Plan placement | The earlier table plus the two additions above | Revenue effect not modelled | 6–21 |
| D5 | Labels | Keep the fixed disclaimer verbatim. Add "AI-assisted · not reviewed" on AI text and "Computed by FinLit" on gauges | $0 | 0, 16, 26 |
| D6 | PMI, consensus, freight, rate odds, crypto | Bring them in now from free sources (earlier: postponed) | $0 | 8, 26 |
| D7 | India 10Y | CCIL via relay, RBI as backup | $0 | 1, 7 |
| D8 | Server | Stay on the t3.small in standard credit mode and offload heavy work | $0 | 24 |
| D9 | AI providers and the data rule | The router chain. Member text goes only to providers that do not train on it | $0 | 15, 20, 23 |
| D10 | Credits | Apply in the order given above | $0 cash; AWS needs the existing paid-tier account | Optional extras |

## Eighteen ways the free desk beats the paid one

Each idea below costs nothing and gives the reader something the paid design did not.

| # | Idea | What the reader gets | Part |
|---|---|---|---|
| 1 | Official primary sources first | **Breaking items** from the Fed, RBI, SEBI, USTR and OFAC come from the source itself, minutes after release.<br>**Early warning:** the Federal Register's public-inspection feed shows the next day's tariff, sanctions and export-control documents a day early | 3 |
| 2 | 65 source languages through GDELT's translingual stream | **Wider press coverage:** Chinese, Japanese, Arabic and Russian business press reach the feed in English. NewsAPI.ai covered 50-plus languages | 4, 5, 21 |
| 3 | Ship the nine already-built Lab branches | **Quick delivery:** GIFT Nifty, SEC peers, emerging-market data, tone and trade weights arrive in weeks, because the code exists | 1, 5, 7, 8, 26 |
| 4 | FinLit-computed gauges | **Gauges built for India:** an overnight India proxy, a dollar gauge, an India import-weighted commodity basket, a policy path, an India activity pulse and a shipping-stress index. No vendor sells these | 26 |
| 5 | A chokepoint tracker | **Daily transits:** through Hormuz, Bab el-Mandeb, Suez and Malacca from IMF PortWatch, against their 2025 averages. Freight-rate products show prices, not ship counts | 9, 26 |
| 6 | Open models FinLit controls | **Accuracy:** fine-tuned small models beat zero-shot LLMs on financial classification by 9.7–12.3% on average ([FinBERT2](https://arxiv.org/pdf/2506.06335)). FinLit can fine-tune on its own gold set on Kaggle.<br>**Stability:** the model never changes under it | 15, 23 |
| 7 | A multi-provider router | **Resilience:** no single vendor's outage, price change or retirement takes the desk down. The paid design depended on one AI vendor | 23 |
| 8 | Hindi through IndicTrans2 | **Hindi with no quota:** translation runs nightly with no limit, and covers "all the 22 scheduled Indic languages" when FinLit wants more | 21 |
| 9 | Wikidata multilingual aliases | **Better matching:** company, country and commodity names match in many languages and scripts, from a CC0 source | 2 |
| 10 | Wikipedia "Current events" as a seed and check | **A human-curated daily list:** it seeds clusters and flags any big story the pipeline missed ([Wikipedia API](https://en.wikipedia.org/w/api.php?action=parse&page=Portal:Current_events/2026_December_5&prop=wikitext&format=json&formatversion=2)) | 4, 12 |
| 11 | Pre-answered story questions | **Instant answers** to the three to five questions each story raises, for every plan, at zero marginal cost, with no member text leaving the site | 20 |
| 12 | Real-time FX, crypto and CFD indices in widgets | **Live display** that the paid plan's end-of-day equities did not give | 7, 25 |
| 13 | Free 4-vCPU, 16 GB batch compute | **Wider statistics:** betas and analogs across more stocks and windows than the 2 GB box allowed | 14, 24 |
| 14 | India 10Y from CCIL, RBI as backup | **A real yield** where the earlier plan showed a dash | 1, 7 |
| 15 | TradingView partner income | **Revenue:** the widget layer earns 24–30% commission on new subscriptions instead of costing money | 25 |
| 16 | GDELT history in BigQuery | **Coverage history:** coverage volume back to 2015, shown beside price analogs ("the last six Hormuz scares"), from a free monthly query | 9, 14, 17 |
| 17 | CFTC positioning as a factor | **Positioning data:** speculative positioning in crude, gold and the dollar joins the factor set, from the CFTC's open API | 14 |
| 18 | Futures and world index levels as factors | **Richer betas:** betas and analogs use intraday-capable Brent, gold and index series. The paid design limited computation to official daily series | 14 |

## Conclusion: the trade is reliability, not coverage

The paid design's $375–550 a month bought convenience more than coverage. Most of what it lacked was never going to be bought anyway: GIFT Nifty, consensus, PMI, freight, rate odds and the India 10Y were all postponed or left as dashes. The free design fills every one of them from public sources and FinLit's own computation. It also matches the paid feeds on world prices and news, and beats them on languages, official sources and India-specific gauges.

**What FinLit gives up is a single supplier who answers when something breaks.** Unofficial endpoints change shape, free AI tiers move, and FRED has already refused the server once. The plan answers this with engineering rather than money:

- two or more sources per figure;
- adapters with recorded fixtures;
- a health board;
- a router with three providers per task;
- a computed fallback or facts-only card as the floor.

**The durable advantage is labour, not data:** the driver library, the gold set and verified company exposure. None of those can be bought, and a zero budget builds them all the same.

## Founder-only actions, in order

Every action below is free.

1. **Switch the EC2 instance to standard credit mode.** In the EC2 console: Instance settings → Change credit specification. This removes the only surprise-bill risk in the plan.
2. **Approve decisions D1–D10.** These include the five visible differences listed in the first section and the rule that member text goes only to providers that do not train on it.
3. **Create the free accounts:**
   - TradingView, needed for the calendar widget code;
   - Groq, with zero data retention switched on, and SambaNova;
   - OpenRouter, with the training opt-out set;
   - Currents and Newscatcher;
   - Neon and Kaggle;
   - Workers AI on the existing Cloudflare account;
   - a Drewry login;
   - CoinGecko Demo;
   - Azure Translator F0 and Bhashini.

   Then check the Gemini project's quota page in AI Studio, and create a separate project for the desk.
4. **Set up a role mailbox on the finlitventures.com domain** for the fetchers' User-Agent, which the SEC and Wikimedia ask automated clients to include.
5. **Apply for AWS Activate Founders.**
6. **Apply for DPIIT recognition.**
7. **Apply to Cloudflare for Startups when Phase 1b begins, and to Google for Startups Start after DPIIT.**
8. **Join the TradingView partner programme** when Part 25 ships.
9. **File the Madhya Pradesh policy registration and apply to a Jabalpur incubator** once DPIIT recognition arrives.
10. **Apply to Microsoft for Startups** just before the first large backfill.
11. **Apply to FinTech Sandbox** if FinLit has two or more co-founders.
12. **Subscribe to the Claude for Startups newsletter and watch for SEBI TechSprint 2027.**
