# Zero-cost global news routes for FinLit Ventures (replacing a paid news API), as of 6 December 2026

Scope: every free route by which finlitventures.com (Indian stock and mutual fund research for retail investors; one small AWS EC2 server behind Cloudflare; an existing Cloudflare Worker relay; zero budget) can get global news that it may lawfully show to users, including paying users. The aim is to replace NewsAPI.ai at $150/month without losing coverage or quality. The site needs a world news desk with story clustering and "how this reaches India" impact cards.

This builds on `research_notes/Global news and markets intelligence/global_news_sources.md`. Facts already settled there are not repeated, only referenced:
- GDELT's licence allows commercial use and redistribution with a citation.
- Fed, ECB, BoE, BoJ, RBI, SEBI, PIB, USTR, OFAC and SEC feeds work.
- Google News RSS terms are non-commercial.
- NewsAPI.org, GNews free and Mediastack free tiers are non-commercial.

How the tests were run:
- Provider pages and terms were fetched on 2026-12-06 (about 19:00–19:20 UTC).
- About 90 feed and API URLs were fetched directly from this research sandbox with curl. The sandbox uses a shared cloud egress IP that differs from the production EC2 IP. A 403 or 429 here is a warning sign, not proof that production will see the same.
- No sign-ups, keys or payments were used.
- "Direct fetch 2026-12-06" marks a first-hand observation.

---

## 1. Free API tiers: which allow commercial display (requests/day, articles per request, delay, history, display rights, attribution)

### Takeaway
Only three free API tiers clearly allow commercial use:
- **Currents API:** 250 requests/day, 20 results each, 30 days of history, no plan delay. Commercial use is allowed "with attribution and a link to the original article". AI summaries or republished text need separate terms.
- **Newscatcher:** 10,000 free credits every 30 days, last 30 days of news. The plan table lists "Commercial data rights" on Free, but not "Redistribution and resale".
- **World News API:** 50 points/day, 1 month of history, backlink required. Its terms forbid storing data beyond a 1-hour cache, and even that needs written permission. That makes it unusable as a stored news desk.

Every other free tier checked is personal, testing or non-commercial, is premium-only for news, or has been retired:
- NewsData.io free: "testing & personal projects", 12-hour delay. Its licence is for personal or internal business use.
- NewsAPI.ai free: evaluation only, "even indirectly" no commercial value.
- GNews free, Webz.io News API Lite, Finnhub (all listed plans personal), Alpha Vantage `NEWS_SENTIMENT` (premium), APITube free ("development and testing", 12-hour delay), Kagi News data (CC BY-NC).
- Bing Search APIs: retired 11 August 2025.
- Brave: the free tier became $5/month of metered credits, the terms ban caching or building a database of results, and a card is needed.

A free API can therefore be at most a supplement (Currents plus Newscatcher). The zero-cost desk has to rest on GDELT plus official and open-licence sources.

