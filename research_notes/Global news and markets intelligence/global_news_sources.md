# Global news sources and news APIs for FinLit Ventures (as of December 2026)

Scope: sources a small Indian retail-investor research site (one AWS EC2 server behind Cloudflare, small budget, must be legally safe, never gives advice) can use to build a global news section (world, geopolitics, policy, central banks, companies, commodities, markets) whose stories are then mapped to Indian sectors and stocks.

Method note: provider pages were read on 2026-12-06. In addition, about 40 feed URLs were fetched directly from this research sandbox on 2026-12-06 (curl, generic browser User-Agent, shared cloud egress IP). "Direct fetch 2026-12-06" findings are first-hand observations. A 403 from a shared cloud IP does not prove the feed is dead for a normal server, but it is a real risk for an EC2 host too.

---

## 1. GDELT (free/open): what it gives, latency, limits, licence, finance use

### Takeaway
GDELT is the only free, licence-clean (commercial use and redistribution allowed with a citation and link), machine-translated, 15-minute global news index. It is best used as a discovery, metadata and signal layer (URLs, titles, themes, tone, countries, events), not as a content source you republish. Its free DOC API is tightly throttled (1 request per 5 seconds, and shared IPs get 429s), so a production pipeline should pull the 15-minute bulk files or use BigQuery rather than hammer the API.

