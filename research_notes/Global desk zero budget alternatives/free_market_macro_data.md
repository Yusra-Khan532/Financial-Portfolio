# Zero-cost world market and macro data for FinLit Ventures: what can be shown and computed for free, lawfully (as of December 2026)

Scope: free replacements for the paid display licence recommended earlier (Twelve Data Venture, $124-149/month) and for the other paid items: GIFT Nifty data, ICE Brent, consensus forecasts, PMI, freight, CME FedWatch. This builds on `research_notes/Global news and markets intelligence/global_market_macro_data.md` and does not repeat it. Research date: 2026-12-06. "Observed" means fetched from this research sandbox on 2026-12-06. The sandbox is a US cloud IP, not FinLit's Sydney EC2 server, so reachability from Sydney may differ. Nothing here is legal advice.

## Q1. Free embeddable widgets where the widget provider carries the display licence

### Takeaway
TradingView widgets are the only free, documented, current widget set that clearly carries its own exchange licensing, and they are free with TradingView branding. Their market coverage is much narrower than assumed earlier. The 2026 "Available markets" list has no NSE, no NSE IX (GIFT Nifty), no MCX, no CME/NYMEX/COMEX/CBOT, no ICE, no LSE/FTSE and no Tokyo/Nikkei cash market. BSE and Hang Seng are end-of-day only. Futures, index and commodity "quotes" therefore have to come from TradingView's CFD-provider feeds ("Currencies & CFDs", real-time), and must be labelled as indicative CFD prices, not official exchange prices. Investing.com and Trading Economics widgets are not clearly free for commercial sites. Jika.io is defunct, and Barchart, Stockdio and CoinGecko widget terms could not be verified.