### Cited Findings
**Currents API (best free commercial terms found)**
- Key facts table ("Last updated: 27 October 2026"):
  - Free: $0, 250 requests/day, 20 results per request, 30 days of search history, 7-day max date span per search.
  - Builder: $69/month, 2,500/day, 50 results, 6 months of history.
  - Professional: $150/month, 10,000/day, 100 results, 1 year.
  - Scale: $300/month, 20,000/day, 200 results, 1 year.
  - Requests reset at 00:00 UTC. Coverage is 34 languages — [Currents pricing](https://currentsapi.services/en/product/price)
- "Commercial use: every self-service plan, including Free, allows commercial use with attribution and a link to the original article. AI summaries or republication of article text need separate terms." "Redistribution, republication, OEM use, or long-term archival use may require separate terms." "If you plan to show AI summaries to customers, republish articles, keep a long-term archive … scope it with us before launch." — [Currents pricing](https://currentsapi.services/en/product/price)
- "Newly indexed stories are available to all account tiers without an artificial plan delay." — [Currents pricing](https://currentsapi.services/en/product/price)
- `currentsapi.services/en/terms` returned 404 on direct fetch 2026-12-06, so no separate ToS was read.

**Newscatcher**
- Free: "$0 / month — 10,000 free credits every 30 days". The News API covers the "Last 30 days of news, Metadata, summary and snippet, 1 call per second". Its Terms column reads "Commercial data rights, Self-serve support".
- Pay-as-you-go starts at $25 for 25,000 credits, valid 12 months.
- Only Enterprise lists "Redistribution and resale" and "News back to 2019, Entities, sentiment, translations" — [Newscatcher pricing](https://www.newscatcherapi.com/pricing)
- The credit cost per call was not shown in the page text (see Gaps).

**World News API (worldnewsapi.com)**
- Free plan: "50 points a day, about 45 searches of 10 results". It "covers the last month of news at 1 request per second and asks for a backlink to worldnewsapi.com". There is no SLA, no card is needed, and `/retrieve-front-page` "is not available on the free plan".
- Paid plans: Reporter $39, Journalist $379, Editor $1,779 a month — [World News API pricing](https://worldnewsapi.com/pricing/)
- Terms:
  - "You may not scrape the World News API or in any way attempt to copy or store the information it provides, including any derived, hashed, or transformed data. With prior written permission … you may cache user-requested data … (for a maximum of 1 hour)."
  - You "cannot use World News API data to create a site or application meant to provide the same experience as World News API" — [World News API terms](https://worldnewsapi.com/terms/)

**NewsData.io (Indian company; Algodom Media LLP / Bytesview)**
- Pricing page, Free tier: "For testing & personal projects – $0/month – 200 API credits per day – Access to past 48 hours – Data delayed by 12 hours – 1–10* articles per credit – Crypto & Market news included". No card required — [NewsData.io pricing](https://newsdata.io/pricing)
- Terms:
  - The licence is "solely to implement, integrate and use the NewsData.io/Bytesview Services for personal or internal business purposes".
  - Attribution is required: "you shall agree to display an attribution to NewsData.io API alongside any implementation or display… preferably … a hyperlink to https://www.newsdata.io with the text 'Powered by NewsData.io API'".
  - Third-party content: "NewsData.io is a data aggregator and doesn't have the right to authorise any user to use the data" — [NewsData.io terms](https://newsdata.io/terms)
- Conflict: third-party comparisons and a NewsData.io blog post (per search summary) claim the free tier allows commercial use. Parallel.ai's own table says commercial terms for the free plan "aren't stated" — [Parallel.ai: best free news APIs 2026](https://parallel.ai/articles/best-free-news-api). The vendor's own pricing ("personal projects") and terms ("personal or internal business purposes") are the authoritative reading.

**NewsAPI.ai / Event Registry**
- Free: "2,000 tokens, one time", not renewing — [NewsAPI.ai plans](https://newsapi.ai/plans)
- Terms §3 "Free Access": "intended solely for evaluation and testing. It may not be used for any project, research, or application that produces commercial or institutional value, even indirectly." It is limited to "content published in the last 30 days". Registration needs "a valid company or academic email address".
- Paid plans may display "article headlines, short excerpts, source names, publication dates, thumbnail images, and links", and "Attribution to us is not required" — [NewsAPI.ai terms](https://newsapi.ai/terms)

**TheNewsAPI.com**
- Pricing page: Free $0, 25 requests/day, 3 articles per request; Basic $19 (2,500/day, 25 articles); Standard $49 (10,000/day, 50); Pro $79 (25,000/day, 100).
- The page says nothing on commercial use or attribution for Free — [TheNewsAPI pricing](https://www.thenewsapi.com/pricing)
- Conflict: third-party lists give the free tier as 100 requests/day — [Parallel.ai](https://parallel.ai/articles/best-free-news-api)
- `/terms` and `/terms-of-service` both returned 404 on direct fetch 2026-12-06, so the terms could not be read.

**Marketaux**
- Pricing page fetched: Free $0, "25 requests daily, 3 articles / news request", "200,000+ entities, 5,000+ news sources, 80+ global markets, 30+ languages" — [Marketaux pricing](https://www.marketaux.com/pricing)
- Conflict: a search snippet of the same page says "100 requests daily" — [search summary of marketaux.com/pricing](https://marketaux.com/pricing)
- Its terms (`/tos`, `/terms`, `/terms-of-service`) were not retrieved: they returned 404 or were not found.

**Finnhub**
- Terms: "All plan listed on Finnhub website is strictly for personal use unless explicitly stated otherwise." You do not qualify for personal plans if "you are using this data for your business or registering under your business name". Redistribution of "data or derived results" needs "written approval from Finnhub" — [Finnhub terms](https://finnhub.io/terms-of-service)

**Alpha Vantage**
- The `NEWS_SENTIMENT` docs say: "💡 Tip: this is a premium API function". The function is "Powered by data from the GDELT Project" — [Alpha Vantage docs](https://www.alphavantage.co/documentation/)
- The free key gives "25 API requests per day" — [Alpha Vantage support](https://www.alphavantage.co/support/). The docs say premium is "for your personal use. For commercial use, please contact sales" — [Alpha Vantage docs](https://www.alphavantage.co/documentation/)

**Webz.io**
- The Free News API Lite terms (revised 12 March 2025): "You may use the Data Derivatives for non-commercial use" — [Webz.io terms](https://webz.io/terms)

**APITube**
- Free: "$0/month, 100 requests/day. For development and testing." It gives 10 articles per request at "10 requests per minute", and "Articles arrive with a 12-hour delay".
- The $199/month tier (150,000 requests/month) is labelled "For production and commercial projects" — [APITube pricing](https://apitube.io/pricing)

**GNews (confirmed)**
- "If you do not hold an active paid subscription (including while on the Free plan…), your license to use the API is limited to personal, academic, evaluation, and other non-commercial use." — [GNews terms](https://gnews.io/terms)

**Perigon**
- Paid tiers are known from the earlier notes. The old terms URL returned 410. The current legal page text fetched did not state free-plan commercial rights — [Perigon terms](https://www.perigon.io/terms)

**Bing News**
- "Public Bing Search and Bing Custom Search APIs were retired on 11th August 2025." — [Microsoft Learn: Bing Search APIs](https://learn.microsoft.com/en-us/bing/search-apis/)

**Brave Search API**
- The Search plan is "$5.00 per 1,000 requests" with "$5 every month" of free credits, 50 requests per second. News is included. "A credit card is required to subscribe" — [Brave API pricing](https://api-dashboard.search.brave.com/documentation/pricing)
- An implicator.ai report (June 2026) says Brave dropped its free tier in February 2026 in favour of these credits (roughly 1,000 queries) — [implicator.ai](https://www.implicator.ai/brave-drops-free-search-api-tier-puts-all-developers-on-metered-billing/)
- Brave terms: the customer shall not "store, cache, or create a database of Search Results, in whole or in part, other than transient storage". Attribution is optional ("POWERED BY BRAVE" plus logo if used) — [Brave API terms](https://api-dashboard.search.brave.com/terms-of-service)

**Mojeek**
- No free tier. Startup is £2 per 1,000 requests (5 queries/second, 100,000/day, 1-hour cache); Business is £3 per 1,000.
- "Yes, you can use our Search API for commercial reasons"; "We don't require attribution" — [Mojeek Search API](https://www.mojeek.com/services/search/web-search-api/)

**Kagi**
- Search and Enrichment APIs (including the "TinyGem (news)" index) are "Commercial" and pay-per-use; the only "Free" item listed is Kagi Small Web — [Kagi API overview](https://help.kagi.com/kagi/api/overview.html)
- Kagi News data is "licensed under CC BY-NC 4.0"; commercial use "requires a separate agreement" — [Kagi News API docs (search summary)](https://news.kagi.com/api-docs)

**DuckDuckGo**
- Direct fetch 2026-12-06: `api.duckduckgo.com/?q=reserve+bank+of+india&format=json` returned 200 with an Instant Answer abstract, not news items. No official DuckDuckGo news API was found — [DDG Instant Answer API](https://api.duckduckgo.com/?q=reserve+bank+of+india&format=json)

### Inferences
- **Free API role:** Currents Free (250 requests/day × 20 results = up to 5,000 article records/day, commercial display allowed with link-out) is the only API that can lawfully feed displayed headline + link + source cards at zero cost.
  - Polling every 6 minutes uses 240 requests/day.
  - Its rule against long-term archival without separate terms suggests keeping Currents items for a rolling window only, for example 30 days.
- **Newscatcher Free** (10,000 credits per 30 days) is a good daily "top 100 global business stories" pull if a call costs 1 credit. Its pricing page shows commercial data rights but not redistribution, so show headline + link and keep its summary internal.
- **NewsData.io free** stays useful only for internal discovery or tagging (AI tags, sentiment), given its own "personal projects" label and 12-hour delay. If FinLit wants it on public pages, email NewsData.io for written confirmation and show "Powered by NewsData.io API".
- **World News API, Brave and Kagi** are effectively excluded for a stored, clustered desk: no storage, metered with a card, and non-commercial respectively.

### Gaps
- Currents' full ToS page (404), Newscatcher's credit cost per News API call, TheNewsAPI's and Marketaux's ToS, and Perigon's free-plan rights were not retrieved.
- Currents and Newscatcher free-tier daily article volume at India-plus-global scope was not measured, because no keys were used.
- Whether Currents accepts sign-up from an Indian startup without a card was not checked.

---

## 2. GDELT in depth as the primary free firehose

### Takeaway
On the sandbox's shared IP the DOC 2.0 API is too throttled to be the backbone. Five of the seven DOC-API article, timeline and tone calls made on 2026-12-06 (spaced 6–20 s apart) returned 429; only one TimelineVol call and the Context 2.0 API answered. The 429 body tells high-traffic users to switch to the ngrams dataset.

The reliable free backbone is the **15-minute GDELT 2.0 bulk files**. The English GKG for 19:15 UTC on 2026-12-06 was 2.1 MB zipped, 504 articles, and every row carried `<PAGE_TITLE>`. Each row also has its URL, source domain, themes, locations, organisations and tone. Add the translingual GKG (6.4 MB zipped per 15 minutes) for 65 machine-translated languages.

Filter on ECON_/EPU_/WB_ themes and India or watch-list locations, then cluster locally. The DOC API becomes an occasional enrichment call (≤1 per 5 s, ideally ≤1 per minute). Do not use these as primary feeds:
- Web NGrams 3.0: 27 MB per minute.
- Global Frontpage Graph: hourly files were empty on 6 December.
- GEG: its directory is a "placeholder".

BigQuery's sandbox (1 TiB of queries a month, no card) can be used for history and backfill.

### Cited Findings
**DOC 2.0 API (behaviour and limits)**
- Modes: ArtList, ArtGallery, TimelineVol, TimelineVolRaw, TimelineTone, TimelineLang, TimelineSourceCountry, ToneChart.
- Operators: `sourcecountry:`, `sourcelang:`, `theme:`, `domain:`, `domainis:`, `tone<`, `toneabs`, `near`, `repeat`.
- MAXRECORDS goes up to 250. The default window is 3 months and the minimum TIMESPAN is 15 minutes.
- Output: JSON, CSV, RSS and JSONFeed — [GDELT blog: DOC 2.0 API](https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/)
- Direct fetch 2026-12-06, sequential calls with 6 s and then 20 s gaps:
  - Returned 429: `artlist` (theme:ECON_INFLATION sourcecountry:india), `artlist` (tariff sourcelang:english), `tonechart`, `format=rss`, and `sourcelang:hindi theme:ECON_STOCKMARKET`.
  - Returned 200: `timelinevol` for "red sea" shipping, 46 hourly points over 7 days.
  - Body of the 429: "Please limit requests to one every 5 seconds or contact kalev.leetaru5@gmail.com for larger queries. All high-traffic users should switch to our ngrams dataset" — [GDELT DOC API](https://api.gdeltproject.org/api/v2/doc/doc?query=%22red%20sea%22%20shipping&mode=timelinevol&timespan=7d&format=json)
- Context 2.0 API, direct fetch 2026-12-06: `api/v2/context/context?query="export controls"&mode=artlist&maxrecords=20&timespan=24h&format=json` returned 200 with 10 articles. Fields: `url, title, seendate, socialimage, domain, language, isquote, sentence, context`. The sentence and context fields are verbatim publisher text, so use them internally only — [GDELT Context API](https://api.gdeltproject.org/api/v2/context/context?query=%22export%20controls%22&mode=artlist&maxrecords=20&timespan=24h&format=json)
- GEO 2.0 API (`api/v2/geo/geo`): 404 on direct fetch 2026-12-06.

**15-minute bulk files (recommended primary)**
- Direct fetch 2026-12-06, `lastupdate.txt` (English) for the 19:15 UTC slice:
  - Events `export.CSV.zip`: 32,102 bytes.
  - `mentions.CSV.zip`: 44,589 bytes.
  - `gkg.csv.zip`: 2,114,156 bytes.
  - The file was empty on three tries earlier in the day per the prior notes, but worked now — [GDELT lastupdate.txt](https://data.gdeltproject.org/gdeltv2/lastupdate.txt)
- Translation manifest at 19:00 UTC: GKG 6,387,425 bytes zipped — [lastupdate-translation.txt](https://data.gdeltproject.org/gdeltv2/lastupdate-translation.txt)
- Parsing the 19:15 English GKG (direct fetch 2026-12-06):
  - 504 rows, 6.57 MB unzipped. All 504 rows had `<PAGE_TITLE>` in the Extras field.
  - 130 unique source domains. Top domains: thegazette.com 18, indiatimes.com 16, aol.co.uk 16, manchestereveningnews.co.uk 14, rediff.com 12.
  - 74 rows located in India; 103 rows with an ECON_ theme.
  - Example row: thehindu.com, "Triple threat: On growth and a trifecta of challenges", theme ECON_CENTRALBANK — [GKG file](http://data.gdeltproject.org/gdeltv2/20261206191500.gkg.csv.zip)
- Licence: GDELT data is free for "unlimited and unrestricted use for any academic, commercial, or governmental use", including redistribution, if GDELT is cited and linked — [GDELT About](https://www.gdeltproject.org/about.html)

**GKG theme taxonomy (filters for a markets desk)**
- The official lookup `LOOKUP-GKGTHEMES.TXT` (2,044,449 bytes, direct fetch 2026-12-06) lists 59,315 themes with their frequency.
  - Counts by prefix: ECON_ 512; WB_ 1,872; TAX_ 55,995; EPU_ 58; ENV_ 22; SOC_ 105; CRISISLEX 21.
  - Most frequent ECON_ themes: ECON_STOCKMARKET, ECON_WORLDCURRENCIES, ECON_TAXATION, ECON_ENTREPRENEURSHIP, ECON_DEBT, ECON_HOUSING_PRICES, ECON_CENTRALBANK, ECON_INTEREST_RATES, ECON_INFLATION, ECON_OILPRICE, ECON_CURRENCY_EXCHANGE_RATE, ECON_SUBSIDIES, ECON_BUDGET_DEFICIT, ECON_WORLDCURRENCIES_YUAN/YEN, ECON_BOYCOTT, ECON_BANKRUPTCY, ECON_FREETRADE, ECON_MONOPOLY, ECON_TRADE_DISPUTE.
  - Other useful themes: EPU_POLICY, EPU_ECONOMY, EPU_CATS_MONETARY_POLICY, EPU_CATS_REGULATION, EPU_CATS_TAXES, EPU_UNCERTAINTY, TAX_ECON_PRICE, ENV_OIL, SANCTIONS, WB_332_CAPITAL_MARKETS, WB_450_DEBT, WB_1920_FINANCIAL_SECTOR_DEVELOPMENT — [GDELT GKG themes lookup](https://data.gdeltproject.org/api/v2/guides/LOOKUP-GKGTHEMES.TXT)
- World Bank taxonomy themes follow the pattern "WB_1234_XYZ" (numeric id plus label) — [GDELT blog: World Bank taxonomy in GKG](https://blog.gdeltproject.org/world-bank-group-topical-taxonomy-now-in-gkg/); [GDELT Nov 2021 themes lookup](https://blog.gdeltproject.org/new-november-2021-gkg-2-0-themes-lookup/)

**Web News NGrams 3.0**
- A realtime dataset "updated each minute" covering "all 152 languages GDELT currently monitors". Files are `https://data.gdeltproject.org/gdeltv3/webngrams/YYYYMMDDHHMMSS.webngrams.json.gz`.
- Fields: `date, ngram, lang, type, pos, pre, post, url`. There is no title; GDELT says to join with the GDELT Article List.
- History from 1 January 2020. In BigQuery as `gdelt-bq.gdeltv2.webngrams`. There is "a high level of duplicate URLs" — [GDELT blog: Web NGrams 3.0](https://blog.gdeltproject.org/announcing-the-new-web-news-ngrams-3-0-dataset/)
- Direct fetch 2026-12-06: the 18:47 UTC one-minute file was 27,085,574 bytes zipped with 1,094,041 records. At that rate a full day is about 39 GB zipped (27 MB × 1,440).
- The GDELT Article List (`gdeltv3/gal/…gal.json.gz`) returned 404 at the guessed URL.

**Global Frontpage Graph (GFG) and Global Entity Graph (GEG)**
- At launch (2018), GFG scanned about 50,000 news homepages every hour and recorded every link and its position. It is in BigQuery as `gdelt-bq.gdeltv2.gfg_partitioned` — [GDELT blog: GFG launch (search summary)](https://blog.gdeltproject.org/?p=4561); [GDELT blog: first look at GFG in BigQuery](https://blog.gdeltproject.org/first-look-three-weeks-global-frontpage-graph-bigquery/)
- Direct fetch 2026-12-06: the GFG `lastupdate.txt` pointed to `20261206180000.LINKS.TXT.gz` of 45 bytes. The 17:00 and 12:00 UTC files were also 45 bytes (0 lines), and the 06:00 UTC file had only 3,131 lines (82,721 bytes). GFG is currently degraded, near empty — [GFG lastupdate](https://data.gdeltproject.org/gdeltv3/gfg/alpha/lastupdate.txt)
- GEG (Google Cloud NL API entities) launched with about 11.3 billion entity annotations from a sample of 103 million English articles. It is in BigQuery as `gdelt-bq.gdeltv2.geg_gcnlapi` — [GDELT blog: GEG](https://blog.gdeltproject.org/?p=7992); [GDELT blog: GEG neural sentiment](https://blog.gdeltproject.org/announcing-the-global-entity-graph-geg-neural-sentiment-dataset/). Direct fetch 2026-12-06: `data.gdeltproject.org/gdeltv3/geg_gcnlapi/` returns the single word "placeholder".

**Television**
- The TV 2.0 API uses the Internet Archive's Television News Archive. It searches closed captions in 15-second clips: "more than two million hours of television news … from 163 distinct stations spanning July 2009" onwards, with "semantics identical to the 2.0 DOC API" — [GDELT blog: TV 2.0 API](https://blog.gdeltproject.org/gdelt-2-0-television-api-debuts/)
- Direct fetch 2026-12-06: `api/v2/tv/tv?query=tariffs station:CNN&mode=timelinevol&timespan=7d&format=json` returned 200 with `{}` (empty). Its current station coverage is unverified.

**BigQuery (free route to GDELT)**
- The BigQuery sandbox needs no credit card or billing account. It gives "the same free compute limit as the BigQuery free tier of 1 TiB of processed query data each month" and "a lifetime limit of 10 GiB of storage. This quota is not refunded upon data deletion".
- Tables "automatically expire after 60 days".
- Not supported: streaming, DML, continuous queries and the Data Transfer Service — [Google: BigQuery sandbox](https://docs.cloud.google.com/bigquery/docs/sandbox)
- GDELT tables are day-partitioned. Filter on `_PARTITIONTIME` so a query reads only the days it needs — [GDELT blog: partitioned BigQuery tables](https://blog.gdeltproject.org/announcing-partitioned-gdelt-bigquery-tables/). Table decorators also cut cost — [GDELT blog: table decorators](https://blog.gdeltproject.org/?p=3185)

### Inferences
**Primary pipeline (fits one EC2):**
1. Every 15 minutes, read `lastupdate.txt` and `lastupdate-translation.txt`.
2. Download the two GKG zips (about 2 + 6.4 MB; roughly 820 MB/day zipped combined at these sizes) and stream-parse them.
3. Keep only rows that pass all three filters:
   - a theme whitelist (ECON_*, EPU_CATS_MONETARY_POLICY, SANCTIONS, ENV_OIL, TAX_ECON_PRICE, WB_332/450/1920, trade and tariff themes);
   - a watch-list on locations (countries and India) or organisations;
   - a domain whitelist.
4. Store URL, PAGE_TITLE, domain, date, themes, locations, organisations and tone, then delete the raw zip.
5. The Sunday-evening sample (504 English rows per 15 minutes) suggests about 50,000 English articles/day before filtering. Weekday volume is likely higher (unmeasured).

**Quality filtering:**
- Build a domain allow-list, for example 300–800 domains (wires, majors, Indian business press, regional outlets). Use GKG's source domain field and drop content farms; the top domains in the sample included aol.co.uk and cedarnews.net.
- Require at least 2 distinct domains before a cluster is promoted to the desk.

**Dedup:** canonicalise URLs, hash normalised titles, and treat translingual rows as separate-language versions linked to the same cluster.

**DOC API:** use only for low-frequency enrichment, for example one TimelineVol or ToneChart per active story every 15–60 minutes. Run it from EC2 (not the Cloudflare Worker, whose shared egress is likely to hit 429), keep ≥5 s between calls, and back off on 429.

**Display:** GDELT gives title + URL + domain. Show those with "Source: [domain] · via GDELT". Never show the Context API's `sentence` or `context` text, because it is verbatim publisher text.

**BigQuery:** use the sandbox for monthly backfills and history ("how did coverage of X evolve"), never per-minute polling. Always select few columns and filter on `_PARTITIONTIME`.

**Do not plan on:**
- GFG for "front-page prominence" (degraded).
- GEG (stale).
- Web NGrams 3.0 bulk (39 GB/day) on the EC2 box.

### Gaps
- Bytes scanned per day of the GKG partitioned table in BigQuery were not measured, so the share of the 1 TiB allowance per daily query is unknown.
- The list of GDELT's 65 translated languages (which Indic languages are included) was not retrieved.
- The current GDELT Article List URL pattern was not found.
- Whether the production EC2 IP gets fewer 429s than the sandbox is untested.
- Weekday GKG volume was not measured.

---

## 3. Other free corpora and open-licence publishers

### Takeaway
- **Usable at zero cost and lawful to show:**
  - Wikipedia "Current events" daily pages (CC BY-SA 4.0, commercial use allowed). These are hand-curated, cite sources, and are available by API.
  - Wikidata (CC0) for entity resolution.
  - The Conversation (CC BY-ND, republish free and unedited, with its tracking pixel).
  - Global Voices (CC BY, any use including commercial).
- **Wikinews** has been read-only since 4 May 2026 and is useless for new news.
- **CC-NEWS** runs about 3–4 hours behind with full copyrighted text, and Common Crawl's terms push rights questions to the user. It is internal analytics only.
- **Kagi News** is CC BY-NC (non-commercial).
- **Hacker News and OpenAlex** are not news-desk sources.

### Cited Findings
**Wikipedia Current events**
- Direct fetch 2026-12-06: `en.wikipedia.org/w/api.php?action=parse&page=Portal:Current_events/2026_December_5&prop=wikitext` returned 200. The wikitext lists categorised events, for example "Armed conflicts and attacks … Reko Diq Mine attack … Balochistan…". Each item carries a source link such as "(BBC News)" — [Wikipedia API: Current events 5 Dec 2026](https://en.wikipedia.org/w/api.php?action=parse&page=Portal:Current_events/2026_December_5&prop=wikitext&format=json&formatversion=2)
- Wikimedia Terms of Use: contributed text is licensed "under: Creative Commons Attribution-ShareAlike 4.0 International License ('CC BY-SA 4.0')", and "these licenses do allow commercial uses" — [Wikimedia Terms of Use](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use)
- Bots must send an informative User-Agent with contact details, "or they may be blocked without notice". Example format: `CoolBot/0.0 (https://example.org/coolbot/; coolbot@example.org)` — [Wikimedia User-Agent Policy](https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy)

**Wikidata**
- "Wikidata requires a CC0 license, which is equivalent to public domain" for structured data — [Wikidata: Licensing](https://www.wikidata.org/wiki/Wikidata:Licensing)

**Wikinews (closed)**
- The main page says "Wikinews is closed – Wikinews has been made read-only", and all editions would "transition to read-only mode" on May 4. Text from 16 December 2024 is CC BY 4.0; text from 25 September 2005 to 15 December 2024 is CC BY 2.5 — [Wikinews Main Page](https://en.wikinews.org/wiki/Main_Page)
- The WMF announced the closure on 30 March 2026, and the sites went read-only on 4 May 2026 — [AlternativeTo](https://alternativeto.net/news/2026/5/wikimedia-foundation-closes-all-wikinews-editions-after-21-years/); [The Signpost](https://signpost.news/2026-05-22/Special_report)
- Direct fetch 2026-12-06: the Wikinews Atom NewsFeed URL returned 404.

**Common Crawl CC-NEWS**
- Direct fetch 2026-12-06 at 19:11 UTC: `CC-NEWS/2026/12/warc.paths.gz` listed files up to `CC-NEWS-20261206152854-00204.warc.gz`. That is roughly a 3.7-hour lag and 204 WARC files in the first 6 days of the month — [CC-NEWS paths](https://data.commoncrawl.org/crawl-data/CC-NEWS/2026/12/warc.paths.gz)
- Terms of Use: Common Crawl grants a "limited, non-assignable, non-transferable, non-sublicensable, non-exclusive" licence to the Service. "Crawled Content … may be subject to separate terms". "BY USING THE CRAWLED CONTENT, YOU AGREE TO RESPECT THE COPYRIGHTS AND OTHER APPLICABLE RIGHTS OF THIRD PARTIES". Common Crawl "strongly recommends that you obtain the advice of legal counsel before making any use, including commercial use" — [Common Crawl Terms of Use](https://commoncrawl.org/terms-of-use)

**Open-licence publishers (lawful to republish)**
- The Conversation: "We … publish all our work under a Creative Commons — Attribution/No Derivatives license … you can republish our articles online or in print for free". You "can't edit our material", "must use our page view counter" (a 1×1 pixel), and must check image rights — [The Conversation republishing guidelines](https://theconversation.com/republishing-guidelines). Direct fetch 2026-12-06: the global Atom feed `theconversation.com/global/articles.atom` returned 200 with 50 entries, newest 2026-12-05.
- Global Voices: "all content created by Global Voices is published under a Creative Commons Attribution-Only license", so anyone may "Adapt … for any purpose, even commercially" with attribution and a link to the licence — [Global Voices attribution policy](https://globalvoices.org/about/global-voices-attribution-policy/). Direct fetch 2026-12-06: `globalvoices.org/feed/` returned 200 with 15 items, newest 2026-12-06.
- Kagi News: data "licensed under CC BY-NC 4.0"; "can be used free of charge (with attribution and for non-commercial use)"; "Commercial use requires a separate agreement" — [Kagi News API docs (search summary)](https://news.kagi.com/api-docs); [kite-public (search summary)](https://awesome.ecosyste.ms/projects/github.com%2Fkagisearch%2Fkite-public)

**Not a fit**
- Hacker News: direct fetch 2026-12-06, `hacker-news.firebaseio.com/v0/topstories.json` returned 500 story IDs. It is a technology link community, not a world or markets desk source — [HN API](https://hacker-news.firebaseio.com/v0/topstories.json)
- OpenAlex (scholarly works) and the Internet Archive Wayback Machine were not researched further. Neither supplies current news. The IA's TV News Archive is reachable through GDELT's TV API (Section 2).

### Inferences
- Wikipedia Current events is a high-quality, human-curated daily "what happened" list with sources. Use it as a clustering seed and fact-check layer. Paraphrased facts are free; reusing its wording requires CC BY-SA attribution and share-alike. FinLit's one-liners should therefore be written fresh, with a "see Wikipedia: Current events" link where used. It lags real time by hours.
- The Conversation and Global Voices give FinLit full-text explainer or analysis articles that can legally be republished in full (unedited for The Conversation). They are useful as "background reading" under impact cards.
- CC-NEWS is a free training corpus for an in-house sector and theme classifier, never display.

### Gaps
- The update latency of Wikipedia Current events pages through the day was not measured.
- The Internet Archive's terms for automated news use were not reviewed.

---

## 4. Press-release wires, company IR, SEC EDGAR, NSE/BSE

### Takeaway
- **Primary filings and exchange notices are the clean free route:**
  - SEC 8-K Atom (40 entries), EDGAR full-text search (JSON, no key) and SEC press RSS (25 items) all worked with a declared User-Agent. US federal works are public domain.
  - NSE announcements and circulars RSS, and the BSE notices XML (42 items), worked. BSE's announcements API was 403.
- **PR Newswire** RSS works (20 items per feed, current), but its site terms bar reproducing, republishing or redistributing others' content without the owner's approval. Treat it as headline + link only.
- **Blocked or dead from a cloud IP:**
  - Business Wire: the old RSS channel is "deactivated by the administrator", and the site returns 403.
  - GlobeNewswire: 403.
  - ACCESS Newswire: 403.
  - EIN Presswire: "RSS expired".
  - Indian wires: PRN India RSS and Newsvoir RSS return 404.

### Cited Findings
**SEC EDGAR (direct fetch 2026-12-06, UA "Name email")**
- `browse-edgar?action=getcurrent&type=8-K&count=40&output=atom`: 200, 40 entries, newest 2026-12-06T14:04 ET — [SEC 8-K current feed](https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=8-K&count=40&output=atom)
- `efts.sec.gov/LATEST/search-index?q="tariff"&forms=8-K&dateRange=custom&startdt=2026-12-01&enddt=2026-12-06`: 200 JSON, 45 hits. Examples: Lands' End (LE), Build-A-Bear (BBW) and Genesco (GCO), all 8-Ks dated 2026-12-03 — [EDGAR full-text search](https://efts.sec.gov/LATEST/search-index?q=%22tariff%22&forms=8-K&dateRange=custom&startdt=2026-12-01&enddt=2026-12-06)
- `sec.gov/news/pressreleases.rss`: 200, 25 items, newest 2026-12-04 — [SEC press releases RSS](https://www.sec.gov/news/pressreleases.rss)
- From the prior notes: maximum 10 requests/second and a declared UA are required; 17 U.S.C. §105 applies — [SEC: accessing EDGAR data](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)

**Indian exchanges (direct fetch 2026-12-06)**
- NSE `Circulars.xml`: 200, 24 items, dated 4 Dec 2026 — [NSE circulars RSS](https://nsearchives.nseindia.com/content/RSS/Circulars.xml). `Online_announcements.xml` worked per the prior notes.
- BSE `data/xml/notices.xml`: 200, 42 items, newest 4 Dec 2026 17:31 GMT — [BSE notices XML](https://www.bseindia.com/data/xml/notices.xml)
- BSE `api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData`: 403 from the sandbox.
- `nseindia.com/terms-of-use` returned 404, so the NSE website terms were not read.

**PR Newswire**
- Direct fetch 2026-12-06:
  - `prnewswire.com/rss/news-releases-list.rss`: 200, 20 items, newest 18:55 UTC.
  - `…/financial-services-latest-news-list.rss`: 200, 20 items.
  - `prnewswire.com/in/rss/news-releases-list.rss`: 404 — [PRN RSS list](https://www.prnewswire.com/rss/)
- Terms of use: users may not "other than as explicitly stated herein or as posted elsewhere on the Site, reproduce, distribute, 'frame,' 'mirror,' 'scrape,' republish or retransmit information". Also: "You agree not to republish, upload, post, transmit, train a machine learning or artificial intelligence (AI) system, or distribute information or content submitted to the Site by other users, without the prior written approval of the owner of such information or content" — [PR Newswire terms](https://www.prnewswire.com/terms-of-use/)

**GlobeNewswire**
- Direct fetch 2026-12-06: RSS (`/RssFeed/orgclass/1/...`), `/rss/list` and the terms page all returned 403 (Akamai "Access Denied").
- GlobeNewswire routes sites wanting custom or curated feeds to a media-partner programme — [GlobeNewswire media partners (search summary)](https://globenewswiresupportcenter.gcs-web.com/node/5916); [GlobeNewswire press release content](https://www.globenewswire.com/newswire-press-release-content)

**Business Wire**
- Direct fetch 2026-12-06: the legacy `feed.businesswire.com/rss/home/?rss=…` returned a channel whose description reads "The RSS channel you requested was deactivated by the administrator." `businesswire.com/rss` and `/terms-of-use` returned 403.
- A search summary says Business Wire's terms limit site use to "retrieving RSS feeds, and the reading of releases" (not verified) — [Business Wire terms (search summary)](https://www.businesswire.com/terms-of-use)

**EIN Presswire, ACCESS Newswire and Indian wires**
- EIN Presswire: direct fetch 2026-12-06, `einpresswire.com/rss/all` returned a single item "IMPORTANT NOTICE ABOUT THIS RSS FEED" linking to `/rss_expired` — [EIN Presswire RSS](https://www.einpresswire.com/rss)
- ACCESS Newswire: `accessnewswire.com/newsroom/api/rss` returned 403.
- Indian wires: `newsvoir.com/rss/rss.php` returned 404; `businesswireindia.com/rss` returned an HTML page, not RSS.

### Inferences
- **Company news:** 8-K EX-99.1 press releases on EDGAR are the same releases the wires carry, issued by the company itself, free and legally clean to link and summarise. For Indian companies, NSE and BSE announcements are the equivalent. Use filings as cluster anchors ("Company X filed an 8-K").
- **PR Newswire RSS:** show headline + "PR Newswire" + link only, labelled "Press release". Do not copy the body. Releases are issuer-authored, but PRN's terms require the owner's approval to republish.
- **Wire coverage gap:** GlobeNewswire (Nasdaq-listed issuers) and Business Wire are blocked from cloud IPs. Retest from EC2. If still blocked, EDGAR covers US listcos' material releases.

### Gaps
- NSE and BSE website terms for automated fetching and display were not retrieved.
- Indian PR wires (PRN India, Business Wire India, Newsvoir, ANI's press-release service) have no working free feed found.
- Company IR feeds were not surveyed, given the size of the universe.
- GlobeNewswire's reader and RSS terms could not be read (403).

---

## 5. Worldwide official sources: feeds, APIs and reuse terms (beyond those already known)

### Takeaway
Free, structured and legally reusable feeds that worked on 2026-12-06:
- **US Federal Register API:** JSON, no API key. Tariff, sanctions and export-control rules and notices, with a public-inspection feed of the next day's documents.
- **GOV.UK Search API and Atom feeds:** Open Government Licence v3, commercial reuse allowed with acknowledgement.
- **EU Commission Press Corner API and RSS:** CC BY 4.0.
- **RBI:** reproduction allowed "accurately and without modification" with acknowledgement.
- **Other official RSS:** SNB, Bank of Korea, WTO, UN News, EIA (Today in Energy and press), FDA press, World Bank search API (JSON) and openFDA (no key, 1,000 requests/day per IP).

Blocked from the sandbox IP: BoC, IMF, OECD, OPEC, METI, USDA (all 403); BCB (400); Bank Indonesia, egazette.gov.in and CBIC (connection failed); IEA, SARB, SAMA, IMD and MAS RSS (404).

HTML-only (poll the page): PBoC, MOFCOM, US Commerce BIS, MAS media releases, DGFT notifications, NOAA ENSO discussion and EIA's weekly petroleum report.

### Cited Findings
**US Federal Register (tariffs, sanctions, export controls; BIS and USTR rules appear here)**
- Direct fetch 2026-12-06: `federalregister.gov/api/v1/documents.json?per_page=5&order=newest&conditions[term]=tariff` returned 200 JSON with no key ("count" capped at 10,000).
  - Newest documents were dated 2026-12-07. One was an International Trade Commission notice, "Truck Bed Covers From China; Determination".
  - `public-inspection-documents/current.json` returned 109 documents — [Federal Register API](https://www.federalregister.gov/api/v1/documents.json?per_page=5&order=newest&conditions%5Bterm%5D=tariff)
- The official docs say "FederalRegister.gov APIs do not require API keys" and that data comes as JSON or CSV — [Federal Register REST API (search summary)](https://www.federalregister.gov/reader-aids/developer-resources/rest-api). US federal works are not copyrighted (17 U.S.C. §105, prior notes).

**GOV.UK**
- Direct fetch 2026-12-06:
  - `gov.uk/api/search.json?filter_organisations=hm-treasury&order=-public_timestamp` returned 200, total 9,943, newest "Chancellor ends 'decades-long injustice' for former miners…" (2026-12-04).
  - `gov.uk/search/news-and-communications.atom` returned 200, 20 entries, newest 2026-12-06 — [GOV.UK search API](https://www.gov.uk/api/search.json?filter_organisations=hm-treasury&order=-public_timestamp&count=5)
- Content API: "You do not need to seek permission or sign any agreements to use this API." Content is "available under the Open Government Licence v3.0" — [GOV.UK Content API](https://content-api.publishing.service.gov.uk/)
- OGL v3: you may "exploit the Information commercially and non-commercially … including it in your own product or application". You must acknowledge the source and, where possible, link to the licence — [Open Government Licence v3](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/)

**EU Commission**
- Direct fetch 2026-12-06:
  - `ec.europa.eu/commission/presscorner/api/search?language=en&pagesize=5` returned 200 JSON with totalNumber 131,607. The newest item was SPEECH/26/2708 of 2026-12-04.
  - `/presscorner/api/rss?language=en` returned 200 with 10 items — [EU Press Corner API](https://ec.europa.eu/commission/presscorner/api/search?language=en&pagesize=5)
- "Content owned by the EU on this website is licensed under the Creative Commons Attribution 4.0 International (CC BY 4.0) licence", under the Commission Decision of 12 December 2011 on reuse. Logos and trade marks are excluded — [European Commission legal notice](https://commission.europa.eu/legal-notice_en)

**India**
- RBI: "The material featured on this website may be reproduced accurately and without modification, subject to appropriate acknowledgement of the RBI as the source." Third-party material is excluded, and reproduction is not to be construed as endorsement — [RBI disclaimer](https://www.rbi.org.in/Scripts/Disclaimer.aspx). Direct fetch 2026-12-06: `notifications_rss.xml` returned 10 items, newest 4 Dec 2026 17:40.
- SEBI: `sebirss.xml` returned 30 items on direct fetch 2026-12-06 — [SEBI RSS](https://www.sebi.gov.in/sebirss.xml)
- PIB: direct fetch 2026-12-06, `RssMain.aspx?ModId=6&Lang=1&Regid=3`, `Lang=2` and `Lang=23` each returned the same 8,707-byte feed of 20 items with Hindi titles. The `Lang` parameter did not change the language from the sandbox — [PIB RSS](https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3). PIB's copyright policy allows free reproduction with prominent acknowledgement (prior notes).
- DGFT: `dgft.gov.in/CP/?opt=notification` returned 200 HTML (290 KB, about 3.4 s); there is no RSS.
- Not reachable from the sandbox: CBIC (`cbic.gov.in`) and the e-Gazette (`egazette.gov.in`) failed to connect; MCA returned 403.

**Other central banks and multilaterals (direct fetch 2026-12-06)**
- Bank of Korea `news.rss?menuNo=400423`: 200, 100 items, newest 4 Dec 2026 — [BoK RSS](https://www.bok.or.kr/eng/bbs/E0000634/news.rss?menuNo=400423)
- SNB `snb.ch/public/en/rss/pressrel`: 200, 20 items, newest 2026-12-06 — [SNB RSS](https://www.snb.ch/public/en/rss/pressrel)
- RBA `rss-cb-media-releases.xml`: 200 but only 1 item (2026-11-06) — [RBA RSS](https://www.rba.gov.au/rss/rss-cb-media-releases.xml)
- WTO `latest_news_e.xml`: 200, 10 items, newest 3 Dec 2026 — [WTO RSS](https://www.wto.org/library/rss/latest_news_e.xml)
- UN News `feed/subscribe/en/news/all/rss.xml`: 200, 30 items — [UN News RSS](https://news.un.org/feed/subscribe/en/news/all/rss.xml)
- World Bank `search.worldbank.org/api/v2/news?format=json`: 200 JSON — [World Bank news API](https://search.worldbank.org/api/v2/news?format=json&rows=3&lang_exact=English). The World Bank terms page fetched says its content "is provided for informational and non-commercial purposes only, unless otherwise stated" — [World Bank terms of use for datasets](https://www.worldbank.org/en/about/legal/terms-of-use-for-datasets)
- EIA:
  - `rss/todayinenergy.xml`: 200, 15 items, newest 3 Dec 2026 — [EIA Today in Energy RSS](https://www.eia.gov/rss/todayinenergy.xml)
  - `rss/press_rss.xml`: 13 items — [EIA press RSS](https://www.eia.gov/rss/press_rss.xml)
  - The weekly petroleum status report page is HTML (200).
- FDA:
  - `…/rss-feeds/press-releases/rss.xml`: 200, 20 items — [FDA press RSS](https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/press-releases/rss.xml)
  - The warning-letters RSS URL tried returned 404.
  - openFDA `api.fda.gov/food/enforcement.json` returned 200 without a key. Limits: "With no API key: 240 requests per minute, per IP address. 1,000 requests per day, per IP address. With an API key: … 120,000 requests per day" — [openFDA authentication](https://open.fda.gov/apis/authentication/)
- NOAA CPC ENSO diagnostic discussion: 200 HTML — [NOAA CPC ENSO](https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml)
- HTML only, 200: PBoC English page ([PBoC](http://www.pbc.gov.cn/en/3688110/3688172/index.html)), MOFCOM English ([MOFCOM](http://english.mofcom.gov.cn/)), US Commerce BIS news ([BIS](https://www.bis.gov/news-updates)) and MAS media releases ([MAS](https://www.mas.gov.sg/news/media-releases)).
- Failed:
  - 403: Bank of Canada (`/content_type/press-releases/feed/` and `/feed/`), IMF (`/en/news/rss`), OECD (`/newsroom/index.xml`), METI (`/english/rss/index.xml`), USDA (`/rss/latest-releases.xml`), OPEC.
  - 400: BCB.
  - Connection failed: Bank Indonesia.
  - 404: SARB, MAS `/rss`, SAMA, IEA `/api/news/rss`, IMD.
  - HTML instead of RSS: CBRT.

### Inferences
- **Federal Register:** poll `documents.json?conditions[agencies][]=industry-and-security-bureau|trade-representative-office-of-the-united-states|international-trade-commission|foreign-assets-control-office` daily, plus `public-inspection-documents/current.json` each morning. That catches US tariffs, Section 232/301 actions, Entity List additions and OFAC rules a day early. All public domain, so full summaries are lawful.
- **GOV.UK (OGL) and EU Press Corner (CC BY 4.0):** can be summarised and even quoted in full with attribution.
- **RBI:** may be quoted verbatim but not modified. Write your own summary and link back, or quote exactly.
- **IMF, OECD, OPEC, BoC, METI and USDA:** these 403s may be AWS-wide or sandbox-specific. Fall back to:
  - the Federal Register (for USDA rules);
  - GDELT `domain:imf.org`-style filtering of coverage;
  - fetching the HTML listing page through the existing Cloudflare Worker relay. This is a different egress, but respect robots.txt.

### Gaps
- Reuse terms were not retrieved for BoK, SNB, RBA, WTO, UN News, MOFCOM, PBoC, MAS, SAMA, CBRT, BCB, SARB, Bank Indonesia, METI, IEA, OECD, IMF or OPEC.
- CBIC, e-Gazette and MCA could not be reached, so their feed formats are unknown.
- IMD press-release and monsoon bulletin URLs were not found (404s).
- The USDA and FDA warning-letter feed URLs need re-discovery.

---

## 6. Indian publisher RSS: terms, headline + link use, and partnerships

### Takeaway
Every Indian publisher RSS licence read restricts feeds to personal, non-commercial use:
- **Times Internet (ET, TOI):** explicitly forbids "displaying, hosting, aggregating … or putting to commercial use" its feeds.
- **Mint:** headlines "for their personal, noncommercial use", with a licensing contact for "greater rights".
- **BusinessLine:** "personal and non-commercial use".

The Hindu's RSS page carried no licence text. Business Standard, NDTV Profit and Moneycontrol were blocked (403/410) from the cloud IP, and Financial Express's RSS index returned 404. No free syndication programme for startups was found.

Showing Indian publishers' feed items as a desk is a contract breach (against ET and TOI explicitly), whatever the copyright position. The lawful zero-cost alternative is to link out from FinLit's own fact-based summaries, with discovery done via GDELT, which indexes these same publishers (indiatimes.com, rediff.com and thehindu.com in the sample GKG). Or ask Mint and others for written permission.

### Cited Findings
**Times Internet (ET and TOI)**
- ET RSS terms: "RSS is a free service offered by TIL to individuals for personal, non-commercial use." "ET grants permission to access and make personal use of its RSS feeds. Users should not download, modify, publish, distribute, resell, aggregate, host, or put these feeds to commercial use without the express consent of Times Internet Ltd." — [ET RSS page](https://economictimes.indiatimes.com/rss.cms)
- TOI RSS terms: "TIL forbids you from any attempts at displaying, hosting, aggregating, reselling or putting to commercial use either directly or indirectly TIL's RSS feeds or any part of the same." — [TOI RSS page](https://timesofindia.indiatimes.com/rss.cms)
- Direct fetch 2026-12-06: the ET Markets feed `1977021501.cms` returned 200 with 50 items, newest 6 Dec 2026 14:19 IST.

**Mint (HT Digital)**
- "These RSS feeds from www.livemint.com are provided solely for the purpose of allowing individuals to view headlines from www.livemint.com within newsreaders for their personal, noncommercial use. If you want to obtain greater rights to use these RSS feeds or to license content from www.livemint.com, please email paras.sharma@htdigital.in pranava.mishra@htdigital.in" — [Mint RSS page](https://www.livemint.com/rss)
- Direct fetch 2026-12-06: `livemint.com/rss/markets` returned 200 with 35 items.

**BusinessLine and The Hindu**
- BusinessLine: "The Hindu BusinessLine offers RSS feeds for personal and non-commercial use by the user." — [BusinessLine RSS page](https://www.thehindubusinessline.com/rssfeeds/)
- The Hindu's RSS page text fetched contained no licence or terms statement — [The Hindu RSS page](https://www.thehindu.com/rssfeeds/)
- Direct fetch 2026-12-06: `thehindu.com/business/Economy/feeder/default.rss` and `thehindubusinessline.com/markets/feeder/default.rss` each returned 200 with 60 items. Their pubDate fields were empty in the first entries, so the date lives elsewhere.

**Other Indian publishers (direct fetch 2026-12-06)**
- Hindustan Times: `/feeds/rss/business/rssfeed.xml` returned 200 with 3 items.
- NDTV Profit: `ndtvprofit.com/rss` returned 403, but `feeds.feedburner.com/ndtvprofit-latest` returned 200 with 20 items.
- Blocked or missing:
  - Business Standard `rss-feeds/listing`: 403.
  - Moneycontrol RSS index: 410 "Access Denied".
  - Financial Express `rss-feeds/`: 404; `/market/feed/` returned HTML.

**robots.txt (direct fetch 2026-12-06)**
- ET disallows `/*rssarticleshow*` and some feed paths. HT disallows `/intfeeds/`. The Hindu lists its `feeder/default.rss` feeds as Sitemaps.
- BusinessLine and Financial Express have `Disallow: /` blocks for named AI crawlers.
- Business Standard, Moneycontrol and NDTV Profit returned short (10-line) bodies, which looked like block pages — [ET robots.txt](https://economictimes.indiatimes.com/robots.txt); [The Hindu robots.txt](https://www.thehindu.com/robots.txt)

### Inferences
- robots.txt governs crawling. It does not grant display rights, and the RSS terms above are the operative licence.
- **Safe zero-cost pattern for Indian publisher stories:**
  1. Discover them through GDELT (licence-clean metadata).
  2. Write FinLit's own one-line factual summary, based mainly on primary documents (RBI, SEBI, NSE filing).
  3. Link to the publisher's article with its name, rather than ingesting and redisplaying their RSS item.
- **Permission email:** a short email to the Mint licensing contacts (and equivalent at The Hindu, BusinessLine, HT and ET) asking for free "headline + link" permission is the only route to lawful RSS-item display. Some may agree in exchange for referral traffic, but there is no evidence of free programmes.

### Gaps
- No RSS licence text was found for The Hindu, HT, NDTV Profit, Financial Express, Business Standard or Moneycontrol (blocked pages).
- No free content-partnership or syndication programme for startups was found (Google News Initiative, Dailyhunt-style deals, PTI/IANS). Their terms or pricing were not retrieved.

---

## 7. Legal pattern for zero-cost aggregation in India

### Takeaway
Indian law gives no exclusive right in news facts:
- **Hot news:** the Delhi High Court Division Bench in *Akuate Internet Services v Star India* (30 August 2013) rejected the US "hot news" doctrine and allowed dissemination of ball-by-ball cricket information. Star's appeal reached the Supreme Court, which issued notice with interim orders; the final outcome was not found.
- **Fair dealing:** s.52(1)(a)(iii) covers "reporting of current events". *ANI v RSY News* (2026) shows that wholesale substitutive copying fails that test (prior notes).
- **Contract risk:** publisher RSS terms (Section 6) and API terms (Section 1) are separate contractual limits that apply even where copyright would not.

The lawful zero-cost display pattern:
- facts and FinLit's own wording;
- the headline as a link label, with the source name and time;
- no copied ledes or images;
- full reproduction only of public-domain or openly licensed material (US federal, OGL, CC BY 4.0, Global Voices CC BY, The Conversation CC BY-ND unedited);
- attribution exactly as each licence asks (GDELT citation, RBI "without modification", PIB "prominently acknowledged");
- a takedown contact.

### Cited Findings
- *Akuate Internet Services Pvt Ltd v Star India Pvt Ltd*, Delhi High Court Division Bench (S. Ravindra Bhat and Najmi Waziri JJ), FAO(OS) 153/2013, decided 30 August 2013 — [Delhi HC judgment PDF](https://delhihighcourt.nic.in/app/case_number_pdf/2013:DHC:4289-DB/SRB30082013FAOOS1532013.pdf); [Indian Kanoon](https://future.indiankanoon.org/doc/66104323/)
  - The bench treated INS v AP's "hot news" doctrine as inapplicable in India, and held that dissemination of match information could not be restrained on that basis — [SpicyIP summary](https://spicyip.com/2013/09/delhi-hc-rejects-hot-news-doctrine.html); [Lakshmikumaran & Sridharan](https://www.lkslaw.com/insights/articles/hot-news-doctrine-inapplicable-in-india); [IPKat](https://ipkitten.blogspot.com/2013/09/batting-with-straight-bhat-hot-news.html)
  - Star's SLP: the Supreme Court issued notice and granted interim relief prohibiting ball-by-ball SMS — [Bar & Bench](https://barandbench.com/property-right-over-cricket-scores-sc-issues-notice-stars-appeal-prohibits-ball-ball-sms/). The final Supreme Court outcome was not found.
- *ANI v RSY News* (Delhi HC 2026): wholesale reproduction of news videos is not fair dealing for reporting current events (prior notes) — [LiveLaw](https://www.livelaw.in/high-court/delhi-high-court/wholesale-reproduction-of-news-videos-not-fair-dealing-delhi-high-court-grants-relief-to-ani-in-copyright-suit-against-rsy-news-553191)
- **Contractual limits that sit on top of copyright:**
  - TIL RSS: no "displaying, hosting, aggregating" — [TOI RSS](https://timesofindia.indiatimes.com/rss.cms)
  - PRN: no republishing others' content without the owner's approval — [PR Newswire terms](https://www.prnewswire.com/terms-of-use/)
  - Brave: no database of results — [Brave terms](https://api-dashboard.search.brave.com/terms-of-service)
  - World News API: no storage beyond a permitted 1-hour cache — [World News API terms](https://worldnewsapi.com/terms/)
  - Currents: AI summaries need separate terms — [Currents pricing](https://currentsapi.services/en/product/price)
- **Open licences that permit commercial display:**
  - OGL v3 ("exploit … commercially") — [OGL](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/)
  - EU CC BY 4.0 — [EC legal notice](https://commission.europa.eu/legal-notice_en)
  - Wikipedia CC BY-SA 4.0 ("do allow commercial uses") — [Wikimedia ToU](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use)
  - Wikidata CC0 — [Wikidata Licensing](https://www.wikidata.org/wiki/Wikidata:Licensing)
  - Global Voices CC BY — [Global Voices](https://globalvoices.org/about/global-voices-attribution-policy/)
  - The Conversation CC BY-ND — [The Conversation](https://theconversation.com/republishing-guidelines)
  - RBI reproduction "accurately and without modification" — [RBI](https://www.rbi.org.in/Scripts/Disclaimer.aspx)
  - GDELT (commercial use and redistribution with citation) — [GDELT About](https://www.gdeltproject.org/about.html)
- Common Crawl puts copyright compliance on the user and "strongly recommends … legal counsel … including commercial use" — [Common Crawl ToU](https://commoncrawl.org/terms-of-use)

### Inferences
- **Each story card shows:**
  1. FinLit's own neutral one-line factual summary, written from two or more sources, preferably anchored to a primary document.
  2. Up to 3–5 source links, each labelled with the publisher's headline (short headlines are generally treated as low-protection titles; Indian authority on headlines was not found, see Gaps), the outlet name and the timestamp.
  3. A "how this reaches India" note that is FinLit's own analysis.
  4. A GDELT credit line.
- **The card does not show:** RSS `<description>` text, ledes, images, or AI paraphrases of a single paywalled article.
- **Hot news:** because *Akuate* rejects hot-news claims, speed alone (publishing a fact minutes after a publisher) is not actionable in India. Copying expression is, and so is breaching a feed's contractual terms.
- **robots.txt and ToS:** fetch only what robots.txt allows and identify the bot with a contact UA. For publishers whose RSS terms forbid aggregation (ET and TOI), do not ingest their RSS at all; use GDELT discovery and link out.
- **IT Rules 2021 Part III** (news publisher obligations, prior notes) still applies to a curated desk with commentary.

### Gaps
- The text of Copyright Act s.52(1)(m) (reproduction of articles on current topics in periodicals) was not verified, nor whether it can extend to websites.
- No Indian judgment specifically on copyright in news headlines or headline + link aggregation was found.
- The final Supreme Court disposition of Star India's SLP against *Akuate* was not found.
- Whether Indian courts enforce browse-wrap RSS terms against aggregators was not researched.

---

## 8. Multilingual and Hindi: free Indian-language sources and free translation

### Takeaway
- **Free Indian-language sources:**
  - PIB RSS (it served Hindi titles on 2026-12-06 regardless of the `Lang` parameter).
  - GDELT, filtered by `sourcelang:` in the DOC API, or by language in the translingual GKG and Web NGrams (152 languages).
  - AIR and DD News feeds could not be reached from the sandbox.
- **Free translation:**
  - **AI4Bharat IndicTrans2:** code and model checkpoints under the MIT licence, covering all 22 scheduled Indian languages. Self-hostable at no licence cost, which makes it the cleanest option for commercial use.
  - **Bhashini:** an official government language API, free per third-party guides, with registration and an inference key. Its official terms for commercial startup use could not be confirmed (the site is JavaScript-only), and secondary sources disagree on whether its "Udyat" portal charges.

### Cited Findings
- IndicTrans2: the repository is under the "MIT license" and the "Model checkpoints | [MIT]". It "supports high-quality translations across all the 22 scheduled Indic languages" (26 language-script entries including English) — [AI4Bharat IndicTrans2](https://github.com/AI4Bharat/IndicTrans2)
- **Bhashini, from secondary sources:**
  - Startups register on the Bhashini portal, generate an "Inference API Key" from the Developer Dashboard, and call one pipeline endpoint for translation, speech and TTS — [productgrowth.in guide](https://productgrowth.in/insights/ai-ml/bhashini-api-integration-guide-indian-languages/)
  - The same guide reports the Terms of Use allow "lawful purposes aligned with public interest, research, education, accessibility and linguistic development" — [productgrowth.in](https://productgrowth.in/insights/ai-ml/bhashini-api-integration-guide-indian-languages/)
  - "Developers/startups/companies: Free API access at bhashini.gov.in (registration required)" — [schemesinindia.in](https://schemesinindia.in/central/bhashini-digital-india-language-ai-platform)
  - Contradiction: an opinion piece cites Udyat pricing of ₹250/month for enterprises, with startups getting "first 10,000 API requests free" — [Substack: Capitalise on Bhashini](https://abhirooprishi.substack.com/p/capitalise-on-bhashini-the-next-digital). A trade article is headlined that Bhashini "gears up for monetization" — [CDO Magazine](https://www.cdomagazine.tech/aiml/indian-govt-ai-translation-platform-bhashini-gears-up-for-monetization)
  - DIBD's GitHub organisation hosts MIT-licensed repositories — [bhashini-dibd GitHub (search summary)](https://github.com/bhashini-dibd)
- **Bhashini, direct fetch 2026-12-06:**
  - `bhashini.gov.in/ulca` and `/terms-and-conditions` returned only a 57-character JavaScript shell.
  - The ULCA pipeline endpoint `meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline` returned HTTP 500 JSON without credentials.
- **GDELT:** machine-translates 65 languages for the DOC API and GKG (prior notes) — [GDELT DOC 2.0](https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/). Web NGrams 3.0 covers "all 152 languages GDELT currently monitors" — [GDELT Web NGrams 3.0](https://blog.gdeltproject.org/announcing-the-new-web-news-ngrams-3-0-dataset/). Direct fetch 2026-12-06: the DOC query `sourcelang:hindi theme:ECON_STOCKMARKET` hit 429.
- **PIB:** direct fetch 2026-12-06, `Lang=1`, `2` and `23` all returned 20 items with Hindi titles, for example "नागर विमानन मंत्रालय ने गुवाहाटी से हब एंड स्पोक अंतरराष्ट्रीय उड़ान सेवाओं की शुरुआत की" — [PIB RSS](https://pib.gov.in/RssMain.aspx?ModId=6&Lang=2&Regid=3)
- **AIR and DD News:** direct fetch 2026-12-06, `newsonair.gov.in/feed/` and `ddnews.gov.in/en/feed/` both failed to connect from the sandbox.

### Inferences
- **For a Hindi edition of the desk:** generate FinLit's own English one-liners, then translate them with a self-hosted IndicTrans2. The distilled models are the practical size for a small box, but run on CPU and in batches; throughput was not measured. Label the output "machine-translated".
- **Bhashini:** use only after reading the dashboard's terms at sign-up and getting written confirmation that commercial use by a for-profit site is free.
- **Third-party text:** translating a publisher's article is a derivative work. Translate only your own text, open-licence text (GOV.UK, EU, Global Voices; The Conversation is BY-ND, so not translations) or headlines used as link labels.
- **For discovery of Indian-language coverage**, use GDELT's translingual GKG (titles are machine-translated in the translation stream; unverified) rather than scraping regional publishers.

### Gaps
- Bhashini's official terms, quotas and commercial-use stance were not retrieved, and the conflicting pricing claims are unresolved.
- IndicTrans2 CPU inference speed and memory on a small EC2 were not measured.
- The PIB regional-language RSS parameters (which `Lang` and `Regid` values map to which languages) were not resolved.
- Whether GDELT's 65 translated languages include Hindi, Bengali, Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Punjabi and Urdu was not verified.
- AIR, DD News and Prasar Bharati feed URLs and reuse terms were not found.