### Cited Findings
**Licence**
- GDELT datasets are "available for unlimited and unrestricted use for any academic, commercial, or governmental use" without fee. Users may "redistribute, rehost, republish, and mirror any of the GDELT datasets in any form". Any use or redistribution must cite the GDELT Project and link to https://www.gdeltproject.org/ — [GDELT About / Terms](https://www.gdeltproject.org/about.html)
- GDELT says it monitors news "in over 100 languages" from "nearly every corner of every country" — [GDELT About](https://www.gdeltproject.org/about.html)

**GDELT 2.0 bulk products (Events, Mentions, GKG)**
- The 2.0 Event Database (Events plus a new Mentions table) and the 2.0 Global Knowledge Graph (GKG) update every 15 minutes and cover 65 live-translated languages. Raw files are CSV. "All GDELT datasets are available in Google BigQuery", and the live datasets update every 15 minutes — [GDELT Data page](https://www.gdeltproject.org/data.html)
- The "entire GDELT database is 100% free and open". Archives across all products "span more than 215 years". The 2.0 start date is not stated on that page — [GDELT Data page](https://www.gdeltproject.org/data.html)
- Direct fetch 2026-12-06: the translingual 15-minute manifest `https://data.gdeltproject.org/gdeltv2/lastupdate-translation.txt` listed `20261206181500.translation.export.CSV.zip` (45 KB), `.translation.mentions.CSV.zip` (56 KB) and `.translation.gkg.csv.zip` (5.97 MB zipped). The English manifest `http://data.gdeltproject.org/gdeltv2/lastupdate.txt` returned an empty body on three tries that day. That is an intermittent reliability signal, not a confirmed outage — [GDELT lastupdate-translation.txt](https://data.gdeltproject.org/gdeltv2/lastupdate-translation.txt)

**DOC 2.0 API (full-text search)**
- The DOC 2.0 API is GDELT's "full text search API". Its modes include ArtList and ArtGallery (article lists); TimelineVol, TimelineVolRaw, TimelineTone, TimelineLang and TimelineSourceCountry (timelines); and ToneChart (tone from -100 to +100) — [GDELT blog: DOC 2.0 API debuts](https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/)
- The default search window is the last 3 months, and the minimum TIMESPAN is 15 minutes. The launch post also says the API "searches back to January 1, 2017", which conflicts with the 3-month default. Treat the 3-month rolling window as the safe assumption. The default is 75 records, and MAXRECORDS goes "up to 250 results" — [GDELT blog: DOC 2.0 API](https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/)
- The API machine-translates coverage in 65 languages ("98.4% of GDELT's daily non-English monitoring volume"), so English queries return foreign-language articles. Operators: `sourcecountry:`, `sourcelang:`, `theme:` (GKG themes), `domain:`, `domainis:`, `tone<`, `toneabs`, `near`, `repeat`. Output formats: HTML, CSV, JSON, JSONP, RSS, RSSArchive and JSONFeed (RSS and JSONFeed in ArtList mode only). CORS is `*` — [GDELT blog: DOC 2.0 API](https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/)
- Direct fetch 2026-12-06: two DOC API calls made 6 seconds apart both returned HTTP 429 with the body "Please limit requests to one every 5 seconds or contact [GDELT] for larger queries. All high-traffic users should switch to our ngrams dataset…" — [GDELT DOC API endpoint](https://api.gdeltproject.org/api/v2/doc/doc?query=%22crude%20oil%22&mode=artlist&format=json)

**Who uses it for finance**
- Alpha Vantage's paid `NEWS_SENTIMENT` endpoint is "Powered by data from the GDELT Project" — [Alpha Vantage docs](https://www.alphavantage.co/documentation/#news-sentiment)
- Academic uses include GKG-derived sentiment for Chinese stock returns and volatility (reported as predictive) — [GDELT blog: Chinese stock markets](https://blog.gdeltproject.org/?p=17877); GDELT features used to predict Singapore's STI — [arXiv 1404.1996](https://arxiv.org/abs/1404.1996v1); an S&P 500 narratives study — [GDELT blog](https://blog.gdeltproject.org/?p=17120); and Goldstein score and tone as features for the Philippine PSEi — [AIM](https://asite.aim.edu/?p=5115)

### Inferences
- The translingual GKG alone is about 6 MB zipped per 15 minutes, which works out to roughly 575 MB/day zipped (6 MB × 96). The English GKG is larger. On one EC2 box, download and filter each file, then keep only the rows that match the watch-list (India, commodities, central banks, tariffs, top ~500 global companies). Do not keep the whole GKG. BigQuery is the alternative, but it bills per query.
- GDELT records hold URLs, titles (DOC API), themes, locations, organisations and tone, not article text. That makes them legally safe to store and display as "headline + link + source", with the required GDELT citation.
- The academic evidence for GDELT as a market predictor is mixed and sample-specific. For a "describes, never advises" site, use GDELT for coverage volume and tone trends ("coverage of Red Sea shipping up 4×"), not for predictions.

### Gaps
- I found no official GDELT SLA or uptime record. The empty English `lastupdate.txt` on 2026-12-06 could not be explained.
- The current DOC API rate limit for non-shared IPs is not documented beyond the 429 message.

---

## 2. Free headline sources: Google News RSS, publisher and wire RSS (global and Indian), Common Crawl News

### Takeaway
Many publisher RSS feeds still work in December 2026 (Bloomberg, BBC, Al Jazeera, FT, SCMP, Nikkei Asia, MarketWatch, ET, Mint, NHK). Their terms are mostly "personal, non-commercial" (Nikkei and Dow Jones say so explicitly), and Google News's own terms (2006) bar commercial redisplay. Reuters has had no public RSS since mid-2020. Several feeds are stale or blocked from cloud IPs. The legally safest free pattern is headline + link + source name + time, with no copying of the feed's description text, and with a takedown and opt-out process. Displaying a publisher's feed at commercial scale strictly needs that publisher's permission.

### Cited Findings
**Google News RSS**
- The Google News terms (still showing "Last updated January 17, 2006") say: "You may only display the content of the Service for your own personal use (i.e., non-commercial use)". You may not use the Service to drive commercial traffic, or "take the results from the Service and reformat and display them" — [Google News Terms](https://www.google.com/intl/en_us/terms_google_news.html)
- Since about mid-2023, Google News RSS links are opaque `CBMi…` tokens. Resolving them to the publisher URL needs JavaScript or Google's `batchexecute` endpoint, not a plain HTTP redirect — [gnews docs: URL resolution](https://gnews.readthedocs.io/en/latest/usage/url-resolution.html); [huksley gist](https://gist.github.com/huksley/bc3cb046157a99cd9d1517b32f91a99e)
- Direct fetch 2026-12-06: `news.google.com/rss/search?q=RBI&hl=en-IN&gl=IN&ceid=IN:en` returned 104 items, each with an encoded `news.google.com/rss/articles/CBMi…` link — [Google News RSS query](https://news.google.com/rss/search?q=RBI&hl=en-IN&gl=IN&ceid=IN:en)

**Reuters**
- Reuters stopped public RSS in mid-2020 and has no official replacement. Workarounds are Google News feeds filtered to Reuters, or FiveFilters-generated feeds, which break when Reuters changes its site. Reuters blocks many automated visitors — [Feeder KB: Reuters RSS](https://feeder.co/knowledge-base/rss-content/reuters-rss-feeds/); [FiveFilters forum](https://forum.fivefilters.org/t/reuters-rss-feeds-are-down/1152)

**Publisher feeds and terms (global)**
- **Nikkei Asia:** RSS is "provided solely for the purpose of allowing individuals to view headlines from Nikkei Asia within newsreaders" for "their personal, noncommercial use". "Republication, copying or redistribution by any means is expressly prohibited." Feed: `https://asia.nikkei.com/rss/feed/nar` — [Nikkei Asia RSS page](https://info.asia.nikkei.com/rss). Direct fetch 2026-12-06: 200 OK, 51 items.
- **Dow Jones (WSJ, MarketWatch, Barron's):** Dow Jones terms say services are "for your individual, personal and non-commercial use only. Content made available through one of our RSS feeds may not be used in any commercial product or service without express written consent" — [search summary of Dow Jones terms, via Cision Dow Jones licence appendix](https://cision.com/legal/service-appendices/dowjones). Direct fetch 2026-12-06: `feeds.a.dj.com/rss/RSSWorldNews.xml` returned 200, but its newest item was dated 2025-01-27, so it is stale. `feeds.content.dowjones.io/public/rss/mw_topstories` (MarketWatch) was current (10 items, newest 2026-12-06).
- **Bloomberg:** free feeds exist at `https://www.bloomberg.com/feeds/markets/news.rss`, and the old `feeds.bloomberg.com/...` addresses forward to them — [Feeder KB: Bloomberg RSS](https://feeder.co/knowledge-base/rss-content/bloomberg-rss-feeds/). Direct fetch 2026-12-06: 200 OK, 20 items over about 16 h (about 30/day), with full description paragraphs. No Bloomberg licence for commercial redisplay was found.
- **Al Jazeera:** the official English feed is `https://www.aljazeera.com/xml/rss/all.xml`, the only English feed it publishes — [Feeder KB: Al Jazeera](https://feeder.co/knowledge-base/rss-content/al-jazeera-rss-feeds/). The general site T&Cs apply, and no RSS-specific licence was found — [Al Jazeera T&Cs](https://aljazeera.com/terms-and-conditions/). Direct fetch 2026-12-06: 25 items over 5.3 h (about 110/day).
- **CNBC:** main feed `https://www.cnbc.com/id/100003114/device/rss/rss.html`, with section feeds such as Business `id/10001147` and World `id/100727362` — [Feeder KB: CNBC](https://feeder.co/knowledge-base/rss-content/cnbc-rss-feeds/); [Feedspot CNBC list](https://rss.feedspot.com/cnbc_rss_feeds/). Direct fetch 2026-12-06: HTTP 403 from the cloud IP.
- **BBC:** `feeds.bbci.co.uk/news/world/rss.xml` and `/business/rss.xml`. Direct fetch 2026-12-06: both 200 (33 and 54 items). The business feed mixes in very old items (its time span was more than 3,800 h), so filter by `pubDate`. The BBC RSS terms page (bbc.co.uk/news/10628494) could not be fetched from this environment.
- **FT:** `https://www.ft.com/rss/home`. Direct fetch 2026-12-06: 200 OK, 9 items, current.
- **SCMP:** `https://www.scmp.com/rss/91/feed`. Direct fetch 2026-12-06: 200 OK, 50 items over 27 h (about 44/day).
- **AP:** no public RSS. `apnews.com/hub/business/rss` returned 403 on direct fetch 2026-12-06. AP's Content API is "gated by AP's content licensing"; for a small aggregator, pricing is "entirely custom, negotiated directly with Associated Press" (third-party summary) — [apispine AP pricing](https://apispine.com/associated-press/pricing); [AP Content API v3 docs mirror](https://esinyavsky.github.io/Documentation)
- **The Guardian (World RSS):** 403 from the cloud IP on direct fetch 2026-12-06.
- **Nasdaq** (`nasdaq.com/feed/rssoutbound?category=Markets`) and **NPR** business were both 200 OK on direct fetch 2026-12-06.

**Indian publisher feeds (direct fetch 2026-12-06)**
- **Economic Times:** `rssfeedstopstories.cms` 200 OK (52 items, with very old items mixed in). Markets feed `markets/rssfeeds/1977021501.cms` 200 OK, 50 items over 52 h (about 23/day), with one-sentence descriptions and an image enclosure. No ET RSS licence text was found; the ET footer links to "Terms of Use & Grievance Redressal" — [Feedspot ET feeds](https://rss.feedspot.com/the_economic_times_rss_feeds/)
- **Mint:** `livemint.com/rss/markets` 200 OK, 35 items (about 21/day).
- **Moneycontrol:** `moneycontrol.com/rss/latestnews.xml` returns 200, but its newest item is dated 2024-04-23, so the feed is stale or abandoned.
- **Business Standard:** `business-standard.com/rss/latest.rss` returned 403 from the cloud IP.

**Common Crawl News (CC-NEWS)**
- At its 2016 launch, CC-NEWS crawled more than 1,000 news sites at about 50,000 articles/day. It is stored as WARC on S3 under `crawl-data/CC-NEWS/` — [Common Crawl blog](https://blog.commoncrawl.org/blog/news-dataset-available)
- A third-party corpus built from CC-NEWS holds about 1.36 billion articles (Aug 2016–Apr 2026), 3.4 TB uncompressed. These are self-reported figures — [Uni Graz infini-news](https://cs2.uni-graz.at/blog/infini-news/)

### Inferences
- **Legally cleanest free mix:** (a) GDELT metadata with a GDELT citation; (b) official and government feeds (Section 3); (c) publisher RSS used only as headline + link, with no copying of `<description>`, attribution shown, and a quick takedown. This matches how Indian and EU law treat facts, hyperlinks and very short extracts (Section 5). It is still a grey zone for publishers whose terms say "personal, non-commercial" (Nikkei, Dow Jones, Google News).
- Google News RSS is convenient for India-relevant queries, but it carries the strictest written terms and its links need JavaScript-based decoding. Use it at most for discovery, and link to the publisher URL, not to a reformatted Google result.
- CC-NEWS holds full copyrighted text. It is only defensible for internal analytics (for example, training a sector classifier), never for display.
- Several feeds go stale silently (Moneycontrol, old WSJ). The pipeline needs a per-feed "newest item age" health check.

### Gaps
- No written RSS licence was retrieved for ET, Mint, Business Standard, Moneycontrol, BBC (page blocked), Bloomberg, CNBC, FT or SCMP. Each needs a direct read of its terms or an email for permission.
- Whether CNBC, Guardian, Business Standard and AP block all AWS IPs, or only this sandbox's shared IP, was not tested from EC2.

---

## 3. Official primary sources: central banks, governments, multilaterals, regulators, exchanges

### Takeaway
Primary official sources are the backbone of a legally safe "terminal" feed. US federal works are public domain, PIB and the ECB allow reuse with acknowledgement, and the feeds are free, structured and stable. Most central bank and Indian regulator RSS feeds worked from a cloud IP on 2026-12-06. IMF, OPEC, the White House and the World Bank RSS did not, and need HTML polling or other URLs. SEC EDGAR works only with a declared User-Agent and at no more than 10 requests per second.

### Cited Findings
- **US Federal Reserve:** official RSS includes `feeds/press_all.xml`, `press_monetary.xml`, `speeches.xml`, `testimony.xml`, per-governor feeds (the page lists "Chairman Kevin Warsh: `s_t_warsh.xml`"), and release feeds such as H.15 (`h15.xml`), H.4.1 (`h41.xml`) and H.10 (`h10.xml`). There is no FOMC-specific feed; FOMC statements come through `press_monetary.xml` — [Federal Reserve RSS feeds](https://www.federalreserve.gov/feeds/feeds.htm). Direct fetch 2026-12-06: `press_all.xml` 200 OK, 20 items, newest 2026-12-04.
- US federal government works are not subject to copyright (17 U.S.C. §105). That covers Fed Board, Treasury, USTR, SEC and White House releases — [17 U.S.C. §105](https://www.law.cornell.edu/uscode/text/17/105)
- **SEC EDGAR:** "Current max request rate: 10 requests/second". You must declare a User-Agent (company name plus admin email). Filings are accepted Monday to Friday, 6:00 a.m. to 10:00 p.m. ET. "Anyone can access and download this information for free" — [SEC: Accessing EDGAR data](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data). Direct fetch 2026-12-06: the `browse-edgar?action=getcurrent&type=8-K&output=atom` feed returned 403 with a browser UA and 200 with 40 entries when a "Name email" UA was declared.
- **ECB:** press RSS at `https://www.ecb.europa.eu/rss/press.html` (direct fetch 2026-12-06: 15 items, about 2/day). The ECB website terms allow free use of information if the ECB is cited as the source; author-named papers need prior permission — [ECB disclaimer and copyright](https://www.ecb.europa.eu/home/disclaimer/html/index.en.html). 2026 ECB press releases carry "Reproduction is permitted provided that the source is acknowledged" — [ECB press release via Banca d'Italia](https://www.bancaditalia.it/media/bce-comunicati/documenti/ecb.md2606.pdf)
- **Bank of England:** `https://www.bankofengland.co.uk/rss/news`. Direct fetch 2026-12-06: 200 OK, 50 items.
- **Bank of Japan:** `https://www.boj.or.jp/en/rss/whatsnew.xml`. Direct fetch 2026-12-06: 200 OK, 43 items.
- **RBI:** `https://rbi.org.in/pressreleases_rss.xml` and `https://rbi.org.in/notifications_rss.xml`. Direct fetch 2026-12-06: both 200 OK, 10 items each (bursty: 10 releases within 2.3 h).
- **PIB (India):** RSS such as `pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3` returned 200 with 20 items on direct fetch 2026-12-06. PIB copyright policy: material "may be reproduced free of charge and there is no need for any prior approval". It must be reproduced accurately, not in a derogatory or misleading context, and "the source must be prominently acknowledged". Permission does not extend to third-party material — [PIB Copyright Policy](https://pib.gov.in/Content/102_2_Copyright-Policy.aspx)
- **SEBI:** `https://www.sebi.gov.in/sebirss.xml` 200 OK on direct fetch 2026-12-06.
- **NSE announcements:** `https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml` 200 OK, 91 items, on direct fetch 2026-12-06.
- **USTR:** `https://ustr.gov/rss.xml` 200 OK, 10 items, newest 2026-12-02, on direct fetch 2026-12-06.
- **US Treasury OFAC (sanctions) RSS:** `https://home.treasury.gov/system/files/126/ofac.xml` 200 OK, 41 items, on direct fetch 2026-12-06.
- **No usable RSS on direct fetch 2026-12-06:**
  - IMF `imf.org/en/News/RSS`: 403
  - OPEC `opec.org/opec_web/en/press_room/rss.xml`: 403
  - White House `whitehouse.gov/feed/`: 404
  - World Bank `worldbank.org/en/news/rss.xml`: 404
  - DGFT `dgft.gov.in/CP/?opt=RSS`: returns HTML, not RSS

### Inferences
- An "official wire" tier made of the Fed, ECB, BoE, BoJ, RBI, SEBI, PIB, USTR, OFAC, SEC 8-K and NSE announcements gives authoritative, reusable, timestamped items at roughly 50–300 items/day combined. These can be shown in full or summarised with attribution (US federal: public domain; PIB and ECB: with acknowledgement).
- IMF, OPEC, the White House, World Bank, DGFT, China MOFCOM, PBoC, IEA, WTO and the EU Commission need per-site HTML or "latest press release" page polling (every 15–60 minutes), with ETag/If-Modified-Since. The PBoC, MOFCOM, IEA, WTO and EU Commission feeds were not tested.
- The SEC requires a declared contact UA. Use a role mailbox such as `data@finlitventures.com`, not a personal address.

### Gaps
- PBoC, China MOFCOM, IEA, WTO, EU Commission (Press Corner), White House (current feed URL), IMF and OPEC feed URLs and reuse terms were not verified.
- BoE and BoJ copyright/reuse terms were not retrieved. The BoE is believed to use an open licence for most content, but this is unverified.
- RBI website reuse terms were not retrieved.

---

## 4. Paid news APIs: prices, limits, licences, India relevance and ticker tags

### Takeaway
At small-site budgets ($25–$450/month), the realistic choices are:
- **NewsAPI.ai (Event Registry):** $90–$400/month; 150k sources, 50+ languages, full body, event clustering, history to 2014.
- **GNews:** €49.99–€99.99/month; full content, history to 2020, commercial use allowed.
- **NewsData.io:** India-based; AI tags, sentiment and summaries; 200 free credits/day.
- **Marketaux:** $29–$99/month; entity and ticker tagging across 200k+ entities.
- **Mediastack:** $24.99–$99.99/month.
- **Perigon:** $225/month "limited commercial".

Almost every provider states, or implies, that the subscription gives you data access but not the right to republish third-party articles. NewsAPI.org forbids using its service "to reproduce or republish copyrighted material", and Perigon says the same. Show headline + link + short snippet, and treat full text as internal-only input for tagging. Finance-native APIs (Finnhub, Alpha Vantage, Tiingo, FMP, EODHD, StockNewsAPI, Massive/Benzinga) are US-centric and their cheap tiers are usually "personal" or "internal use only". Enterprise wires (LSEG MRN, Dow Jones/Factiva, Bloomberg, AP, RavenPack/Bigdata.com) are quote-only, and redistribution to your own users is a separately licensed, expensive right.

### Cited Findings
**General news APIs**
- **NewsAPI.org:**
  - Developer: $0, 100 requests/day, 24-hour article delay, up to 1 month of history, "development environment only".
  - Business: $449/month, 250,000 requests/month, $0.0018 per extra request, real-time, 5 years of history, commercial use.
  - Advanced: $1,749/month, 2,000,000 requests/month, $0.0009 per extra request, 99.95% SLA.
  - Enterprise (quote): adds clustering.
  - Full article content is not provided — [NewsAPI.org pricing](https://newsapi.org/pricing)
  - Its terms forbid using "the service to reproduce or republish copyrighted material", and removing or obscuring "author attributions … or other labels of the origin or source" — [NewsAPI.org terms](https://newsapi.org/terms)
- **NewsData.io:**
  - Free: 200 credits/day, up to 10 articles per credit, past 48 hours of history, data "delayed by 12 hours", AI tags and sentiment.
  - Basic: 20,000 credits/month. Professional: 50,000/month. Corporate: 1,000,000/month (adds organisation and region-level AI data).
  - Paid tiers add AI-powered summaries and real-time availability; yearly billing saves 20%.
  - Paid-tier dollar prices and history depth did not render on the page — [NewsData.io pricing](https://newsdata.io/pricing)
  - It is listed on G2 under "Algodom Media LLP" (an Indian LLP) — [G2 NewsData.io](https://www.g2.com/products/algodom-media-llp-newsdata-io-news-api/pricing)
- **GNews (EUR):**
  - Free: €0, 100 requests/day, 10 articles per request, 30 days of history, content cut to 250 characters, non-commercial, 12-hour delay.
  - Essential: €49.99/month (€479.99/year), 1,000 requests/day, 25 articles.
  - Business: €99.99/month (€959.99/year), 5,000/day, 50 articles.
  - Enterprise: €249.99/month (€2,399.99/year), 25,000/day, 100 articles.
  - All paid tiers include full content, history since 2020, commercial use and real-time articles — [GNews pricing](https://gnews.io/pricing)
- **Mediastack:**
  - Free: 100 calls/month, delayed, non-commercial.
  - Standard: $24.99/month, 10,000 calls.
  - Professional: $99.99/month, 50,000 calls.
  - Business: $249.99/month, 250,000 calls.
  - Paid tiers are live, include history and allow commercial use — [Mediastack pricing](https://mediastack.com/pricing)
- **NewsAPI.ai (Event Registry):**
  - Free: 2,000 tokens once.
  - 5K: $90/month. 10K: $150. 20K: $220. 50K: $400. 100K: $700. 200K: $1,300. 500K: $3,000.
  - One token is one search of the last 30 days returning up to 100 articles. Archive searches cost 5 tokens per year covered. Overage is $0.015/token.
  - All plans: full body, event clustering, 150,000+ outlets in 50+ languages. Paid plans include history since 2014.
  - The pricing page does not address licence or commercial terms — [NewsAPI.ai plans](https://newsapi.ai/plans)
- **Perigon (USD):**
  - Individual: $25/month (2,000 credits), personal licence, 6 months of history, 2 requests/second.
  - Launch: $225/month (10,000 credits), "limited commercial", 3 years of history.
  - Growth: $875/month (50,000 credits), commercial, 10+ years of history.
  - Includes "Stories & event intelligence" and a summariser. "A Perigon subscription does not itself grant permission to republish or redistribute copyrighted third-party works" — [Perigon pricing](https://perigon.io/pricing)
- **Webz.io:**
  - Free: $5 monthly credit, then pay-as-you-go.
  - Search: $0.001 per call plus $0.0005 per result. Open Web Data Feeds: $0.01 per call plus $0.005 per result.
  - 170+ languages, full text. Up to 10 years of archive on the High Volume (custom) plan.
  - Licence is not stated on the page — [Webz.io pricing](https://webz.io/pricing/)

**Finance-native news APIs**
- **Marketaux:**
  - Free: 25 requests/day, 3 articles per request.
  - Basic: $29/month ($24 annual), 2,500/day, 20 articles.
  - Standard: $49 ($41), 10,000/day, 50 articles.
  - Pro: $99 ($83), 25,000/day, 100 articles.
  - Pro 50K: $199 ($166), 50,000/day.
  - "200,000+ entities" on all tiers. The page does not state sentiment, history or commercial terms — [Marketaux pricing](https://www.marketaux.com/pricing)
- **Finnhub:**
  - Free tier: 60 calls/minute, "Personal Use" licence (official pricing snippet via search).
  - The All-In-One tier price conflicts between sources: $2,500/month (official snippet) vs $3,500/month billed annually (ROIC.ai) — [Finnhub pricing](https://finnhub.io/pricing); [ROIC.ai comparison](https://www.roic.ai/blog/finnhub-alternative-roic-ai-vs-finnhub-api)
  - Per Finnhub's swagger: Company News "is only available for North American companies"; News Sentiment "only available for US companies"; full-text press releases are "available for Enterprise clients" — [Finnhub swagger](https://finnhub.io/static/swagger.json)
- **Alpha Vantage:**
  - `NEWS_SENTIMENT` is now marked Premium. It is "Powered by data from the GDELT Project".
  - Parameters: `tickers` (stocks, `CRYPTO:`, `FOREX:`); `topics` (`economy_monetary`, `economy_fiscal`, `economy_macro`, `financial_markets`, `energy_transportation`, `earnings`, `ipo`, `mergers_and_acquisitions`, …); `time_from`/`time_to`; `sort`; `limit` up to 1,000 — [Alpha Vantage docs](https://www.alphavantage.co/documentation/#news-sentiment)
  - Premium: $49.99/month (75 requests/minute) to $249.99/month (1,200 requests/minute). Free: 25 requests/day — [Alpha Vantage premium](https://www.alphavantage.co/premium/)
- **EODHD:**
  - News and news sentiment are included on all plans; a news request costs 5 API calls.
  - Free: 20 calls/day. EOD Historical: $19.99/month. EOD + Intraday: $29.99. Fundamentals: $59.99. ALL-IN-ONE: $99.99 (100,000 calls/day).
  - These are "Personal use" plans; Commercial/B2B prices are separate and not listed — [EODHD pricing](https://eodhd.com/pricing)
- **Tiingo:**
  - Starter: free (50 requests/hour, 1,000/day). Power: $30/month.
  - Both are "Internal Use Only": "you may not display or share the data with another person or organization".
  - The News API keeps 3 months of queryable history; up to 15 years is available via sales — [Tiingo pricing](https://www.tiingo.com/about/pricing)
- **Financial Modeling Prep:** personal plans are Starter $29, Premium $69 and Ultimate $139 per month. Display and redistribution licensing sits in the Enterprise/commercial tier — [FMP pricing (md)](https://site.financialmodelingprep.com/api/pricing-md); [FMP commercial plans](https://site.financialmodelingprep.com/pricing-plans?planType=commercial)
- **StockNewsAPI:** Basic $19.99/month (20,000 calls, positioned for "non-commercial projects"), Premium $49.99/month (50,000 calls, "sites/apps", includes history), Business on quote — [StockNewsAPI pricing](https://stocknewsapi.com/pricing)
- **Massive (formerly Polygon.io):**
  - `/v2/reference/news` gives ticker news with sentiment in `insights`.
  - The Benzinga partner endpoint `GET /benzinga/v2/news` returns full text, author, ticker and channel tags. It needs a "Benzinga News Business" plan and is priced via sales. `tickers` is plural; `ticker=` is silently ignored — [Massive Benzinga news docs](https://massive.com/docs/rest/partners/benzinga/news); [Massive KB](https://massive.com/knowledge-base/article/what-does-massives-benzinga-news-feed-contain)
- **Benzinga:**
  - No official API price was found.
  - AWS Marketplace lists a free "Benzinga Basic News API" tier under the vendor EULA — [AWS Marketplace](https://aws.amazon.com/marketplace/pp/prodview-xwgvhwowjmw3g)
  - A reseller lists Benzinga Pro News at $45/user/month — [QuoteMedia fees](https://api.quotemedia.com/supplement/docs/fees/pro/premium-news-services.php)
  - A third-party blog claims public display is limited to headline + attribution + backlink with a "Powered by Benzinga Data" credit (unverified) — [rohitai blog](https://rohitai.com/blog/firecrawl-benzinga-ai-app-display-rights)
- **Trading Economics:**
  - WebSocket news streaming exists — [TE docs: news streaming](https://docs.tradingeconomics.com/news/streaming)
  - Standard plan: "You cannot share or distribute data in this plan" — [TE API pricing](https://tradingeconomics.com/api/pricing.aspx)
  - Prices conflict: $149/$299 per month (aggregator) vs a $49 Standard plan on a TE page — [apis.io TE plans](https://apis.io/plans/tradingeconomics/tradingeconomics-plans-pricing/)
- **Yahoo Finance (unofficial):** yfinance says the API "is intended for personal use only". Yahoo does not publish rate limits, and users report HTTP 429 after about 950 tickers — [yfinance discussion #2431](https://github.com/ranaroussi/yfinance/discussions/2431); [yfinance issue #2422](https://github.com/ranaroussi/yfinance/issues/2422)

**Enterprise wires and analytics (quote-only)**
- **LSEG Machine Readable News (Reuters):**
  - JSON, real-time, delivered by API, FTP or SFTP; pricing via sales.
  - Headlines Direct is a lowest-latency, headline-only feed — [LSEG MRN](https://lseg.com/en/data-analytics/financial-news-service/machine-readable-news); [LSEG Headlines Direct factsheet](https://www.lseg.com/content/dam/data-analytics/en_us/documents/fact-sheets/lseg-headlines-direct-fact-sheet.pdf)
  - LSEG treats passing licensed data into client-facing outputs as redistribution, which needs its own licence — [LSEG redistribution expert talk](https://www.lseg.com/content/dam/data-analytics/en_us/documents/expert-talks/data-analytics-redistribution-expert-talk.pdf)
- **Dow Jones Factiva:** no public API pricing; "Pricing on request" — [Datarade Factiva](https://datarade.ai/data-providers/dow-jones-factiva/profile); [Press Gazette on Factiva royalties](https://pressgazette.co.uk/platforms/platform-profiles/factiva-platform-profile-cost-royalties/)
- **Bigdata.com (RavenPack):** usage-based billing "per token consumed, from fractions of a cent". There is no public rate card, and API access needs a request form — [Bigdata.com pricing](https://bigdata.com/pricing); [Bigdata API pricing docs](https://docs.bigdata.com/getting-started/bigdata_api_pricing)

### Inferences
- **Best fit for "global → India mapping" on a small budget:** NewsAPI.ai 10K–20K ($150–$220/month) gives multilingual coverage, event clusters and concept/entity tags. Pair it with Marketaux Standard ($49) for ticker/entity tags, or NewsData.io (India-based, AI tags), or GNews Essential (€49.99) for cheap breadth. The finance-native US APIs add little for India and mostly forbid display on cheap tiers (Tiingo, FMP, EODHD personal, Finnhub free).
- None of the general APIs grants republication rights to the underlying publishers' text. Full body or AI summaries from these APIs should drive classification and tagging only. The public page should show the API-provided title, a short excerpt or your own one-line factual description, the source name and the link.
- Polling arithmetic: a 5-minute poll is 288 calls/day, about 8,640/month. That fits NewsAPI.ai 10K (one query) and GNews Essential (1,000/day). It does not fit NewsAPI.org's free tier, which is dev-only anyway. Multiple topic queries multiply the cost, so use broad queries and filter locally.

### Gaps
- No verified public prices or licences were found for: Dataminr, AlphaSense, Acuity Trading, Accern, Bloomberg B-PIPE / Event-Driven Feeds, Benzinga direct API, Aylien (believed to be part of Quantexa since 2023, unverified), AP, LSEG MRN, Factiva and RavenPack. All are quote-only. Expect enterprise contracts with redistribution as a separate fee.
- NewsData.io paid prices and the Marketaux/NewsData India-exchange ticker coverage (NSE/BSE symbols) were not confirmed.
- The NewsAPI.ai, GNews, Marketaux and Mediastack terms of service were not fully read for display and caching clauses. The Marketaux terms page returned no text.

---

## 5. Copyright and law: showing third-party news in India and globally; AI summaries; aggregator patterns

### Takeaway
In India there is no statutory "headline + link" safe harbour, but facts are free. Section 52(1)(a)(iii) allows fair dealing "for reporting of current events and current affairs", and courts protect short, non-substitutive, attributed use. They reject wholesale copying that substitutes for the original (ANI v RSY News, 2026). On 24 July 2026 the Delhi High Court refused ANI an interim injunction against OpenAI and took a prima facie fair-dealing view, but the suit is pending and the detailed order was still awaited. In the US, NYT v OpenAI and Dow Jones/NYT v Perplexity are unresolved, and the latter targets exactly the "AI summary of news" product. In the EU, hyperlinks and "very short extracts" are outside the press publishers' right, but "very short" is narrow (Lithuania: 125 characters). Safe pattern: your own factual one-liner or the headline, plus source name, time and a prominent link; no lifting of ledes or paragraphs; no AI rewrite of a single paywalled article; honour robots.txt and terms; keep a takedown channel. Under IT Rules 2021, a site that curates and writes news commentary may be a "publisher of news and current affairs content", which brings an obligation to inform MIB and run a grievance mechanism.

### Cited Findings
**India: Copyright Act 1957, Section 52**
- Section 52(1)(a)(iii) permits fair dealing for "reporting of current events and current affairs, including the reporting of a lecture delivered in public". Fair dealing is undefined. Courts weigh purpose, nature, amount and market effect, and apply it more liberally to factual works — [Cyril Amarchand Mangaldas blog, June 2025](https://corporate.cyrilamarchandblogs.com/2025/06/fair-dealing-in-the-digital-age-navigating-copyright-for-news-and-online-content-in-india/)
- In Super Cassettes v Chintamani Rao (Delhi HC, 2011), the court held that use in news "must be incidental, not a device to attract viewers". TV Today v Newslaundry found that short, non-substituting clips supported fair dealing — [CAM blog](https://corporate.cyrilamarchandblogs.com/2025/06/fair-dealing-in-the-digital-age-navigating-copyright-for-news-and-online-content-in-india/)
- In ANI v RSY News (Delhi HC, 2026), wholesale reproduction of ANI news videos was held not to be fair dealing for reporting current events under s.52(1)(a)(iii), because the copies substitute for the original — [LiveLaw](https://www.livelaw.in/high-court/delhi-high-court/wholesale-reproduction-of-news-videos-not-fair-dealing-delhi-high-court-grants-relief-to-ani-in-copyright-suit-against-rsy-news-553191); [Verdictum, 2026 DHC 8749](https://www.verdictum.in/delhi-high-court/ani-media-private-limited-v-rsy-news-and-another-2026dhc8749-copyright-act-1623575)

**ANI v OpenAI (Delhi High Court)**
- Claim filed 19 Nov 2024. The four issues framed are: storage for training, use for responses, s.52 fair dealing, and jurisdiction. Amici: Adarsh Ramanujan and Dr Arul George Scaria. Intervenors were DNPA, IMI and FIP (for ANI) and Broadband India Forum, Flux Labs and IGPP (for OpenAI). Judgment on interim relief was reserved on 27 Mar 2026 after 32 hearings before Justice Amit Bansal — [CMS AI case tracker](https://cms.law/en/gbr/publication/artificial-intelligence-and-copyright-case-tracker/ani-media-pvt-ltd-v.-openai-opco-llc)
- On 24 July 2026, Justice Bansal dismissed ANI's interim injunction application:
  - Delhi has territorial jurisdiction.
  - Prima facie, storing ANI's works "falls under Section 52(1)(a) Copyright Act and therefore does not amount to infringement". CMS cites s.52(1)(a)(i).
  - Outputs were not substantially similar, and "ANI has failed to satisfy this court that any memorization regurgitation of ANI's work has happened".
  - An injunction would cause irreparable injury "not only to Open AI but also to the public at large".
  - The detailed order was awaited, and the main suit is pending — [LiveLaw](https://www.livelaw.in/high-court/delhi-high-court/delhi-high-court-rejects-ani-copyright-suit-open-ai-chatgpt-542736); [ThePrint](https://theprint.in/judiciary/no-interim-ban-on-openai-delhi-high-court-invokes-fair-dealing-doctrine-to-reject-anis-petition/2996430/); [EU IP Helpdesk](https://intellectual-property-helpdesk.ec.europa.eu/news-events/news/delhi-high-court-rules-anis-copyright-claims-against-openai-2026-07-28_en)
- ANI also alleged that ChatGPT reproduces its content verbatim for real-time queries and wrongly attributes false statements to ANI. The visible reports do not record a ruling on those points — [LiveLaw](https://www.livelaw.in/high-court/delhi-high-court/delhi-high-court-rejects-ani-copyright-suit-open-ai-chatgpt-542736)

**United States**
- **NYT v OpenAI/Microsoft** (consolidated as In re OpenAI Copyright Litigation, No. 25-md-03143, S.D.N.Y.):
  - Core claims survived in 2025 — [NPR](https://npr.org/2025/03/26/nx-s1-5288157/new-york-times-openai-copyright-case-goes-forward)
  - The DOJ filed in support of OpenAI's fair-use position in 2026 — [Bloomberg Law](https://news.bloomberglaw.com/ip-law/trump-administration-backs-openai-in-ny-times-copyright-suit)
  - Summary-judgment briefing was under way in October 2026 — [MLex](https://www.mlex.com/mlex/artificial-intelligence/articles/2541728)
  - No merits ruling was found as of December 2026.
- **Dow Jones and NY Post v Perplexity:** in August 2025, Judge Failla denied Perplexity's motions to dismiss or transfer — [Loeb & Loeb](https://www.loeb.com/en/insights/publications/2025/08/dow-jones-and-company-inc-v-perplexity-ai-inc); [MediaPost](https://www.mediapost.com/publications/article/408413/dow-jones-faceoff-court-allows-case-against-perpl.html). The NYT filed a separate suit against Perplexity (No. 1:25-cv-10106, S.D.N.Y.). These suits also plead trademark claims over hallucinated attributions — [Bloomberg Government](https://news.bgov.com/artificial-intelligence/news-outlets-perplexity-ai-suits-strike-at-existential-threat)

**European Union**
- Article 15 of Directive 2019/790 (press publishers' right) does not apply to "acts of hyperlinking", "individual words or very short extracts", private non-commercial use or mere facts. Recital 58 calls for a strict reading of "very short extracts". Only Lithuania fixed a number (125 characters). Italy uses "extracts that do not exempt users from the need to consult the entire article" — [Kluwer Copyright Blog](https://legalblogs.wolterskluwer.com/copyright-blog/taking-freedom-of-information-seriously-the-very-short-extracts-limitation-in-article-15-cdsm-directive-and-how-not-to-implement-it-part-1/); [EUR-Lex summary](https://eur-lex.europa.eu/EN/legal-content/summary/copyright-and-related-rights-in-the-digital-single-market.html)

**India: IT Rules 2021 for digital news**
- Rule 2(o) defines a "news aggregator" as an entity that plays a significant role in deciding which news and current affairs content is made available. Part III applies to "publishers of news and current affairs content". It requires adherence to the Code of Ethics, a three-level grievance mechanism, and informing the Ministry (MIB) of operations — [PRS: IT Rules 2021 key features](https://prsindia.org/billtrack/the-information-technology-intermediary-guidelines-and-digital-media-ethics-code-rules-2021); [Cyril Amarchand: IT Rules Part III](https://corporate.cyrilamarchandblogs.com/2021/09/from-harbour-to-hardships-understanding-the-information-technology-intermediary-guidelines-and-digital-media-ethics-code-rules-2021-part-iii/); [MediaNama event report](https://www.medianama.com/2021/06/223-nama-event-report-impact-of-it-rules-2021-on-news-news-aggregators-and-publishers/)
- Commentators argue that an entity which chooses, curates and promotes content cannot avoid publisher obligations by calling itself an aggregator — [Cyril Amarchand: Part III](https://corporate.cyrilamarchandblogs.com/2021/09/from-harbour-to-hardships-understanding-the-information-technology-intermediary-guidelines-and-digital-media-ethics-code-rules-2021-part-iii/)

**Provider terms that bear on display**
- NewsAPI.org: no use of the service "to reproduce or republish copyrighted material" — [NewsAPI terms](https://newsapi.org/terms)
- Perigon: a subscription "does not itself grant permission to republish or redistribute copyrighted third-party works" — [Perigon pricing](https://perigon.io/pricing)
- Tiingo: data cannot be displayed to others on its plans — [Tiingo pricing](https://www.tiingo.com/about/pricing)
- Nikkei and Dow Jones: RSS is personal and non-commercial — [Nikkei RSS](https://info.asia.nikkei.com/rss); [Cision/Dow Jones licence](https://cision.com/legal/service-appendices/dowjones)

**Aggregator patterns**
- Google News shows headline + source + time + link. Its consumer terms bar others from reformatting and redisplaying its results commercially — [Google News Terms](https://www.google.com/intl/en_us/terms_google_news.html)
- Inshorts writes ≤60-word summaries from multiple outlets (it names Reuters, PTI, The Guardian, NYT and TechCrunch) using its "Rapid60" algorithm plus human writers, and calls itself an "aggregator of 3rd party content". No licensing or dispute information was found — [Inshorts App Store](https://apps.apple.com/au/app/inshorts/id892146527); [agencyreporter](https://www.agencyreporter.com/?p=10851); [PR Newswire: Inshorts AI summarization](https://prnewswire.com/in/news-releases/inshorts-introduces-ai-based-news-summarization-on-its-app-aims-to-generate-over-100k-shorts-per-month-685223571.html)

### Inferences
- **Lowest-risk display pattern** for FinLit:
  1. Headline (or your own neutral factual one-liner), source name, timestamp and an outbound link to the original.
  2. Your own "why it may matter for Indian sectors" note that adds original analysis and describes rather than advises.
  3. No copying of publisher paragraphs or images.
  4. AI summaries only of public-domain or reuse-permitted official sources (Fed, SEC, USTR, PIB, ECB with acknowledgement), or synthesised across many sources of facts. Never a paragraph-by-paragraph rewrite of one publisher's article.
  5. No bypassing of paywalls or robots.txt.
  6. A visible takedown/contact address.
- The ANI v OpenAI interim ruling concerns model training and outputs, not a site re-presenting a publisher's daily news. ANI v RSY News shows that copying that substitutes for the original is not protected. AI summaries that let readers skip the original are the risk zone, and that is exactly what the Perplexity suits target.
- Because FinLit will curate global news and add commentary, assume it may be treated as a "publisher of news and current affairs content" under IT Rules Part III. Budget for a Code of Ethics page, a grievance officer and timelines, and MIB intimation. Confirm with Indian counsel.

### Gaps
- No Indian court ruling directly on headline + link + snippet aggregation was found. Section 52(1)(m) (reproduction of articles on current topics) was not verified against the statute text.
- The detailed written order in ANI v OpenAI (24 July 2026) was not available. Whether it addresses RAG or real-time retrieval is unknown.
- The exact MIB form and process for Part III intimation (and any 2023–2026 amendments) was not retrieved.
- No information was found on publisher licensing deals or disputes involving Inshorts, Ground News, Feedly or Perplexity Discover's publisher programme. Perplexity's Publishers' Program terms were not researched.

---

## 6. Multilingual and non-English world news coverage

### Takeaway
For China, Japan, the Middle East, Russia and Latin America on a small budget, the practical route is GDELT (65 languages machine-translated into English, filterable by `sourcelang`/`sourcecountry`) plus a multilingual API: NewsAPI.ai (50+ languages, 150k outlets) or Webz.io (170+ languages). Add a few English-language regional outlets with working RSS: SCMP, Nikkei Asia, NHK, Al Jazeera English and Arabic. Xinhua and TASS have no usable official RSS.

### Cited Findings
- GDELT machine-translates 65 languages, covering 98.4% of its non-English volume, so English queries match foreign-language coverage. `sourcelang:` and `sourcecountry:` filters are available — [GDELT DOC 2.0 API](https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/); its 2.0 Events and GKG include the 65 translated languages — [GDELT Data](https://www.gdeltproject.org/data.html)
- NewsAPI.ai covers 150,000+ outlets in 50+ languages on all plans — [NewsAPI.ai plans](https://newsapi.ai/plans)
- Webz.io Open Web Data Feeds cover 170+ languages — [Webz.io pricing](https://webz.io/pricing/)
- NHK's international news feed is `https://www.nhk.or.jp/rss/news/cat6.xml` (Japanese) — [Feeder](https://feeder.co/discover/70360b0fa2/www3-nhk-or-jp-news). Direct fetch 2026-12-06: 134 items over 138 h (about 23/day).
- Xinhua has no official RSS (Feeder generates one from english.news.cn), and no TASS English RSS was found — [Feeder: english.news.cn](https://feeder.co/discover/8f17be0d93/english-news-cn)
- Al Jazeera publishes official English and Arabic feeds — [Feeder KB: Al Jazeera](https://feeder.co/knowledge-base/rss-content/al-jazeera-rss-feeds/). SCMP and Nikkei Asia feeds were live on direct fetch 2026-12-06 (see Section 2).

### Inferences
- Translation: GDELT gives translated metadata. For headline display, machine-translate only the headline (a short, factual string) with a "machine-translated from Chinese" label and a link to the original. Do not translate and republish bodies, because a translation is a derivative work.
- For China policy specifically (MOFCOM export controls, PBoC), official Chinese-government pages are the authoritative primary source. Their feeds and terms were not verified (see Gaps).

### Gaps
- No verified feeds or terms for MOFCOM, PBoC, Kyodo (main English service URLs were truncated in sources), TASS, Latin American outlets (for example Valor Econômico, El Financiero) or Middle East business outlets (for example Arab News, Gulf News).
- NewsData.io's and GNews's language counts were not captured.

---

## 7. Practical architecture: polling vs push, dedup, clustering, volumes, storage

### Takeaway
On one EC2 box, a hybrid works:
- Pull GDELT 15-minute files (or a throttled DOC API) for global discovery and tone.
- Poll about 40–80 RSS and official feeds every 5–15 minutes with conditional GET.
- Call one paid API (for example NewsAPI.ai) every 5–15 minutes for clustered, entity-tagged articles.
- Dedup on canonical URL plus near-duplicate title hashing, then cluster into "stories".

Expect roughly 2,000–10,000 candidate items/day before filtering. Metadata-only storage is about 1–2 KB per item, a few GB a year. Push options (WebSockets) exist only in paid tiers (NewsData streaming, Trading Economics, LSEG, Benzinga).

### Cited Findings
- GDELT Events and GKG publish every 15 minutes — [GDELT Data](https://www.gdeltproject.org/data.html). The DOC API asks for at most 1 request per 5 seconds — direct fetch 2026-12-06 ([GDELT DOC API](https://api.gdeltproject.org/api/v2/doc/doc?query=%22crude%20oil%22&mode=artlist&format=json))
- The translingual GKG file was about 5.97 MB zipped per 15-minute slice on 2026-12-06 — [GDELT lastupdate-translation.txt](https://data.gdeltproject.org/gdeltv2/lastupdate-translation.txt)
- Observed feed velocities (direct fetch 2026-12-06, items in the current feed ÷ time span):
  - Al Jazeera: about 110/day
  - SCMP: about 44/day
  - Bloomberg Markets: about 30/day
  - ET Markets: about 23/day
  - NHK international: about 23/day
  - Mint Markets: about 21/day
  - FT home: about 17/day
  - MarketWatch top stories: about 11/day
  - ECB press: about 2/day
  - BoE and BoJ: about 1/day
  - RBI: bursty (10 releases in 2.3 h)
- Stale or broken feeds found on 2026-12-06: Moneycontrol `latestnews.xml` (newest item 2024-04-23), WSJ `feeds.a.dj.com` World News (newest 2025-01-27). Several feeds mix very old items with new ones (ET top stories, BBC Business).
- Paid push or streaming options:
  - NewsData.io lists "Real-time Streaming API Access" — [NewsData.io pricing](https://newsdata.io/pricing)
  - Trading Economics streams news over WebSocket — [TE docs](https://docs.tradingeconomics.com/news/streaming)
  - Massive's Benzinga v2 news supports real-time delivery — [Massive changelog](https://massive.com/changelog)
- Clustering and story features are built into NewsAPI.ai ("clustering of articles into events") — [NewsAPI.ai plans](https://newsapi.ai/plans); Perigon ("Stories & event intelligence") — [Perigon pricing](https://perigon.io/pricing); and NewsAPI.org Enterprise ("clustering") — [NewsAPI.org pricing](https://newsapi.org/pricing)
- SEC EDGAR: 10 requests/second maximum, declared UA required — [SEC](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)
- Google News links need JavaScript resolution, which complicates URL-based dedup — [gnews docs](https://gnews.readthedocs.io/en/latest/usage/url-resolution.html)

### Inferences
- **Polling cadence:**
  - Official central bank, regulator and exchange feeds: every 2–5 minutes in market hours, because they are small and authoritative. Use ETag/If-Modified-Since and a jittered schedule.
  - Publisher RSS: every 10–15 minutes.
  - GDELT: every 15 minutes (aligned to `lastupdate*.txt`).
  - Paid API: every 5–15 minutes with one or two broad queries, filtered locally, to keep within tokens.
  - Run polling from the EC2 host, not via Cloudflare Workers. Some publishers (CNBC, Guardian, Business Standard, AP, IMF, OPEC) returned 403 to cloud IPs, so expect some sources to need a permission or API route.
- **Dedup and clustering:**
  1. Canonicalise URLs (strip UTM tags and AMP; decode Google News).
  2. Hash the normalised title (SimHash/MinHash).
  3. Group items within a 24–48 h window by title similarity plus shared entities (country, company, commodity).
  4. Treat the official primary source as the "anchor" item of a cluster when one exists (for example, the Fed statement anchors 50 media reports).
- **Volume and storage:** about 40–80 feeds at 10–110/day each gives roughly 1,500–4,000 items/day. Add 500–3,000/day from a paid API after filtering, and GDELT rows filtered to the watch-list. At about 1.5 KB per item of metadata (title, URL, source, time, entities, tags, cluster id), that is under 10 MB/day and under 4 GB/year in Postgres. Raw GDELT files should be deleted after filtering (about 575 MB/day zipped for the translingual GKG alone).
- **Mapping to Indian sectors:** use entity tags (Marketaux, NewsAPI.ai concepts, GDELT themes and organisations) plus a local dictionary (commodity → sector, country → exporters, company → Indian listed peers and suppliers). Keep the output descriptive ("this story concerns crude oil; Indian sectors with crude exposure include OMCs, paints, aviation") to stay within the "never advises" rule.

### Gaps
- No public benchmark of end-to-end latency (event → feed item) was found for the publisher RSS feeds or the paid APIs. Paid providers advertise "real-time" without numbers.
- Article counts per day for NewsAPI.ai, GNews and NewsData.io at India-plus-global query scope were not measured. A trial-key test is needed.