### Cited Findings
**TradingView widgets: cost, licence and attribution**
- The widget docs index calls them "free, embeddable financial widgets such as charts, tickers, heatmaps, screeners, and economic calendars with built-in market data", and says "Widget data is provided by TradingView, so you do not need your own data source." — [TradingView widget docs llms.txt](https://www.tradingview.com/widget-docs/llms.txt) (observed)
- The Available markets page says: "You may use our widgets with the free market data from the following exchanges listed within the sub-pages." — [TradingView widget markets](https://www.tradingview.com/widget-docs/markets.md) (observed)
- "Copying the embed code requires signing in to a free TradingView account." This applies to the Economic Calendar widget and its legacy version, and is new wording in the 2026 docs. — [TradingView Economic Calendar widget](https://www.tradingview.com/widget-docs/widgets/calendars/economic-calendar.md) (observed)
- TradingView Terms §4 (Attribution): "The use of any TradingView products outside the TradingView website, without a proper attribution of TradingView … is not allowed. This extends to any tools (such as widgets) obtained on the TradingView website and utilized on the outside resources … where attribution should remain as was originally designed and intended." Violators "may be banned permanently". — [TradingView Terms of Use](https://www.tradingview.com/policies/)
- TradingView Terms §3: "The content and market data provided on the TradingView platform … are licensed for exclusive display-only use." It "expressly forbid[s] direct non-display usage" and bars "creating products or services based on TradingView content". It also says "Except as otherwise expressly permitted by separate agreement, we do not permit commercial usage of any of our services or APIs." The widget pages are the express permission for widgets. — [TradingView Terms of Use](https://www.tradingview.com/policies/)
- TradingView Terms §12 forbids using "any robot, spider, scraper … to access, monitor, copy, collect, or extract any content, data, or market data … including by accessing or querying internal or undocumented endpoints". It also forbids using TradingView data "to create, compile, or supplement any database … used for commercial purposes". — [TradingView Terms of Use](https://www.tradingview.com/policies/)
- Removing or changing the attribution text, link or logo: "There are several options, contact us using this form". — [TradingView widget general FAQ](https://www.tradingview.com/widget-docs/faq/general.md) (observed)
- Data rules: "It is not possible to download or export data from TradingView at this time." "We don't have an API that gives access to data." "Widgets can only display data provided by TradingView." Paid TradingView plans "do not affect the data in the widgets". For real-time data on your own site, "contact the exchange directly". — [TradingView widget data FAQ](https://www.tradingview.com/widget-docs/faq/data.md) (observed)
- Privacy: "Widgets do not set any cookies". TradingView does track the "URL of the page embedding the widget, Widget type, Displayed symbol, IP address". The IP is "retained short-term for basic protection against DDOS attacks". — [TradingView widget general FAQ](https://www.tradingview.com/widget-docs/faq/general.md) (observed)
- Linking widgets to FinLit's own pages: the "full-size chart URL" field sends clicks to your own pages, e.g. `https://yoursite.com/?tvwidgetsymbol={symbolname}` or `{tvexchange}:{tvsymbol}` templates. — [TradingView widget general FAQ](https://www.tradingview.com/widget-docs/faq/general.md) (observed)
- Widgets need JavaScript, so they do not work in newsletters. — [TradingView widget general FAQ](https://www.tradingview.com/widget-docs/faq/general.md)
- Charting libraries are a separate product. Lightweight Charts is "open-source under the Apache 2.0 license", while the Advanced Charts and Trading Platform licences are "only available to companies for use in public web projects and/or applications". Libraries include no data; you plug in your own. — [TradingView free charting libraries](https://www.tradingview.com/free-charting-libraries/)

**TradingView widgets: which markets are allowed (official list, observed 2026-12-06)**
- Worldwide: "Currencies & CFDs | Real-time Forex / Indices / Commodities"; "Bitcoin and Other Cryptocurrencies | Real-time Cryptocurrencies". — [TradingView markets: worldwide](https://www.tradingview.com/widget-docs/markets/worldwide.md)
- North America: NASDAQ, NYSE and NYSE Arca "Delayed Stocks" with data provider "Cboe One"; "Cboe CFE | Cboe Futures Exchange | … Delayed Futures"; OTC delayed; TSX delayed stocks and indices. CME, NYMEX, COMEX, CBOT and ICE US are not listed. — [TradingView markets: North America](https://www.tradingview.com/widget-docs/markets/north-america.md)
- Asia/Pacific: "BSE | Bombay Stock Exchange | India | BSE | EOD Stocks, Indices & Futures"; "NCDEX | … | Delayed Futures & Indices"; "MSE | Metropolitan Stock Exchange | India | MSEI | Real-time Stocks"; "HSI | Hang Seng Indices | … | EOD Indices"; SSE and SZSE EOD; ASX delayed; TOCOM "Delayed Indices & Futures"; TPEx delayed. NSE, NSE IX (GIFT Nifty), MCX, SGX, JPX/TSE cash, KRX and TWSE are not listed. — [TradingView markets: Asia/Pacific](https://www.tradingview.com/widget-docs/markets/asia-pacific.md)
- Europe: "CBOE EU | European Union Indices | … | Real-time Indices"; "EUREX | … | EOD Futures"; Xetra/FWB EOD; SIX EOD; OMX delayed; and others. LSE/FTSE and Euronext are not listed. — [TradingView markets: Europe](https://www.tradingview.com/widget-docs/markets/europe.md)
- A symbol that is not licensed for widgets shows "This symbol is only available on TradingView", meaning "we are not allowed to show that symbol in any timeframe in the widgets". — [TradingView widget data FAQ](https://www.tradingview.com/widget-docs/faq/data.md)
- Paywall: no widget doc retrieved addresses member-only or paywalled pages. A search summary says the Advanced Charts *library* is free only where the environment is public, not private or behind a paywall; the library page itself says "public web projects". — [TradingView free charting libraries](https://www.tradingview.com/free-charting-libraries/)

**Other widget providers**
- Investing.com webmaster tools list free-looking widgets: Economic Calendar, Live Currency Cross Rates, Technical Charts, Interest Rates, Exchange Rates Table and others. The page's data disclaimer says: "It is prohibited to use, store, reproduce, display, modify, transmit or distribute the data … without the explicit prior written permission of Fusion Media and/or the data provider." Commercial tools go through tools@investing.com. Scripted access returned HTTP 403 (observed). — [Investing.com webmaster tools](https://www.investing.com/webmaster-tools)
- A third-party review says Investing.com "does not publicly disclose widget licensing pricing" and that white-label terms must be negotiated. — [Brokerage Atlas review](https://brokerage-atlas.pages.dev/setup/broker-analytics/reviews/investing-com/) (secondary)
- Trading Economics widgets (Markets Overview, Market/Economic Charts, Calendar, Tree Map, News) are priced through a contact form with the subject "widgets pricing". There is no free tier. — [Trading Economics widgets](https://tradingeconomics.com/api/widgets.aspx) (observed)
- CoinGecko: the widgets and API-terms pages returned 403 to scripts (observed). The API terms (§4.3) require "displaying prominently the message 'Powered by Coingecko'" in a font "no smaller than font size 10". Caching guidance (§6.1.1): "refresh the cache at least every 24 hours". — [CoinGecko API terms](https://www.coingecko.com/en/api_terms)
- Jika.io: `https://www.jika.io/embed` now serves an unrelated Korean link-directory page (observed). The service appears defunct. — [jika.io/embed](https://www.jika.io/embed)
- Barchart's free widgets page returned HTTP 202 with an empty body, a bot challenge (observed). Stockdio's `/pricing` returned 404 (observed). — [Barchart free widgets](https://www.barchart.com/solutions/free-market-data-widgets); [Stockdio](https://stockdio.com/pricing)

### Inferences
- **What TradingView widgets can and cannot cover.** On a FinLit "World markets" page they can lawfully show:
  - US-listed India ETFs and Indian ADRs (INDA, EPI, SMIN, INFY, WIT, HDB, IBN, RDY), US sector ETFs, delayed via Cboe One;
  - FX and crypto, in real time;
  - VIX futures, delayed via Cboe CFE;
  - Sensex at end of day via BSE;
  - Hang Seng at end of day;
  - CFD proxies for S&P 500, Nasdaq, Nikkei, Brent, WTI and gold.

  They cannot show official NSE, Nifty, India VIX, GIFT Nifty, MCX, CME or ICE prices. CFD proxies must be labelled as indicative broker CFD prices. Exact CFD symbol names (e.g. OANDA, FOREXCOM or TVC tickers) were not tested, because the widget builder needs a browser.
- **How to combine widgets with FinLit's own pages.** Widgets are display-only: no export, no storage and no computation. FinLit's own computed numbers (betas, analogs) must come from separately licensed or official data (Q3/Q4), shown beside the widgets. Point the widget's "full-size chart URL" at FinLit pages to keep users on the site.
- **Paywall.** Widget terms are silent on paywalls. The safe course is to keep the widget page public, which also helps SEO, and to put FinLit's own analytics behind any paywall.
- **Privacy.** Every page view sends the visitor's IP and the page URL to TradingView. FinLit's privacy notice should disclose this (an inference from the FAQ).

### Gaps
- No public TradingView statement was found on paywalled or members-only widget pages.
- Investing.com's full Terms (403) and the CoinGecko widget-specific terms (403) were not retrievable.
- Barchart, Stockdio and Fusion Media widget plans were not verified.
- FXStreet, MarketWatch and Google Finance embeds were not researched. Google Finance offers no official embed, but this was not verified here.
- Which CFD symbols for Nifty/"India 50", Brent and S&P are available in widgets was not tested.

## Q2. Free APIs and exchange/crypto sources: do their terms allow display to website users?

### Takeaway
No free market-data API checked allows a company to show its data to website visitors. Alpha Vantage, Finnhub, Twelve Data Basic, FMP Basic, EODHD Free, Tiingo Starter, Marketstack Free and Massive are all personal, non-commercial or internal-only. Yahoo forbids deriving income. Exchange websites that are reachable for free (Cboe VIX history CSV, NSE IX bhavcopy, CCIL) have personal or non-commercial website terms. The legally clean free exchange data found is IEX's delayed feeds, which carry no fee. Kalshi's API is limited to a member's own trading. Polymarket is blocked in India. Crypto exchange public APIs restrict redistribution.

### Cited Findings
**Free API tiers**
- Alpha Vantage Terms §2a grants use "for personal, non-commercial use". It is "commercial use" if "You are using the Alpha Vantage Platform as or on behalf of a corporation, firm, partnership, trust or any other association and not as an individual", or if "You plan to use or provide information … as part of any type of commercial activity that allows individuals or entities other than User to access information directly or indirectly". The free `demo` key endpoint answered with JSON (observed). — [Alpha Vantage Terms of Service](https://www.alphavantage.co/terms_of_service/)
- Finnhub: "All plan listed on Finnhub website is strictly for personal use unless explicitly stated otherwise." "Personal plan can't be used by any business even internally without a written approval." "You hereby agree to not redistribute or share access to data or derived results from the data obtained from Finnhub … with anyone or any 3rd party without written approval". — [Finnhub Terms of Service](https://finnhub.io/terms-of-service)
- Yahoo API terms ("YOU SHALL NOT"): "derive income from the use or provision of the Yahoo APIs, whether for direct commercial or monetary gain or otherwise". They also bar "unlicensed trade or dealing in stocks and securities". The chart endpoint `query1.finance.yahoo.com/v8/finance/chart/INDA` answered 200 from the sandbox (observed), but that does not make it licensed. — [Yahoo Developer API Terms](https://legal.yahoo.com/us/en/yahoo/terms/product-atos/apiforydn/index.html)
- Twelve Data Basic, FMP Basic, EODHD Free/personal, Tiingo, Marketstack Free ("Non-Commercial Use") and Massive individual plans are personal or internal only. — see prior note [global_market_macro_data.md](https://twelvedata.com/pricing); [FMP](https://site.financialmodelingprep.com/api/pricing-md); [EODHD](https://eodhd.com/commercial-pricing); [Tiingo](https://www.tiingo.com/about/pricing); [Marketstack](https://marketstack.com/pricing); [Massive](https://massive.com/pricing)
- Alpaca's free plan gives IEX-only live data. Historical SIP (consolidated) data is free if the query end is at least 15 minutes old. No Alpaca clause permitting display to third parties was found. — [Alpaca Market Data API docs](https://docs.alpaca.markets/docs/market-data) (via search summary)

**IEX Exchange (the one free, licence-clean US exchange feed)**
- IEX Equities Fee Schedule (header "Effective December 1, 2026"): "TOPS Feed (Delayed) | FREE | FREE", "DEEP Feed (Delayed) | FREE | FREE" and "DEEP+ Feed (Delayed) | FREE | FREE" (access fee and non-display fee). Real-time TOPS is $1,000/month in the Market Data table, but $500 in another table on the same page, a discrepancy. Real-time DEEP is $2,500 plus $2,500 non-display. — [IEX fee schedule](https://www.iex.io/resources/trading/fee-schedule)
- IEX HIST: data "available for free download on a T+1 basis", the "most recent twelve months" downloadable, in pcap format. "By accessing or using IEX Historical Data, you agree to the IEX Historical Data Terms of Use" (terms not retrieved). — [IEX market data page](https://iextrading.com/trading/market-data/); [IEX HIST 2017 alert](https://iextrading.com/trading/alerts/2017/014/) (dated)

**Cboe (VIX)**
- The VIX daily history CSV at `cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv` is public. Observed 2026-12-06, last row `12/04/2026, 21.49, 22.42, 18.98, 21.67` (O/H/L/C). — [Cboe VIX history CSV](https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv)
- Cboe website terms §2: "You may view, print and download one copy of the Materials for your personal non-commercial use". Any other use, including "create a derivative work (for example, a financial product, service or index)", needs "Cboe's prior written consent" via "a Request to Use Cboe Content". — [Cboe Terms](https://www.cboe.com/terms)
- On FRED, VIXCLS carries the note "Copyright, 2016, Chicago Board Options Exchange, Inc. Reprinted with permission." and the tag "Copyrighted: Citation Required". — [FRED VIXCLS](https://fred.stlouisfed.org/series/VIXCLS)

**NSE IX (GIFT Nifty): free and reachable, but restricted by terms**
- Unlike nseindia.com, nseix.com answered scripted requests from the US sandbox (observed). Its JSON endpoints include `/api/derivatives-market-status`, `/api/derivatives-watch?...type=live`, `/api/historical-derivative?...` and `/api/daily-reports`. The daily reports list includes "Bhavcopy Futures" (`G_T_Bhavcopy_FO_041226.CSV`). In that file the row `FUTIDXNIFTY29-DEC-2026` has previous settlement 25770, close and settlement 25835.5, 43,333 contracts, for trade date 04-Dec-2026 (observed). — [NSE IX daily reports API](https://www.nseix.com/api/daily-reports); [NSE IX bhavcopy file](https://www.nseix.com/api/content/daily_report/G_T_Bhavcopy_FO_041226.CSV)
- NSE IX Terms of Use:
  - "No material from the Site may be copied, modified, reproduced, republished, uploaded, transmitted, posted or distributed in any form without prior written permission from NSE-IFSC."
  - "The Site and the information available on the Site may be used only for lawful purposes by individuals for personal, non-commercial use only."
  - Users may not carry out "automatic or automated data collection activities (including scraping, data mining, data extraction and data harvesting) … without our express written consent."

  — [NSE IX Terms of Use (via site API)](https://www.nseix.com/api/contents/page?url=/terms-of-use) (observed)

**Other Indian exchange and market-infrastructure sites**
- MCX's bhavcopy page returned 403 (observed). BSE's homepage returned 200, but `api.bseindia.com` returned 403 (observed). — [MCX bhavcopy](https://www.mcxindia.com/market-data/bhavcopy); [BSE](https://www.bseindia.com/)
- CCIL: "CCIL does not authorize commercial use of the data available in its website without written permission". Scraping, data mining, extraction and harvesting are not allowed. The June 2025 data-sharing policy puts commercial-feed data on the website "at a suitable lag … for use on a non-commercial basis", and says "commercial users are paid subscribers of the Data". — [CCIL terms of use](https://dr.ccilindia.com/documents/d/ccil/terms-of-use); [CCIL data-sharing policy Jun 2025](https://www.ccilindia.com/documents/d/ccil/ccil_datasharing_policy_jun25)
- LME's website returned 403 to scripts (observed). Under LME's 2026 framework, public-website display needs a licence (prior note). — [LME](https://www.lme.com/)

**Prediction markets**
- Kalshi's public market-data REST endpoint answered without auth. `KXFED` markets were listed, e.g. "Will the upper bound of the federal funds rate be above 5.50% following the Fed's Apr 28, 2027 meeting?", last price $0.83 (observed). — [Kalshi API markets](https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXFED&status=open&limit=5)
- The Kalshi Developer Agreement (v1.1) is binding on "any user of Kalshi's application programming interface". It states: "Use of Kalshi APIs is expressly limited to facilitating a members own trading on the Exchange; all other usages are disallowed". §3.1 prohibits "Collecting, caching, aggregating, or storing data or content accessed via the API except for purposes of facilitating your own trading on Kalshi. You may not share such data or content with third parties in any manner without prior written authorization from Kalshi." §3.7 prohibits "Sublicensing the API for use by a third party." — [Kalshi Developer Agreement](https://kalshi-public-docs.s3.amazonaws.com/Kalshi-Developer-Agreement.pdf)
- Polymarket's Gamma API answered without auth (observed). Its Terms §4.2 bar market data distributors from "Sell, resell, sublicense, redistribute, or otherwise commercially exploit the Data" without written agreement. Scraping with "data mining tools, robots, crawlers" is prohibited. The user licence (§5.1) is "personal, limited, revocable". — [Polymarket Terms](https://polymarket.com/tos)
- Polymarket offers official embeddable live-odds widgets from each market page (the "< >" embed link). — [Polymarket help: embeds](https://help.polymarket.com/en/articles/13364174-how-to-use-embeds)
- India blocked Polymarket in May 2026. MeitY issued a blocking order and an April 25 advisory to VPN providers about "illegal and blocked prediction market and online betting platforms". Prediction markets are treated as online money gaming under the Promotion and Regulation of Online Gaming Act 2025. A Kalshi order was reported as being prepared. — [CoinDesk, 22 May 2026](https://www.coindesk.com/markets/2026/05/22/india-cracks-down-on-prediction-markets-polymarket-goes-dark-kalshi-could-be-next); [Bloomberg, 18 May 2026](https://www.bloomberg.com/news/articles/2026-05-18/kalshi-polymarket-defy-india-ban-on-online-betting-platforms)
- PROGA 2025 §6 is titled "Prohibition of advertisement related to online money game". It covers advertisements "in any media including electronic means" that directly or indirectly promote participation. A law-firm summary puts the penalty at up to 2 years and/or ₹50 lakh (not verified against the statute). — [India Code: Act 32 of 2025](https://www.indiacode.nic.in/bitstream/123456789/22148/1/a2025-32.pdf); [Mondaq summary](https://www.mondaq.com/india/gaming/1676566/summary-promotion-and-regulation-of-online-gaming-act-2025)

**Crypto**
- CoinGecko Demo (free): 10,000 calls/month, 100 calls/minute, 1 year of daily/hourly history. The column is labelled "Attribution required". The licence cell is blank, while paid tiers say "Commercial". — [CoinGecko API pricing](https://www.coingecko.com/en/api/pricing)
- Coinbase Exchange public ticker answered: BTC-USD $46,129.62 at 2026-12-06T19:05:55Z (observed). Using the Market Data API binds you to Coinbase's Market Data Terms. An older Coinbase Pro version restricts the right to "redistribute, display, or disseminate the Market Data … or any … works … derived from the Market Data to third parties". Commercial display runs through "authorized redistribution partners". — [Coinbase Exchange ticker](https://api.exchange.coinbase.com/products/BTC-USD/ticker); [Coinbase market data terms](https://www.coinbase.com/legal/market_data) (403 to WebFetch; text via search summary); [Coinbase institutional market data](https://www.coinbase.com/institutional/market-data)
- Binance's spot API returned "Service unavailable from a restricted location according to 'b. Eligibility' in https://www.binance.com/en/terms" to the US sandbox (observed). Binance Vision datasets have their own terms, not retrieved. — [Binance API](https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT); [Binance Vision terms](https://data.binance.vision/Binance_Vision-Terms_of_Use.pdf)

### Inferences
- **For display**, FinLit has no free API route for world prices. Widgets (Q1) are the only free display channel for exchange prices. Delayed IEX TOPS is free to receive and display, but it covers only trades on IEX, a small share of US volume, so it is not the consolidated price. It also still needs the IEX data-recipient paperwork. It suits an "IEX last trade" label, not a headline price.
- **For computation**, the free API tiers are also off-limits to a company: Alpha Vantage counts any use "on behalf of a corporation" as commercial, and Finnhub bans even internal business use. Yahoo/yfinance would be a ToS breach for an income-earning site.
- **GIFT Nifty.** The NSE IX bhavcopy is technically reachable from a non-Indian cloud IP, unlike NSE. But NSE IX's site terms make any reuse personal and non-commercial only, and prohibit automated collection. A FinLit "GIFT Nifty" tile from NSE IX files would breach the terms. See the Q4 substitute.
- **Prediction-market odds.** Using Kalshi's API for display breaches its Developer Agreement. Embedding Polymarket on an Indian site risks PROGA §6 (advertisement of an online money game) and links to a blocked platform. Treat both as unusable for FinLit.
- **Crypto prices.** Show them via TradingView widgets (real-time). The CoinGecko Demo licence is unclear for commercial use, so get written confirmation before relying on it.

### Gaps
- Not retrieved: the IEX HIST Terms of Use text, Alpaca's market-data licence text, the current Coinbase Market Data Terms (403), and the Binance Vision terms.
- Nasdaq Data Link free datasets and their terms; Stooq terms (the site now has a JavaScript proof-of-work gate, per the prior note).
- MCX and LME website terms (403); the BSE website terms.
- Whether the Akuate "facts are public" reasoning (Q4) would override NSE IX's contractual terms for a user who never clicked "accept" is untested.

## Q3. Free official sources for display and computation (public domain or open licence)

### Takeaway
A strong, lawful, free macro-market stack exists: US Treasury, Fed Board (H.10 FX, H.15 rates, broad dollar index), EIA, CFTC, ECB (commercial use explicitly allowed), BoE (OGL), BoJ (new API, Feb 2026), OECD (CC BY 4.0 from July 2024), World Bank (CC BY 4.0), RBI (reproduce with acknowledgement) and NY Fed content. There are four traps:
- FRED re-publishes many copyrighted series. SP500, DJIA, NASDAQCOM and the ICE BofA spreads need pre-approval. VIXCLS, NIKKEI225, SOFR, T10Y2Y and T10YIE are tagged "Copyrighted: Citation Required".
- IMF data, including PortWatch, needs permission for commercial reuse.
- EIA spot prices are sourced from LSEG/Refinitiv, although FRED tags them public domain.
- CCIL and NSE-family data are non-commercial only.

### Cited Findings
**FRED: which series are actually free**
- FRED puts one of three tags on each series: "Public Domain: Citation Requested", "Copyrighted: Citation Required" or "Copyrighted: Pre-approval Required". "For copyrighted data in FRED, you must get permission from the original data provider … if you want to share that data or graphs made from that data for anything other than your own personal, non-commercial use." — [FRED FAQ: citing data](https://fred.stlouisfed.org/help/fred-faq/frequently_asked_questions/cite)
- "Copyrighted: Pre-Approval Required": 14,128 series. The most popular are BAMLH0A0HYM2, SP500, BAMLC0A0CM, BAMLH0A3HYC, BAMLC0A4CBBB, CSUSHPINSA (Case-Shiller), Indeed job postings, NASDAQCOM, NASDAQ100 and DJIA. — [FRED tag: pre-approval required](https://fred.stlouisfed.org/tags/series?t=copyrighted%3A+pre-approval+required)
- "Copyrighted: Citation Required": about 210,000 series. The most popular are T10Y2Y, MORTGAGE30US, SOFR, T10YIE, T10Y3M, RRPONTSYD, VIXCLS, T5YIE, NFCI and UMCSENT. — [FRED tag: citation required](https://fred.stlouisfed.org/tags/series?t=copyrighted%3A+citation+required)
- Series tagged "Public Domain: Citation Requested" (checked individually):
  - DCOILBRENTEU (EIA Brent spot);
  - DCOILWTICO (EIA WTI);
  - DTWEXBGS (Fed nominal broad dollar index, H.10);
  - DEXINUS (H.10 INR noon buying rate; latest 92.9100 on 2026-11-23, page updated 30 Nov 2026).

  These pages also show the generic line "Data in this graph are copyrighted. Please review the copyright information in the series notes before sharing." This appears to be page boilerplate; the tag is the operative signal. — [FRED DCOILBRENTEU](https://fred.stlouisfed.org/series/DCOILBRENTEU); [FRED DCOILWTICO](https://fred.stlouisfed.org/series/DCOILWTICO); [FRED DTWEXBGS](https://fred.stlouisfed.org/series/DTWEXBGS); [FRED DEXINUS](https://fred.stlouisfed.org/series/DEXINUS)
- SP500 notes: "Copyright © 2016, S&P Dow Jones Indices LLC. All rights reserved. Reproduction of S&P 500 in any form is prohibited except with the prior written permission", and FRED keeps only "10 years of daily history". — [FRED SP500](https://fred.stlouisfed.org/series/SP500)
- NIKKEI225 notes: "Downloading the data for research reports or research projects is permitted", but "if you wish to redistribute the data itself or research reports (information with Nikkei data) to the third parties/persons, the user shall report back to the Nikkei, Inc for permission." — [FRED NIKKEI225](https://fred.stlouisfed.org/series/NIKKEI225)
- `fredgraph.csv?id=DGS10` downloaded without a key over HTTP/1.1, with last row 2026-12-03 = 5.08 (observed). The series HTML pages timed out from the sandbox. — [FRED graph CSV](https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10)

**Primary US sources (public domain)**
- Fed Board: "Unless otherwise indicated, information on Board's website is in the public domain and may be copied and distributed without permission. Please cite to the Board as the source of the information." Material from non-Board sources needs their permission. — [Federal Reserve Board disclaimer](https://www.federalreserve.gov/disclaimer.htm)
- US Treasury: the daily par yield curve CSV downloaded, with row `12/03/2026 … 10 Yr 5.08 … 30 Yr 5.42` (observed). — [Treasury daily yield CSV](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_yield_curve&field_tdr_date_value=2026&page&_format=csv)
- EIA: "U.S. government publications are in the public domain … You may use and/or distribute any of our data". However, under "Protected materials", items "contributed or licensed by private individuals, companies, or organizations … may be protected by U.S. and foreign copyright laws." — [EIA copyrights and reuse](https://www.eia.gov/about/copyrights_reuse.php)
- EIA's spot-price definitions page includes a source block `pet_TD_SourceDesc_LSEG.htm`, whose content reads "Refinitiv, an LSEG business" (observed). The Brent daily XLS (`RBRTEd.xls`) downloaded (observed). — [EIA spot price definitions](https://www.eia.gov/dnav/pet/TblDefs/pet_pri_spt_tbldef2.asp); [EIA LSEG source include](https://www.eia.gov/dnav/pet/TblDefs/pet_TD_SourceDesc_LSEG.htm); [EIA Brent daily XLS](https://www.eia.gov/dnav/pet/hist_xls/RBRTEd.xls)
- CFTC public reporting (Socrata) JSON answered 200 (observed). — [CFTC public reporting API](https://publicreporting.cftc.gov/resource/6dca-aqww.json?$limit=1)

**Europe, UK, Japan, multilaterals**
- ECB: statistics are free "irrespective of any subsequent commercial or non-commercial use", provided "the source is quoted (e.g. 'Source: ECB statistics.')" and the statistics are "not modified" (prior note). The ECB API returned the USD/EUR reference rate 1.0801 for 2026-12-04 (observed). — [ECB reuse policy](https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html); [ECB Data API EXR](https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?lastNObservations=3&format=csvdata)
- BoE Database: UK Open Government Licence, with third-party data excluded (prior note). — [BoE legal](https://www.bankofengland.co.uk/legal)
- BoJ launched an API for BOJ Time-Series Data Search on February 18, 2026 (JSON/CSV). A third-party R client says no key is needed, and that public services must follow the BoJ notice, including a credit and release notification. The notice PDF was not read. — [BoJ API launch notice](https://www.boj.or.jp/en/statistics/outline/notice_2026/not260218a.htm); [bojapi R package](https://cran.nics.utk.edu/cran/web/packages/bojapi/refman/bojapi.html)
- OECD: content published from 1 July 2024 is "generally available under CC licences", by default CC BY 4.0, which permits use "for any purpose, including commercial purposes". Pre-July-2024 content is under OECD terms "similar to CC BY 4.0". Third-party data excepted. — [OECD open by default policy](https://oecd.org/en/about/oecd-open-by-default-policy.html); [OECD press release July 2024](https://www.oecd.org/en/about/news/press-releases/2024/07/oecd-data-publications-and-analysis-become-freely-accessible.html)
- World Bank: the Pink Sheet "Monthly prices December 2026 (XLS)" and "Annual prices December 2026 (XLS)" are live. The page links "Summary terms of use" and "Terms of use for Datasets" (observed). The World Bank default dataset licence is CC BY 4.0 (prior note). — [World Bank commodity markets](https://www.worldbank.org/en/research/commodity-markets); [World Bank data licences](https://datacatalog.worldbank.org/public-licenses)
- IMF: "Users may download, extract, copy, create derivative works, publish, distribute, and use Data", with attribution such as "Source: International Monetary Fund, Database Name, <<link>>". But: "For any potential commercial reuse of IMF Data, email copyright@imf.org to request permission." "If IMF Data is sold by Users as a standalone product, sellers must inform purchasers that the Data is available free of charge from the IMF." No Creative Commons licence is mentioned. — [IMF copyright and terms](https://www.imf.org/en/About/copyright-and-terms)
- NY Fed: grants "a non-exclusive license … to use, copy, and distribute Content … for your personal or business purposes". Required attribution: "© [year] Federal Reserve Bank of New York. Content from the New York Fed subject to the Terms of Use at newyorkfed.org." Listed "Use Restrictions" cover Reference Rates (SOFR etc.), Liberty Street blog posts, staff reports, the Household Debt and Credit report and the SCE. The Staff Nowcast is not on the list. — [NY Fed Terms of Use](https://www.newyorkfed.org/privacy/termsofuse)

**India**
- RBI: "The material featured on this website may be reproduced accurately and without modification, subject to appropriate acknowledgement of the RBI as the source. However, the permission to reproduce this material does not extend to any material which is identified as being copyright of a third party." — [RBI disclaimer and copyright policy](https://rbi.org.in/Scripts/Disclaimer.aspx) (observed)
- data.rbi.org.in/DBIE answered 200 (observed). No public API was found (prior note). — [RBI DBIE](https://data.rbi.org.in/DBIE/)
- FBIL's site is a JavaScript single-page app with reCAPTCHA (observed). No terms text was retrievable. — [FBIL](https://www.fbil.org.in/)
- CCIL tenor-wise G-sec yields are non-commercial only (see Q2). — [CCIL tenor-wise yields](https://www.ccilindia.com/web/ccil/tenorwise-indicative-yields)
- The Government Open Data Licence – India (GODL, gazetted February 2017) allows use "for all lawful commercial and non-commercial purposes", with attribution of provider, source and licence. — [OpenStreetMap wiki: GODL-India](https://wiki.openstreetmap.org/wiki/Government_Open_Data_License_-_India); [Wikipedia GODL template](https://www.wikipedia.org/wiki/Template:GODL-India-text)
- MoSPI API (api.mospi.gov.in) answered 200 (observed). — [MoSPI API](https://api.mospi.gov.in/)

**Precious metals**
- LBMA announced in November 2025 that historic gold, silver, platinum and palladium benchmark price tables would move from its public website to its Members' Portal. Users must confirm their licence status, or that they are using the data for non-commercial or educational purposes. Any use for valuation, pricing or products needs an IBA licence. — [LBMA: benchmark tables moving](https://www.lbma.org.uk/articles/lbma-benchmark-prices-data-tables-are-moving); [LBMA gold price](https://www.lbma.org.uk/prices-and-data/lbma-gold-price)

### Inferences
**Clean free daily stack for computation and display.** Attribute every series.
- **Rates:** Treasury yield curve (2Y/10Y/30Y). Use Fed H.15 from the Board rather than FRED's computed spreads: T10Y2Y is "Copyrighted: Citation Required", so compute the spread yourself from Treasury data.
- **Dollar:** the Fed's nominal broad dollar index (DTWEXBGS, public-domain tag, sourced to the Fed Board), as the DXY substitute. Note that DXY is an ICE trademark.
- **FX:** ECB reference rates (with "Source: ECB statistics.") and Fed H.10. Both include INR, so they give cross-checks against FBIL.
- **Oil:** EIA daily Brent, WTI and Henry Hub. FRED tags them public domain, but EIA's own source note names LSEG/Refinitiv. Keep the exposure light: daily close with attribution, no tick history resale.
- **Commodities:** World Bank Pink Sheet monthly (CC BY 4.0).
- **Positioning:** CFTC COT weekly.
- **Activity and forecasts:** OECD (CC BY) and the NY Fed Staff Nowcast (business use allowed with the attribution line).

**Use with permission only.**
- IMF (including PortWatch; see Q5): email copyright@imf.org.
- FRED copyrighted series (S&P, Dow, Nasdaq, ICE BofA, Nikkei, VIX, SOFR and FRED's computed spreads): avoid displaying them; use primary sources instead.

**India 10-year G-sec.**
- Free and lawful: RBI publications (e.g. WSS/DBIE tables), reproduced unmodified with "Source: RBI".
- Non-commercial only: CCIL.
- Unclear: FBIL.
- The 10Y benchmark yield can also be derived from FinLit's own bhavcopy store if NSE debt-segment prices are present. Not verified.

**Gold.** No free official daily gold series with clear commercial rights was found. Options:
- World Bank monthly gold (CC BY; the underlying is LBMA, so the attribution chain is uncertain);
- a TradingView CFD widget (XAUUSD) for display.

### Gaps
- BIS, Eurostat and UNCTADstat licence texts; the BoJ API notice text; the CFTC website copyright statement. CFTC data is presumably US-government public domain, but this was not verified.
- FBIL terms (the site is JavaScript-only). The NSDL FPI terms; the RBI DBIE-specific terms, beyond the rbi.org.in policy.
- India VIX: no lawful free source beyond NSE (which blocks AWS and has restrictive terms) was found.
- US Mint pricing: not researched.
- FRED DGS10's tag was not individually checked. H.15 is Board data, and the Board is public domain.

## Q4. Building FinLit's own numbers lawfully: facts doctrine, proxies, own indices, scraping risk

### Takeaway
Raw closing prices are facts. They are not copyrightable in the US (Feist), and India follows a "minimum creativity" test (Eastern Book Company v. Modak). The Delhi High Court (Akuate v. Star India, 2013) refused any "hot news" right in public factual information. The real constraints are contracts and computer-access law, not copyright:
- every data source's terms of use (TradingView, Yahoo, NSE IX, Cboe, Kalshi);
- exchange licences, which bind licensees and pass down to their subscribers;
- India's IT Act §43, which imposes civil liability for downloading or extracting data from a computer system without the owner's permission.

So FinLit should build its own numbers only from official/open sources and from data it lawfully holds: its NSE bhavcopy store and the RBI/FBIL rupee rate. Overnight India sentiment should come from US-listed India ETFs and ADRs shown via widgets, not from GIFT Nifty files.

### Cited Findings
- Feist (US Supreme Court, 1991): "facts are not copyrightable", while "compilations of facts generally are", but only where the selection or arrangement is original. "Since facts do not owe their origin to an act of authorship, they are not original and, thus, are not copyrightable." Rural's listings "lack[ed] the modicum of creativity necessary". — [Feist, 499 U.S. 340 (Cornell LII)](https://www.law.cornell.edu/supremecourt/text/499/340)
- Eastern Book Company v. D.B. Modak, (2008) 1 SCC 1: the Indian Supreme Court rejected "sweat of the brow" and adopted a minimum-creativity standard for derivative works. — [Supreme Court judgment PDF](https://api.sci.gov.in/jonew/judis/30019.pdf); [LawFoyer summary](https://lawfoyer.in/eastern-book-company-ors-v-d-b-modak-anr-air-2008-sc-809-2008-1-scc-1-2008-air-scw-49/)
- Akuate Internet Services v. Star India (Delhi HC Division Bench, 30 Aug 2013): "one can 'monetize' or license only that over which one has property rights". There were no exclusive rights in match information or "hot news". Claims beyond the Copyright Act were precluded by §16. A 2014 report said Star appealed to the Supreme Court; the outcome was not found. — [Delhi HC judgment PDF](https://delhihighcourt.nic.in/app/case_number_pdf/2013:DHC:4289-DB/SRB30082013FAOOS1532013.pdf); [SpicyIP summary](https://spicyip.com/2013/09/delhi-hc-rejects-hot-news-doctrine.html); [SpicyIP 2014](https://spicyip.com/2014/01/guest-post-dow-jones-and-msm-resurrect-the-hot-news-doctrine.html)
- IT Act §43(b): a person who, without the owner's permission, "downloads, copies or extracts any data" from a computer system is liable to pay compensation. It becomes a §66 offence only if done dishonestly or fraudulently. A 2025 Rajya Sabha answer cites §43 penalties for unauthorised access. Commentators say §43 has not been definitively applied to scraping of public pages. — [Law.asia: legality of data scraping in India](https://law.asia/india-data-scraping-regulation/); [Rajya Sabha PQ 267, 7 Feb 2025](https://rsdebate.nic.in/bitstream/123456789/758404/1/PQ_267_07022025_U558_p280_p280.pdf); [S.S. Rana: data scraping in India](https://ssrana.in/articles/data-scraping-issues-india/)
- Site terms that expressly ban scraping:
  - TradingView §12, including "undocumented endpoints" — [TradingView Terms](https://www.tradingview.com/policies/);
  - NSE IX — [NSE IX terms](https://www.nseix.com/api/contents/page?url=/terms-of-use);
  - CCIL — [CCIL terms](https://dr.ccilindia.com/documents/d/ccil/terms-of-use);
  - Polymarket — [Polymarket Terms](https://polymarket.com/tos).
- Exchange data licences bind the recipient. NSE says it "is the sole owner of the Market Data" and authorises use through NSE Data. Its non-display policy requires agreements for index creation and other uses. — [NSE data sharing and usage policy](https://nsearchives.nseindia.com/web/sites/default/files/inline-files/NSE_Data_Sharing%26Usage_Policy.pdf); [NSE non-display policy](https://nsearchives.nseindia.com/web/sites/default/files/inline-files/Non_Display_Policy.pdf)
- US-listed India ETF INDA is visible in Yahoo's chart meta as `"exchangeName":"BTS","fullExchangeName":"Cboe US"` (observed). US ETFs and ADRs are in TradingView widgets as delayed NYSE, NASDAQ and Arca data via Cboe One (Q1). CTA delayed data carries no display-unit fees (prior note). — [Yahoo chart API INDA](https://query1.finance.yahoo.com/v8/finance/chart/INDA?range=5d&interval=1d); [TradingView markets: North America](https://www.tradingview.com/widget-docs/markets/north-america.md); [CTA delayed data policy](https://ctaplan.com/publicdocs/ctaplan/Policy_Delayed_Market_Data.pdf)
- ECB reference rates may be reused commercially if sourced and "not modified". The Fed Board's H.10 and the broad dollar index are public domain. — [ECB reuse policy](https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html); [Fed Board disclaimer](https://www.federalreserve.gov/disclaimer.htm)

### Inferences
**Overnight India sentiment without GIFT Nifty.**
- *Display:* a TradingView widget row of INDA, EPI, SMIN, INFY, WIT, HDB, IBN and RDY (delayed), plus USD/INR from the widget's real-time FX.
- *Compute:* "ADR premium/discount vs Indian close". Use FinLit's own NSE closes for INFY/WIPRO/HDFCBANK/ICICIBANK/DRREDDY and the RBI/FBIL rupee rate, against the US closes. The US closes are the gap: no free licensed source for them was found (see Gaps).
- *Fallback:* publish only the derived spread, computed from facts that FinLit records itself. This is legally arguable under Feist/Akuate, but the risk sits in the terms of whichever vendor supplied the US close. IEX HIST (free, T+1) is lawful but prices IEX trades only.

**Own dollar gauge.** Use the Fed's broad dollar index directly (public domain), or compute a "FinLit dollar gauge" from ECB reference rates with the label "computed by FinLit from ECB reference rates (Source: ECB statistics)". Do not call it DXY; that is an ICE mark.

**Own commodity basket.** Build it from the World Bank Pink Sheet (monthly, CC BY) plus EIA daily Brent, WTI and Henry Hub (public domain, LSEG-sourced caveat). Weight it by India's import basket from Commerce TradeStat (Indian government data). Label it as FinLit's construction.

**"World equity tracker" from free ETF closes.**
- For a display-only version, use TradingView widgets of country ETFs (EWJ, EWT, EWY, FXI, EEM, VGK, SPY).
- A computed version (returns, correlations) needs a lawful daily-close source. That is the same gap as above.

**Betas, analogs and event studies on Indian stocks.** Run them against:
- FinLit's own NSE store;
- official free drivers: Treasury yields, Fed dollar index, EIA oil, ECB/H.10 FX, CFTC positions, OECD/NY Fed nowcasts.

These are all licence-clean. Only world equity-index levels and futures are missing; use the CFD widgets for visuals.

**Replacement map for the paid items.**

| Paid item | Free replacement | Limitation |
|---|---|---|
| Twelve Data Venture | TradingView widgets (display) plus official public-domain/open series (compute) plus own NSE store | Lose computed analytics on world index levels and US ETF closes |
| GIFT Nifty | US India ETFs and ADRs (widget display) | No lawful free GIFT Nifty; NSE IX terms forbid reuse |
| ICE Brent futures | EIA Brent spot (daily, public-domain tag) plus a TradingView CFD widget for intraday | — |
| LBMA gold | TradingView XAUUSD CFD widget; World Bank monthly | — |
| CME FedWatch | See Q5 | — |

### Gaps
- No free, licence-clean source of consolidated daily closes for US ETFs and ADRs was confirmed for computation. Candidates to check in writing:
  - IEX HIST terms (IEX-only prices);
  - Alpaca's free historical SIP bars (licence text not found);
  - issuer websites (iShares INDA daily NAV/close), whose terms were not checked.
- India has no sui generis database right in the sources found, but this was not confirmed against the 1957 Act's "compilation including computer databases" provisions in this session.
- Whether a browse-wrap ToS (never clicked) binds a scraper under Indian contract law was not researched.
- The outcome of Star India's appeal in Akuate was not found.

## Q5. Free substitutes for paid expectations data, PMI and freight

### Takeaway
- **Policy expectations and consensus:**
  - *Free and lawful for commercial display:* the Fed's own projections (SEP, public domain), the NY Fed Staff Nowcast (business use allowed with attribution), the ECB SPF (ECB reuse policy), the RBI's bi-monthly Survey of Professional Forecasters (reproduce with acknowledgement), OECD/World Bank forecasts (CC BY), and FinLit's own Treasury-bill-implied rate path, labelled as a heuristic.
  - *Not free for commercial gain:* Atlanta Fed GDPNow and Market Probability Tracker, and the Cleveland Fed inflation nowcast. Their terms limit reproduction to non-commercial use, so FinLit can cite and link but not systematically reproduce them.
  - *Unusable:* Kalshi and Polymarket (terms plus India's 2026 ban).
- **PMI:** ISM and S&P Global restrict reproduction. India's own activity data (GST, IIP, power demand, auto retail) is the free signal.
- **Freight:** Drewry WCI headlines are free with registration and citation. IMF PortWatch daily chokepoint transits are free to download, but commercial reuse needs IMF permission, contrary to the "CC BY" assumption. FBX sits under Baltic Exchange licensing. SCFI values are not in the page HTML, and the page carries an all-rights-reserved notice.

### Cited Findings
**Market-implied and nowcast**
- Atlanta Fed terms: "The Bank hereby grants permission to reproduce Bank-owned content … without limitation as to number, provided that such reproductions are not for commercial gain or monetary profit" and "appropriate attribution … is made". Also: "creating derivative works from the material on this website is expressly prohibited", and "The Bank cannot grant permission to use copyrighted material" of third parties. The MPT is built on CME options data (prior note). — [Atlanta Fed Terms of Use](https://www.atlantafed.org/en/terms-of-use)
- Cleveland Fed: reproduction is allowed "so long as both of the following apply": "The information is used for noncommercial, personal, or educational purposes only (i.e., not for private gain)" and "appropriately credited". Inflation nowcasting is published daily for CPI and PCE. — [Cleveland Fed privacy and terms](https://www.clevelandfed.org/privacy); [Cleveland Fed inflation nowcasting](https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting)
- NY Fed: licence for "personal or business purposes" with the attribution line. The Staff Nowcast page answered 200 and is not among the listed Use Restrictions. — [NY Fed Terms of Use](https://www.newyorkfed.org/privacy/termsofuse); [NY Fed Staff Nowcast](https://www.newyorkfed.org/research/policy/nowcast)
- Fed Board content (including the FOMC Summary of Economic Projections) is "in the public domain and may be copied and distributed without permission", with citation. — [Fed Board disclaimer](https://www.federalreserve.gov/disclaimer.htm)
- Philadelphia Fed SPF: "the oldest quarterly survey of macroeconomic forecasts in the United States". The latest is the "Fourth Quarter 2026 Survey of Professional Forecasters / November 2026". Downloads include mean, median, dispersion and individual forecasts. The only rights language is "Copyright 2026. All rights reserved. Federal Reserve Bank of Philadelphia." — [Philadelphia Fed SPF](https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/survey-of-professional-forecasters)
- RBI SPF: a bi-monthly survey. The 98th round (January 2026) had 44 panellists, with median real GDP growth of 7.5% for 2025-26 and 6.8% for 2026-27. A later 2026 round shows 2026-27 GDP 6.6% and 2027-28 7.0%. Releases are reusable under RBI's copyright policy (Q3). — [RBI SPF release](https://www.rbi.org.in/scripts/PublicationsView.aspx?id=23786); [RBI SPF release](https://www.rbi.org.in/scripts/PublicationsView.aspx?id=24072) (figures from search snippets; which round sits at which release ID was not confirmed)
- Kalshi's API is unusable for display (Developer Agreement), and Polymarket is blocked in India (Q2). — [Kalshi Developer Agreement](https://kalshi-public-docs.s3.amazonaws.com/Kalshi-Developer-Agreement.pdf); [CoinDesk](https://www.coindesk.com/markets/2026/05/22/india-cracks-down-on-prediction-markets-polymarket-goes-dark-kalshi-could-be-next)

**PMI**
- ISM: users "may not create, recreate, distribute, incorporate in other work, or advertise an index or any portion of the ISM® PMI® Reports … content" without prior written authorization from ISM Research. — [ISM PMI report page](https://www.ismworld.org/supply-management-news-and-reports/reports/ism-pmi-reports/services/november/) (via search snippet)
- S&P Global/HCOB/HSBC PMIs: reproduction is prohibited without permission. The headline is free to read and sub-indices are paid (prior note). — [S&P Global MI citation policy](https://sandpglobal-spglobal-live.cphostaccess.com/marketintelligence/en/legal/disclosures)
- India activity signals, reachability from the US sandbox (observed):
  - GST statistics page `gst.gov.in/download/gststatistics`: 200.
  - PIB: 200.
  - FADA (auto retail): 200.
  - MoSPI API (IIP, CPI): 200.
  - E-way bill statistics page: 403.
  - Grid-India report pages: timed out. Possibly geo-restricted; try from an Indian IP.
  - SIAM: timed out.

  Government data on data.gov.in falls under GODL (commercial use allowed). — [GST statistics](https://www.gst.gov.in/download/gststatistics); [FADA](https://www.fada.in/); [e-way bill statistics](https://docs.ewaybillgst.gov.in/Others/EWBStatistics.html); [Grid-India](https://grid-india.in/); [GODL-India](https://wiki.openstreetmap.org/wiki/Government_Open_Data_License_-_India)

**Freight and shipping**
- IMF PortWatch daily chokepoint data is available through a public ArcGIS FeatureServer (`Daily_Chokepoints_Data`), with no key needed (observed). Fields include `n_container`, `n_dry_bulk`, `n_tanker`, `n_total` and `capacity`. Latest date 2026-11-29: Suez 41 transits, Bab el-Mandeb 23, Strait of Hormuz 3, Malacca 204, Cape of Good Hope 66, Panama 28, Gibraltar 132. The Hormuz value is unusually low; it was not interpreted here and should be checked against IMF notes. — [PortWatch ArcGIS query](https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Chokepoints_Data/FeatureServer/0/query?where=1%3D1&outFields=date,portname,n_total,capacity&orderByFields=date%20DESC&resultRecordCount=8&f=json)
- PortWatch on HDX: licence "Other", pointing to `https://www.imf.org/en/about/copyright-and-terms`; source "UN Global Platform; IMF PortWatch"; update frequency 7 days; coverage 2019-01-01 to 2026-11-29 (observed via the HDX API). Under the IMF terms, commercial reuse needs an email request to copyright@imf.org (Q3). — [HDX PortWatch dataset](https://data.humdata.org/dataset/daily-chokepoint-transit-calls-and-shipment-volume-estimates); [IMF copyright and terms](https://www.imf.org/en/About/copyright-and-terms)
- Drewry World Container Index: published weekly. Latest (Thu 03 Dec 2026): "rose 7% to $4,308 per 40ft container this week". It is listed under "FREE Trackers and Indices" but needs a free login. Citation format: "Source: Drewry World Container Index, [Drewry Supply Chain Advisors]"; "All Rights Reserved". — [Drewry WCI](https://www.drewry.co.uk/supply-chain-advisors/supply-chain-expertise/world-container-index-assessed-by-drewry)
- FBX is produced with the Baltic Exchange (Freightos is calculating agent). The Baltic Exchange data policy says re-distribution is permitted only "to the extent specifically permitted under the terms of the level of your subscription". The Freightos page returned a bot-verification interstitial (observed). — [Baltic Exchange data policy](https://balticexchange.com/en/site-services/data-policy.html); [Baltic Exchange FBX page](https://www.balticexchange.com/en/data-services/market-information0/container-services.html)
- SCFI page: "Previous Index" and "Current Index" fields are blank in the HTML (the values load by script); "© 2001-2026 Shanghai Shipping Exchange Institute … All Rights Reserved"; no reuse terms found. — [SSE SCFI](https://en.sse.net.cn/indices/scfinew.jsp)

### Inferences
**"Fed odds" tile** (replaces CME FedWatch). Show:
1. the latest FOMC SEP median dot path (public domain);
2. a FinLit-computed "market-implied path from Treasury bills", from the public-domain Treasury curve, labelled as a heuristic and not a probability;
3. text links to CME FedWatch and the Atlanta Fed MPT. Linking is not reproduction, but the Atlanta Fed's terms bar reproduction "for commercial gain".

**"Consensus" column in the calendar.** Use:
- the RBI SPF medians for India (GDP, CPI);
- Fed SEP, ECB SPF, OECD and World Bank forecasts for global;
- for US data releases, the Philly SPF quarterly median (rights unclear: "All rights reserved", so cite-and-link) or the NY Fed Staff Nowcast (business use allowed).

Label these as "survey/official forecast", not "market consensus".

**PMI replacement.** A FinLit "India activity pulse", built from GST collections, the IIP (MoSPI API), power demand (Grid-India, from an Indian egress) and auto retail (FADA). For global PMIs, a one-line attributed mention of the headline number with a link to the press release, with no stored history (prior-note practice).

**Freight.** Keep these as attributed, low-volume mentions:
- Drewry WCI weekly headline, cited with Drewry's format;
- PortWatch chokepoint transit counts, computed internally;
- for public display, either ask the IMF (copyright@imf.org; it is free and the IMF encourages notification), or show only FinLit-written commentary (e.g. "Hormuz transits far below the 2025 average"), not the IMF series itself.

### Gaps
- The ECB SPF reuse status was inferred from the ECB statistics policy, not checked on the SPF page.
- The Philly Fed terms page was not retrieved. The UNCTAD maritime data licence was not checked.
- Whether the IMF grants PortWatch commercial reuse free of charge is unknown. The terms say to email.
- The Freightos FBX free-tier terms could not be read (bot interstitial).
- The source of the 3-transit Hormuz count on 2026-11-29 (real disruption vs data artefact) was not investigated.
- The RBI MPC 2026-27 schedule and the latest RBI SPF round number and date were not confirmed.

## Q6. Free economic calendars

### Takeaway
A lawful free calendar is best built from official release calendars: Fed/FOMC, BEA, Census, ECB, BoE, BoJ, MoSPI and RBI. BLS is reachable only through its API or a browser, because it blocks scripted page fetches. For an embedded calendar with forecasts, the TradingView Economic Calendar widget is free (sign-in needed to copy the code; branding stays). Trading Economics' guest API has been discontinued. Investing.com's calendar widget has unclear terms. FMP free has no calendar. Finnhub is personal-only. Nasdaq's calendar JSON is an undocumented internal endpoint.

### Cited Findings
- Official calendar pages that answered 200 to scripted fetches (observed):
  - BEA release schedule — [BEA schedule](https://www.bea.gov/news/schedule)
  - Census economic indicators calendar — [Census calendar](https://www.census.gov/economic-indicators/calendar-listview.html)
  - ECB statistical calendar — [ECB statistical calendar](https://www.ecb.europa.eu/press/calendars/statscal/html/index.en.html)
  - BoJ calendar — [BoJ calendar](https://www.boj.or.jp/en/about/calendar/index.htm)
  - BoE upcoming — [BoE upcoming](https://www.bankofengland.co.uk/news/upcoming)
  - MoSPI advance release calendar — [MoSPI ARC](https://www.mospi.gov.in/advance-release-calendar)
- BLS's news-release schedule returned 403 to scripted access (observed). — [BLS schedule](https://www.bls.gov/schedule/news_release/)
- FOMC 2026-2027 dates are on the Fed's calendar page (prior note); Board content is public domain. — [Fed FOMC calendars](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm); [Fed Board disclaimer](https://www.federalreserve.gov/disclaimer.htm)
- TradingView Economic Calendar widget: "Keep an eye on key upcoming economic events … set up filters … selecting for event importance and affected currencies". It is now a Web Component, and "Copying the embed code requires signing in to a free TradingView account." — [TradingView Economic Calendar widget](https://www.tradingview.com/widget-docs/widgets/calendars/economic-calendar.md) (observed)
- Trading Economics: `api.tradingeconomics.com/calendar?c=guest:guest` returned "We are sorry, but the guest account has been discontinued. Please subscribe to a plan" (HTTP 410, observed). — [Trading Economics API](https://api.tradingeconomics.com/calendar?c=guest:guest&f=json); [TE API pricing](https://tradingeconomics.com/api/pricing.aspx)
- Nasdaq: `api.nasdaq.com/api/calendar/economicevents?date=2026-12-07` returned JSON with columns "Actual", "Consensus" and "Previous" (observed). It is undocumented, and nasdaq.com's terms were not checked. — [Nasdaq economic events endpoint](https://api.nasdaq.com/api/calendar/economicevents?date=2026-12-07)
- The Investing.com webmaster tools include an Economic Calendar widget, under the Fusion Media data disclaimer quoted in Q1. The economic calendar page returned 403 to scripts. — [Investing.com webmaster tools](https://www.investing.com/webmaster-tools)
- FMP Basic has no Economic Data Releases Calendar; Starter covers 1 year, under a personal licence. Finnhub's /calendar/economic sits on a personal-use licence. — [FMP pricing md](https://site.financialmodelingprep.com/api/pricing-md); [Finnhub Terms](https://finnhub.io/terms-of-service)

### Inferences
- **Two-layer calendar.**
  - Layer 1, built by FinLit: dates and times scraped from official calendars by a nightly job, with actual values filled from official APIs (BLS/BEA/MoSPI) and forecasts from the Q5 survey sources.
  - Layer 2, display-only: an embedded TradingView Economic Calendar widget for market "Forecast" figures, which FinLit cannot store.
- **Do not use the Nasdaq internal endpoint.** It is an undocumented endpoint, which is exactly the kind of access TradingView-style terms ban. The legal status of using it for Nasdaq was not checked.

### Gaps
- The RBI MPC 2026-27 meeting schedule and the BLS 2027 schedule were not fetched.
- Investing.com calendar widget terms (403).
- Whether the TradingView calendar widget shows forecast/consensus columns could not be confirmed without a browser.
- Census/BEA calendar machine-readable formats (iCal/JSON) were not checked.
