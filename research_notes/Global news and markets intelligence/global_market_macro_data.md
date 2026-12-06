# Global market data and global macro data sources for a small Indian fintech site (as of December 2026)

Context: FinLit Ventures (finlitventures.com). One AWS EC2 server in Sydney behind Cloudflare, small budget, Indian retail audience. Goals: a "world markets" dashboard (Bloomberg WEI/GMM style) and an engine that explains how world moves reach Indian sectors and stocks. Research date: 2026-12-06. Where a figure comes from a third party or an older document, it is marked. "Observed" means I fetched the URL from a cloud sandbox on 2026-12-06.

## Q1. Market-data APIs for world indices, index futures, US-listed Indian ADRs (INFY, WIT, HDB, IBN, RDY) and sector ETFs: coverage, delay, limits, prices, display rights

### Takeaway
Almost every cheap retail API tier (Twelve Data individual, FMP, EODHD personal, Tiingo, Alpha Vantage, Massive individual, Finnhub free) is licensed for personal or internal use only. Showing the data to website visitors, paid or not, needs a business or display licence. The cheapest published options with external display rights are Twelve Data "Venture" ($149/mo, or $124/mo billed annually) and, for crypto, CoinGecko Basic ($35/mo). EODHD's display-capable plan is $2,499/mo, and its $499/mo "internal" plan forbids display. Massive (the new name of Polygon.io) charges $2,499/mo for Stocks Business. FMP and Finnhub require custom display or enterprise deals.

### Cited Findings
**Twelve Data**
- Individual plans (prices per month, monthly billing / annual billing): Basic $0 (8 credits/min, 800/day); Grow $29/$24 (55 credits/min), $49/$41 (144), $79/$66 (377); Pro $99/$82 (610), $149/$124 (987), $229/$191 (1,597); Ultra $329/$274 (2,584), $499/$416 (4,181), $999/$832 (10,946). Paid plans have no daily cap. Markets: Basic 3, Grow 27, Pro 76, Ultra 85. Basic has real-time US equities and ETFs, FX and crypto. Grow adds real-time US stocks and end-of-day (EOD) global equities and ETFs. Pro adds real-time EU and delayed Australian data. — [Twelve Data pricing](https://twelvedata.com/pricing)
- Licence terms on individual plans: "licensed for personal or internal use", and the data is not shown outside your organisation. Basic is not licensed for commercial use. Showing data to "customers, app or website users, or the public" requires a business plan. Exchange add-ons cost $99 to $24,000 per year, for example Cboe EDGX non-professional from $240/yr. Cboe Europe 15-minute delayed data costs from $250/yr and is for internal use only. — [Twelve Data pricing](https://twelvedata.com/pricing)
- Business plans: Venture $149/mo ($124 billed annually), 610 credits/min, 76 markets; Venture $299 ($248), 1,597 credits/min; Venture $499 ($414), 2,584 credits/min; Enterprise from $1,099 ($912); Enterprise+ is custom. Venture includes "External display data access". Enterprise includes "External distribution market data". Venture covers "EOD global equities and ETFs", real-time US stocks, real-time EU data and delayed Australian data. Add-ons: US Equities external distribution from $2,400/yr; US Equities white-label from $9,600/yr; IEX TOPS uncontrolled distribution from $1,188/yr; ASX external from $600/yr. "EOD prices – external distribution" is custom-priced. — [Twelve Data business pricing](https://twelvedata.com/pricing-business)

**Massive (formerly Polygon.io)**
- polygon.io/pricing now returns a 301 redirect to massive.com/pricing (observed). — [polygon.io/pricing → massive.com](https://massive.com/pricing)
- Individual plans: Stocks Advanced $199/mo (real-time, 20+ years of history, websockets), "Individual use only". — [Massive pricing](https://massive.com/pricing)
- Business plans: Stocks Business $2,499/mo with "No Exchange Fees or Approvals". It covers US only and uses real-time "Fair Market Value" rather than exchange prices. Add-ons: Full Market Delayed (15-min, all US exchanges) $499/mo, Nasdaq Basic $1,999/mo, IEX $499/mo, and "additional exchange fees apply" to these. Qualifying startups get 25% or more off the first year. — [Massive business](https://massive.com/business)

**Financial Modeling Prep (FMP)**
- Personal plans (all marked "Licence – Personal"): Basic free, 250 calls/day, EOD, 5 years of history. Starter $29/mo (about $19/mo annual), 300/min, real-time, 5 years. Premium $69 (about $49), 750/min, 30+ years. Ultimate $139 (about $99), 3,000/min, 30+ years. — [FMP pricing (markdown)](https://site.financialmodelingprep.com/api/pricing-md)
- What each tier covers. Index quotes on Basic, Starter and Premium are limited to "^GSPC, ^DJI, ^IXIC (+6 more)", and "All Index Quotes" is Ultimate only. Commodities quotes are limited to "BZUSD, SIUSD, ESUSD (+1 more)" except on Ultimate. Forex quotes are full from Starter, but batch forex is Ultimate only. Market cap and quotes are "US only" on Starter, "US, UK & Canada" on Premium, and full on Ultimate. Treasury Rates and Economics Indicators are on all plans. The Economic Data Releases Calendar is not on Basic, covers up to 1 year on Starter and is full on Premium. The Earnings Calendar covers 1 year US-only on Starter, 5 years US/UK/Canada on Premium and is full on Ultimate. — [FMP pricing (markdown)](https://site.financialmodelingprep.com/api/pricing-md)
- Display rights: "displaying or redistributing data sourced from FMP requires a specific Data Display and Licensing Agreement". Paying for an individual plan does not change this. — [FMP pricing (commercial view)](https://site.financialmodelingprep.com/developer/docs/pricing?planType=commercial); [FMP insight: public app/website](https://site.financialmodelingprep.com/insights/platform/can-you-use-fmp-data-in-a-public-app-website-or-client-dashboard) (seen via search snippet; WebFetch returned 403)
- Bandwidth limits over a trailing 30 days: Free 500MB, Starter 20GB, Premium 50GB, Ultimate 150GB, Enterprise 1TB+ (search summary of the FMP pricing page). — [FMP pricing](https://site.financialmodelingprep.com/developer/docs/pricing?planType=commercial)

**EODHD**
- Personal plans: Free $0 (20 calls/day, 1 year of EOD history, live data 15-min delayed). EOD Historical All-World $19.99/mo ($199/yr). EOD+Intraday All-World Extended $29.99 ($299.90/yr). Fundamentals $59.99. All-In-One $99.99 ($999.90/yr). Paid plans get 100,000 calls/day, 1,000 requests/min and 30+ years of history. EOD covers stocks, ETFs, FX, crypto and indices. Commodities are on all plans. US Treasury yields are on all plans. The economic data (39 indicators), interest rates and corporate calendar are only in Fundamentals and All-In-One. The site says data "is not necessarily real-time nor accurate." — [EODHD pricing](https://eodhd.com/pricing)
- Commercial plans: "Commercial Internal use – Single-company use" $499/mo ($4,990/yr). "Commercial Enterprise – Scale & delivery" $2,499/mo ($24,990/yr). Bespoke from $499/mo. The site says: "With the internal-usage package, data may only be used inside your company. Displaying it or sharing it with people outside your company is not permitted." EOD and delayed data come "through direct contracts with 60+ exchanges", and "CFDs (stocks, indices…) and Forex are not provided by exchanges but rather by market makers." — [EODHD commercial pricing](https://eodhd.com/commercial-pricing)
- Commercial use covers "any display or distribution of the data to others, including in apps, websites and products". — [EODHD commercial vs personal](https://eodhd.com/financial-apis/commercial-vs-personal-license-use) (via search snippet)

**Tiingo**
- Starter $0: 50 requests/hour, 1,000/day, 500 unique symbols/month, 1GB/month. Power $30/mo: 10,000/hour, 100,000/day, 40GB. Coverage: 110,707 securities, US and Chinese stocks, 61,090 ETFs and mutual funds, and 30+ years of price history. Individual licence: $30/mo or $300/yr, "Internal Use Only". Internal commercial use: $50/mo or $499/yr. Redistribution is priced separately through sales. — [Tiingo pricing](https://www.tiingo.com/about/pricing)

**Alpha Vantage**
- Free tier: 25 requests/day. Premium tiers: $49.99/mo (75 requests/min), $99.99 (150), $149.99 (300), $199.99 (600), $249.99 (1,200). Real-time and 15-minute-delayed US data need an entitlement, and the page frames this as "personal use". — [Alpha Vantage premium](https://www.alphavantage.co/premium/)

**Finnhub**
- The official pricing page did not render for scraping (observed). Its search snippet shows Free $0 and All-In-One $2,500/mo, both with a "Personal Use" licence. A June 2026 third-party comparison instead says All-In-One costs $3,500/mo billed annually. — [Finnhub pricing](https://finnhub.io/pricing); contradicted by [ROIC.ai comparison](https://www.roic.ai/blog/finnhub-alternative-roic-ai-vs-finnhub-api)

**Marketstack**
- Free: 100 requests/mo, EOD, 1 year, "Non-Commercial Use". Basic: $9.99/mo ($8.99 billed annually), 10,000 requests/mo, 10 years, labelled "Commercial Use", IEX intraday (US), indices, bonds. Professional: $49.99 ($43.99), 100,000 requests/mo, real-time updates, commodity prices. Business: $149.99 ($127.99), 500,000 requests/mo. Each tier charges for overage per request. — [Marketstack pricing](https://marketstack.com/pricing)

**Databento** (futures and US equities, institutional-grade)
- Live CME data has been subscription-only since April 16, 2025, and the Standard plan launched at $179/mo. A price update took effect June 22, 2026, with a listed CME Globex MDP 3.0 rate of $199. Historical data is pay-as-you-go. The licensing table shows CME commercial distribution fees of $973 per exchange plus $2,170 distribution, plus $35.40 per personal user or $119.80 per commercial user. — [Databento CME plans](https://databento.com/blog/introducing-new-cme-pricing-plans); [Databento live CME announcement](https://roadmap.databento.com/announcements/live-cme-data-is-now-open-to-all-users-starting-at-3265month); [Databento fees](https://databento.com/legal/user-agreement/fees.md) (via search summary)

**Yahoo Finance (unofficial, used through yfinance) and Stooq**
- Yahoo does not publish request limits. yfinance users reported HTTP 429 errors after about 950 tickers (Nov 2024 thread). Third-party sources say Yahoo's terms bar earning income from the APIs without written permission. — [yfinance discussion #2431](https://github.com/ranaroussi/yfinance/discussions/2431); [Massive vs yfinance](https://massive.com/compare/massive-vs-yfinance) (vendor source, so biased)
- Stooq now serves a JavaScript proof-of-work browser check ("This site requires JavaScript to verify your browser") on its quote and CSV pages, so plain scripted downloads fail (observed 2026-12-06). — [stooq.com](https://stooq.com/q/d/?s=^spx)

**TradingView embed widgets**
- "We are only allowed to stream delayed data", because exchanges charge website operators for real-time data. "Forex and crypto data is real-time." "Paid upgraded plans do not affect the data in the widgets." Some symbols are "only available on TradingView" and cannot appear in widgets. There is no data API, and data cannot be exported. For real-time data on your own site you must "contact the exchange directly". — [TradingView widget data FAQ](https://www.tradingview.com/widget-docs/faq/data/)
- The attribution text, link and logo can only be removed or changed by contacting TradingView ("There are several options, contact us using this form"). Widgets need JavaScript, so they do not work in newsletters. — [TradingView widget general FAQ](https://www.tradingview.com/widget-docs/faq/general/)

### Inferences
- For a public world-markets panel with EOD or delayed index levels, a legal low-cost route is: TradingView widgets for the live visual (TradingView carries the exchange licensing, the site shows its branding, nothing can be stored or computed), plus a commercially licensed API for the numbers the engine computes on. Twelve Data Venture is the only published sub-$200/mo plan found that says "external display". Its "EOD prices – external distribution" add-on is custom-priced, so the global-index EOD display right needs written confirmation before launch.
- Marketstack labels its $9.99 Basic tier "Commercial Use", but the page does not say that displaying data to third parties is allowed. Treat this as unverified until confirmed in writing.
- All five ADRs (INFY, WIT, HDB, IBN, RDY) and the US sector ETFs (XLE, SOXX, etc.) are US-listed. US 15-minute-delayed last-sale data carries no CTA display-unit fees (see Q2). So US ADRs and ETFs are the cheapest "global" items to display legally. Index values (S&P 500, Nikkei, Hang Seng) are the expensive part.
- Massive's "Fair Market Value" product avoids exchange fees, but it is a derived price, not the official exchange last sale. Label it that way if it is used.

### Gaps
- Barchart OnDemand, Intrinio, Nasdaq Data Link and Investing.com: no current 2026 pricing or display terms were retrieved. Investing.com has no public API, and its terms were not checked.
- Whether GIFT Nifty (NSE IX) and Indian indices are available inside TradingView widgets was not confirmed.
- I could not read FMP's actual display-agreement price or Finnhub's verified current price list; the pages were 403 or JavaScript-rendered.

## Q2. Exchange and index-provider licensing: delayed vs real-time display fees, non-display fees, attribution and delay labels (the "fee traps")

### Takeaway
US equity last-sale and quote data delayed 15 minutes is cheap to display (no CTA display-unit fees). Index values, futures (CME, ICE), metals (LME) and some index families (FTSE Russell) are fee-liable even when delayed. CME ended free delayed-website packages in April 2025. ICE charges about $3,000 for public display of delayed data (delayed means at least 10 minutes). LME's 2026 framework makes 15-minute-delayed data free to end users, but website distribution still needs a licence. Non-display (algorithmic) use is licensed separately by NSE, LME and others, which matters for the "engine".

### Cited Findings
- CTA/NYSE delayed data policy (dated February 2016). "Display unit fees do not apply in respect of a Delayed Information interrogation or ticker display service", for professional and non-professional subscribers alike. Parties that receive indirect access to already-delayed information "are not required to pay the indirect access fee". The delay is 15 minutes. Index information gets no preferential treatment: "the same contract requirements that apply in respect of real-time index information also apply when such information has been delayed". Display must "conspicuously" say the data is delayed, e.g. "Prices Delayed 15 Minutes". — [CTA Delayed Market Data Policy](https://ctaplan.com/publicdocs/ctaplan/Policy_Delayed_Market_Data.pdf)
- Nasdaq: for delayed data "there may not be a charge … depending upon the product selected". A delay label such as "Data Delayed 15 minutes" is required, and on tickers it must appear at least every 90 seconds. For Nasdaq index data, each unique website is a separate fee unit. — [Nasdaq Display Requirements Policy](https://www.nasdaq.com/content/AdministrationSupport/Policy/DisplayRequirementsPolicy); [Nasdaq index data policy](https://www.nasdaqtrader.com/content/technicalsupport/dataproducts/indexdatapolicy.pdf)
- CME Group. No-charge delayed website packages ended effective April 1, 2025, and all licensee websites became fee-liable. The fee lists conflict: the June 2026 list shows "Public Website … $0", while the January 2027 list shows "Public Website … $126.75" (older lists showed $108 for "Delayed Only"). A June 2026 notice restricts website display terms to "Website Display Distribution Packages". CME's own site blocks scraping IPs: from the sandbox it returned "This IP address is blocked due to suspected web scraping activity" (observed). — [CME June 2026 fee list](https://www.cmegroup.com/market-data/files/june-2026-market-data-fee-list.pdf); [CME Jan 2027 fee list](https://www.cmegroup.com/market-data/files/january-2027-market-data-fee-list.pdf); [CME licence updates June 2026](https://www.cmegroup.com/market-data/files/market-data-license-agreement-updates-june-2026.pdf); [CME online access policy update 2026](https://www.cmegroup.com/articles/2026/update-to-our-market-data-online-access-policy.html) (figures from search snippets; the PDFs could not be fetched)
- CME is the licensing agent for most S&P DJI real-time index data. Customers are migrating to a new SPDJI agreement that covers "Real Time and Delayed usage for Dow and S&P Cash Indices". — [S&P DJI data & index licensing](https://www.spglobal.com/spdji/en/about-us/data-index-licensing); [CME S&P/Dow licensing FAQ](https://www.cmegroup.com/articles/faqs/sp-indices-and-dow-jones-indices-licensing-faq.html)
- FTSE Russell's delayed-data end-user terms: "the End User shall not make the Data available on any website or in an application, or to the public via the internet". — [FTSE Russell delayed data end-user terms](https://www.ice.com/publicdocs/FTSE_Russell_Real-Time_Delayed_Data_end_users_terms.pdf)
- ICE Futures Europe (Brent, gasoil). There is a separate licence for public display of delayed data on websites. The listed IFEU public display fee is $3,000 for commodities. Redistribution licences cost $30,000 (non-member) or $25,000 (member). The Public Display Agreement defines delayed data as at least 10 minutes old. — [ICE Futures Europe Market Data Policy](https://www.ice.com/publicdocs/futures/ICE_Futures_Europe_Market_Data_Policy.pdf); [ICE Public Display Agreement](https://www.ice.com/publicdocs/Public_Display_Agreement_1701.pdf)
- Cboe (VIX, SPX index feed). Prices are quote-based. DataShop lists an index "Delayed $4.85/subscriber" fee and "External Distribution Real-Time & Delayed $1,500" (estimated monthly). — [Cboe index data access](https://www.cboe.com/us/indices/accessing-index-data); [Cboe DataShop SIP fees](https://datashop.cboe.com/sip-fees)
- LME (2026 framework). 15-minute-delayed electronic data is free to end users, and Closing Prices are free on the LME website with a 15-minute delay. Official Prices are no longer open on a one-day-delayed basis. Public website display needs a distribution licence; earlier rates were $25,000/yr for real-time or 30-minute delayed and a $4,000 one-off fee for next-day. A Non-Display licence applies "irrespective of delay class". — [LME new licensing framework press release (2026)](https://www.lme.com/news/press-releases/2026/lme-introduces-new-standardised-market-data-licensing-framework); [LME data distribution](https://www.lme.com/market-data/market-data-licensing/data-distribution); [LME non-display FAQ July 2026](https://www.lme.com/-/media/files/data/market-data-licencing/non-display/lme-non-display-licence-guidance-and-faqs-july-2026.pdf)
- NSE (relevant to GIFT Nifty, India VIX and Nifty context). The 1-minute snapshot of 15-minute-delayed data costs INR 1,20,000 (domestic) or USD 7,500 (international) per year for Capital Market or F&O. These fees are "per medium of data display", and website and mobile app are charged separately. A feed delayed 20, 30 or 60 minutes costs the same as 15 minutes. — [NSE 1-min snapshot 15-min delayed tariff (Apr 2026)](https://nsearchives.nseindia.com//web/mediaattachment/2026-04/Download_1_min_Snapshot_15_minute_delayed_Tariff.pdf)
- NSE's international pricing file (March 2026) lists "Fixed fees – Open Website USD per annum / per website", for example Index Feed USD 12,000 per website and USD 12,000 per app. An NSE index-feed specification lists a "15 Minute Delayed Feed (CM/FO/NSE IX/WDM/CD)", so NSE IX (GIFT Nifty) data is sold through NSE Data & Analytics. NSE's non-display policy covers real-time, delayed, snapshot and EOD data. — [NSE international pricing file Mar 2026](https://nsearchives.nseindia.com//web/mediaattachment/2026-03/NSE_Pricing_file_-_International_clients_20260309171502.pdf); [NSE realtime index feed v1.29](https://nsearchives.nseindia.com//web/mediaattachment/2026-05/Realtime_Index_Feed_Data_v1.29.pdf); [NSE non-display policy](https://nsearchives.nseindia.com/web/sites/default/files/inline-files/Non_Display_Policy.pdf)
- MCX: an authorised vendor (TrueData) states that public website or app display may show only delayed data, with a minimum one-day delay, after approval from the exchanges. This is a vendor summary, not MCX's rulebook. — [TrueData market data APIs](https://truedata.in/market-data-apis)
- Baltic Exchange (Baltic Dry Index, BDI). "All Baltic Data is copyright of the Baltic Exchange." Redistribution is allowed only as the subscription level permits. A Media Partner category exists for publishers, and a separate non-display policy exists. — [Baltic Exchange data policy](https://balticexchange.com/en/site-services/data-policy.html); [Baltic non-display policy](https://www.balticexchange.com/en/data-services/Non-Display.html)

### Inferences
- "Delayed means free" holds mainly for US stock and ETF last-sale data (CTA, and Nasdaq depending on product). It does not hold for index values (S&P DJI, FTSE Russell, Nikkei, Hang Seng), futures (CME, ICE), LME metals, Baltic indices or NSE/NSE IX products. The world-markets panel is therefore cheapest if built from (a) US ETFs and ADRs as proxies, e.g. EWJ, EWT, EWY, FXI, EEM, SPY, QQQ, XLE, SOXX, and (b) TradingView widgets for index and futures visuals. This is a design suggestion, not a legal opinion.
- The "engine" computing betas or correlations from licensed index or futures data is non-display use under NSE, LME, CME and Baltic policies. Using free official series (FRED, Treasury, EIA, ECB) for the engine avoids this trap.
- Always show a "Delayed 15 min"/"EOD" label and a timestamp. CTA and Nasdaq both require it.

### Gaps
- Current JPX/Nikkei, HKEX/Hang Seng, KRX, TWSE, LSE/FTSE and Euronext website-display fees were not retrieved.
- The exact current CME public-website fee is unclear ($0 in the June 2026 list vs $126.75 in the January 2027 list).
- No NSE IX/GIFT Nifty-specific tariff was found.
- No MCX tariff was found.

## Q3. FX, commodities, bond yields, volatility, credit spreads, crypto, freight and semiconductor indicators

### Takeaway
Free official sources cover most "macro-market" series at daily or monthly frequency with permissive licences: Fed/FRED, US Treasury, EIA, ECB, the World Bank Pink Sheet and the Atlanta Fed. Paid or licensed sources are needed for intraday FX and commodities, LME and Baltic data, DXY, Drewry/FBX history, and detailed semiconductor data. Crypto is cheap and licensable: CoinGecko from $35/mo, commercial use with attribution.

### Cited Findings
- **US Treasury yields:** Treasury publishes the daily par yield curve, and its Fiscal Data API is "open, meaning that it does not require a user account or registration for a token", and is offered free. — [Treasury daily yield curve](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve); [Fiscal Data API docs](https://fiscaldata.treasury.gov/api-documentation/)
- **FRED copyright and credit spreads:** FRED marks copyrighted series with the word "Copyright" in their notes. Uses beyond personal use need the owner's permission, which St. Louis Fed cannot grant. The ICE BofA option-adjusted spread series (e.g. BAMLH0A0HYM2, BAMLC0A4CBBB) carry a notice that "starting in April 2026, this series will only include 3 years of observations". — [FRED API terms](https://fred.stlouisfed.org/docs/api/terms_of_use.html); [FRED BAMLH0A0HYM2](https://fred.stlouisfed.org/series/BAMLH0A0HYM2/analysis-correlation-spy-vol) (notice seen via search snippet)
- **Oil and gas:** EIA's API v2 needs a free key and returns at most 5,000 rows per call. Users who scrape the 2M+ series "must throttle" their requests. EIA content is public domain ("You may use and/or distribute any of our data"), except third-party material. — [EIA API documentation](https://www.eia.gov/opendata/documentation.php); [EIA copyrights and reuse](https://www.eia.gov/about/copyrights_reuse.php)
- **Commodities (monthly, free):** the World Bank "Pink Sheet" publishes monthly commodity prices; the December 2026 XLS was live. World Bank data is CC BY 4.0, which "allows users to copy, modify and distribute data in any format for any purpose, including commercial use" with attribution. — [World Bank commodity markets](https://www.worldbank.org/en/research/commodity-markets); [World Bank data licences](https://datacatalog.worldbank.org/public-licenses)
- **Commodities via APIs:** EODHD lists commodities (energy, metals, agriculture) on all plans, including free. FMP limits commodity quotes to 4 symbols below Ultimate. Marketstack includes commodity prices from Professional ($49.99). Twelve Data includes commodities from Grow. — [EODHD pricing](https://eodhd.com/pricing); [FMP pricing md](https://site.financialmodelingprep.com/api/pricing-md); [Marketstack pricing](https://marketstack.com/pricing); [Twelve Data pricing](https://twelvedata.com/pricing)
- **Metals:** LME 15-minute-delayed data is free to end users, but website distribution needs a licence (see Q2). — [LME press release 2026](https://www.lme.com/news/press-releases/2026/lme-introduces-new-standardised-market-data-licensing-framework)
- **Volatility:** Cboe's VIX charts page shows data "delayed at least 15 minutes". Redistribution is priced by quote. — [Cboe VIX charts](https://www.cboe.com/products/vix-index-volatility/volatility-indexes/volatility-price-charts); [Cboe index data](https://www.cboe.com/us/indices/accessing-index-data)
- **Crypto:** CoinGecko Demo $0 (10k credits/mo, 100/min, no licence). Basic $35/mo ($29/mo annual), 100k credits, 300/min, commercial. Analyst $129, 500k credits. Lite $499, 2M. Pro $999, 5M. Commercial plans must "prominently display attribution 'Data provided by Coingecko'" with a link, and may not "sell, rent, lease, sub-license, redistribute or syndicate access" to the API. Enterprise adds a redistribution licence. — [CoinGecko API pricing](https://www.coingecko.com/en/api/pricing.md)
- **Container freight:** Freightos says some FBX metrics are free, while exports and granular data need a paid account. API access sits in custom-quoted tiers, and 12 FBX lanes are offered free on Freightos Terminal. — [Freightos Terminal pricing](https://www.freightos.com/enterprise/terminal/pricing/); [Freightos Terminal](https://www.freightos.com/enterprise/terminal/)
- **Drewry WCI:** offered as a free tracker within Drewry's CFRI product. Global licence or API access is "available on request". One Drewry page quotes API access at a fixed $12,350/yr; the date is unclear, so treat it as possibly older. — [Drewry CFRI](https://www.drewry.co.uk/cfri); [Drewry CFRI brochure Oct 2025](https://www.drewry.co.uk/AcuCustom/Sitename/DAM/030/Drewry_CFRI_Product_Brochure_Oct_20251.pdf)
- **Dry bulk:** Baltic Dry Index data is copyright of the Baltic Exchange and needs a licence to redistribute (see Q2). — [Baltic data policy](https://balticexchange.com/en/site-services/data-policy.html)
- **Semiconductors:** SIA publishes free monthly press releases on global sales, compiled by WSTS as a 3-month moving average (e.g. $159.7bn for August 2026). Detailed data needs the WSTS subscription or the SIA Databook. — [SIA monthly release](https://www.semiconductors.org/?p=31603); [SIA Q3 2026 release](https://www.semiconductors.org/global-semiconductor-sales-increase-24-1-from-q2-2026-to-q3-2026/)
- **Rate benchmarks for comparison:** ICE Benchmark Administration's 2026 schedule lists a real-time redistribution licence at USD 90,000 plus USD 11 per end user per month. Benchmark administrators license rates commercially. — [IBA MLA fee schedule 2026](https://www.ice.com/publicdocs/IBA_MLA_Licensing_Data_Fee_Schedule_2026.pdf)

### Inferences
- **Free stack for the engine (daily/monthly):** Treasury (UST 2Y/10Y); FRED for public-domain Fed series (e.g. H.10 FX rates and the broad trade-weighted dollar index as a DXY substitute; DXY itself is an ICE product); EIA (WTI, Brent spot, inventories); World Bank Pink Sheet (iron ore, coal, palm oil, wheat, sugar, cotton, copper, aluminium, gold, silver); ECB (EUR reference rates, Bund yields via ECB yield curves); BoE (OGL); e-Stat/BoJ (JGB). Confirm each FRED series for a "Copyright" note before display. The FRED series names above are standard Fed releases, but I did not check each one's copyright status in this session.
- **Intraday FX and commodity "ticks" for the dashboard:** a Twelve Data business plan, or TradingView widgets, where FX and crypto stream in real time.
- **India 10Y G-sec, USD/INR reference rate, India VIX:** these come from Indian bodies (RBI/FBIL/CCIL/NSE). They are likely covered by the India-data workstream. FBIL licence terms were not found (see Gaps).

### Gaps
- FBIL (USD/INR reference rate, G-sec valuations) licensing and fees: no FBIL-specific page was found.
- Steel and iron ore daily prices (SGX/DCE) have no free official source verified beyond the monthly World Bank data.
- DRAM/NAND price trackers (e.g. TrendForce) and TSMC monthly revenue terms were not retrieved.
- ICE DXY licence specifics were not retrieved.

## Q4. Free official macro sources with APIs (global and India): access, limits, licences, reachability from a cloud server

### Takeaway
The global official stack is rich and mostly free for commercial reuse with attribution: FRED, BLS, BEA, Treasury, EIA, CFTC, ECB, Eurostat, BoE, e-Stat, IMF, World Bank, OECD, BIS and UN Comtrade. Watch three things: per-source rate limits (OECD 60 downloads/hour; UN Comtrade 500 calls/day; BLS 500 queries/day), FRED's third-party copyright series, and bot-blocking of cloud IPs (BLS website, CME, Stooq; IMF and OECD returned 403 to plain curl). Indian sources are weaker: MoSPI has a real API (api.mospi.gov.in plus an MCP server); RBI DBIE has no public API found (Excel downloads and the RBIDATA app).

### Cited Findings
**United States**
- **FRED:** a key is required. Apps must show "This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis". Apps for other users must link the Terms. There is no numeric rate limit, but "unreasonable" bandwidth is barred. Apps that "replicate or attempt to replace the essential user experience" of FRED are prohibited. Copyrighted series need the owner's permission. — [FRED API terms](https://fred.stlouisfed.org/docs/api/terms_of_use.html)
- **BLS API v2 (registered):** 500 queries/day, 50 series/query, 20 years/query, 50 requests per 10 seconds; registration renewed yearly. v1 (unregistered): 25 queries/day, 25 series, 10 years. — [BLS API FAQ](https://www.bls.gov/developers/api_faqs.htm) (via search)
- **BLS website:** the main site (www.bls.gov/developers/) returned an "Access Denied … Automated retrieval programs" page to a scripted request from the sandbox (observed). — [bls.gov/developers](https://www.bls.gov/developers/)
- **BEA:** 100 requests/min, 100 MB/min, 30 errors/min. Exceeding any limit gives HTTP 429 with a Retry-After header and a timeout of currently one minute. — [BEA API user guide](https://apps.bea.gov/api/_pdf/bea_web_service_api_user_guide.pdf)
- **Treasury Fiscal Data:** open, no registration, free. — [Fiscal Data API](https://fiscaldata.treasury.gov/api-documentation/)
- **EIA:** free key, 5,000 rows/call, public domain. — [EIA API docs](https://www.eia.gov/opendata/documentation.php); [EIA reuse](https://www.eia.gov/about/copyrights_reuse.php)
- **CFTC Commitments of Traders:** the public reporting portal (Socrata-based) was reachable (HTTP 200, observed). — [CFTC Public Reporting](https://publicreporting.cftc.gov/)

**Europe, UK, Japan, multilaterals**
- **ECB:** "The ESCB is committed to providing its statistics free of charge … irrespective of any subsequent commercial or non-commercial use". Reuse is allowed provided "the source is quoted (e.g. 'Source: ECB statistics.') and that the statistics (including metadata) are not modified". The API is at data-api.ecb.europa.eu (reachable). — [ECB statistics reuse policy](https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html); [ECB Data API](https://data-api.ecb.europa.eu/)
- **Bank of England Database:** "Reproduction of data in the Database is subject to the terms of the UK Open Government Licence". Third-party (e.g. LSEG) data in BoE resources needs separate approval. — [BoE legal](https://www.bankofengland.co.uk/legal); [BoE Database](https://www.bankofengland.co.uk/boeapps/database/)
- **Japan e-Stat API:** users must "clearly indicate the source of the use of the Function in a separately specified manner" (a credit). There is no guarantee of accuracy or availability, and inquiries are in Japanese. — [e-Stat API terms](https://www.e-stat.go.jp/api/en/terms-of-use)
- **IMF:** the legacy data portal was retired effective November 5, 2025. The current API is SDMX 3.0 (base api.imf.org/external/sdmx/3.0, per a third-party description). IFS was split into thematic dataflows, and old codes broke. A WEO transition guide exists. Sources conflict on whether a key is needed; one claims a 50 requests/second limit. — [IMF API page](https://data.imf.org/en/Resource-Pages/IMF-API); [IMF legacy portal retired](https://extauth.imf.org/maintenance/LegacyDataPortalRetired.html); [WEO transition guide](https://data.imf.org/-/media/iData/External-Storage/Documents/DDAF479A0D474D01AA7E1B8435396BFD/en/WEO_Database_Transition_Guide.pdf); [readimf README](https://cran.r-project.org/web/packages/readimf/readme/README.html)
- **World Bank:** CC BY 4.0, commercial use allowed with credit. — [World Bank licences](https://datacatalog.worldbank.org/public-licenses)
- **OECD:** API rate limiting was introduced in November 2024. The main page says a maximum of 60 data downloads/hour; a mirror says 20 queries/min and 20 downloads/hour, a conflict. APIs are free, subject to OECD Terms. A March 2026 page adds API query-parameter restrictions. — [OECD API best practices](https://www.oecd.org/en/data/insights/data-explainers/2024/11/Api-best-practices-and-recommendations.html); [OECD restricted API parameters (2026)](https://www.oecd.org/en/data/insights/data-explainers/2026/03/Restricted-API-parameter.html)
- **UN Comtrade:** free registered access gives 500 calls/day, 100K records per call and 1 call/second. Premium gives 5,000 calls/day or unlimited, 250k records/call, and bulk/async up to 2.5M records. — [UN Comtrade subscriptions](https://uncomtrade.org/docs/subscriptions/)
- **BIS:** the data portal tools page was reachable. — [BIS data tools](https://data.bis.org/help/tools)
- **Eurostat:** the API "getting started" guide was reachable. — [Eurostat API](https://ec.europa.eu/eurostat/web/user-guides/data-browser/api-data-access/api-getting-started)

**India**
- **MoSPI:** has an API platform at api.mospi.gov.in. The CPI and WPI user manuals describe signup and login calls. There is also an official eSankhyiki MCP server (mcp.mospi.gov.in) with tools to discover datasets, browse indicators and fetch data. The eSankhyiki portal covers National Accounts, prices, IIP and NSS. — [MoSPI CPI API manual](https://api.mospi.gov.in/API/CPI%20API%20User%20Manual.pdf); [MoSPI WPI API manual](https://esankhyiki.mospi.gov.in/API/WPI%20API%20User%20Manual.pdf); [MoSPI MCP server](https://mcp.mospi.gov.in/); [PIB on eSankhyiki](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2029708)
- **RBI DBIE:** moved to data.rbi.org.in on June 21, 2024, with Excel downloads. The RBIDATA mobile app (February 2025) offers over 11,000 series. No public API was found. — [RBI DBIE URL change](https://website.rbi.org.in/web/rbi/-/press-releases/reserve-bank-s-database-on-indian-economy-portal-change-in-url); [Business Standard on RBIDATA app](https://www.business-standard.com/finance/news/rbi-launches-rbidata-app-to-offer-access-to-economic-financial-data-125021801198_1.html)
- **Reachability check** (HTTP status from the sandbox, observed): NSDL FPI reports (200), PPAC (200), Commerce TradeStat (200), data.rbi.org.in (200), esankhyiki (200), api.mospi.gov.in (200). cga.nic.in timed out. — [NSDL FPI](https://www.fpi.nsdl.co.in/web/Reports/Latest.aspx); [PPAC](https://ppac.gov.in/); [TradeStat](https://tradestat.commerce.gov.in/); [CGA](https://cga.nic.in/)

### Inferences
- Use scheduled, cached batch pulls rather than per-page-view calls. With OECD at 60 downloads/hour and Comtrade at 500/day, a nightly job plus a local database is required anyway.
- Indian government sites (NSE, possibly CGA) block or time out from AWS/Cloudflare IPs. Run the Indian scrapers from an Indian residential or VPS egress, or use the official MoSPI API/MCP, which did respond.
- Show a sources footer with the FRED disclaimer text, "Source: ECB statistics", the e-Stat credit, OGL attribution for BoE, and CC BY attribution for the World Bank.

### Gaps
- China NBS: no official API was found (data.stats.gov.cn/english/ returned 404 at the tested path).
- BoJ time-series API and licence terms were not checked.
- The Eurostat licence text was not extracted (commonly cited as reuse with attribution, but not verified here).
- CGA monthly accounts, DGCI&S, NSDL FPI and PPAC: download formats and terms were not examined.
- SEBI data API: not checked.
- WTO, OPEC MOMR and IEA licence and API details were not retrieved. OPEC and IEA reports are generally copyrighted publications, but this was not verified.

## Q5. Economic calendars, central-bank schedules, consensus and earnings calendars for global peers

### Takeaway
Central-bank and statistical-agency schedules are free and official (FOMC, ECB, BoJ, RBI, BLS, MoSPI), so a consolidated calendar can be built from them. Consensus forecasts are the licensed piece. FMP (Premium, $69/mo) has an economic releases calendar but only a personal licence. Trading Economics' API calendar may not be in its cheaper tiers. Forex Factory has no API and restricts copying. Finnhub's calendar tier is unclear.

### Cited Findings
- **FOMC 2026 meetings:** Jan 27-28, Mar 17-18*, Apr 28-29, Jun 16-17*, Jul 28-29, and more. **2027 meetings:** Jan 26-27, Mar 16-17, Apr 27-28, Jun 8-9, Jul 27-28, Sep 14-15, Oct 26-27, Nov 16-17; Jan 25-26, 2028 is also scheduled. Dates are "tentative until confirmed at the meeting immediately preceding it". — [Fed FOMC calendars](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm)
- The ECB and BoJ meeting-schedule pages were reachable. — [ECB meeting calendar](https://www.ecb.europa.eu/press/calendars/mgcgc/html/index.en.html); [BoJ MPM schedule](https://www.boj.or.jp/en/mopo/mpmsche_minu/index.htm)
- **FMP:** the Economic Data Releases Calendar is not on Basic, covers 1 year on Starter and is full on Premium/Ultimate. The Earnings Calendar covers 1 year US-only on Starter, 5 years US/UK/Canada on Premium and is full on Ultimate. Display needs FMP's display agreement. — [FMP pricing md](https://site.financialmodelingprep.com/api/pricing-md)
- **Trading Economics:** official page: trial users are "limited to 100000 data points and 100 requests". Third-party prices: Standard $149/mo and Professional $299/mo billed yearly (APIs.io, Business Quant), versus Standard $199/mo ($165.83 billed annually) per Trading Tools Hub. Business Quant says the calendar and streaming are struck through on Standard and Professional. — [TE pricing](https://tradingeconomics.com/api/pricing.aspx); [APIs.io TE](https://apis.io/plans/tradingeconomics/tradingeconomics-plans-pricing/); [Business Quant](https://businessquant.com/resources/best-macroeconomic-data-providers); [Trading Tools Hub](https://tradingtoolshub.com/review/tradingeconomics/)
- **Forex Factory:** has no official API, and a third party says its terms prohibit copying or redistributing calendar schedules without written consent (not verified on forexfactory.com). — [financecalendar.com](https://www.financecalendar.com/api/forex-calendar/)
- **Finnhub:** exposes /calendar/economic. A comparison says "Economic-1" is a global calendar "for personal use". — [Finnhub API docs](https://www.finnhub.io/docs/api); [free economic calendar APIs compared](https://www.financecalendar.com/free-economic-calendar-apis-compared/)
- **EODHD:** the corporate calendar (earnings, IPOs, splits) is in Fundamentals ($59.99) and All-In-One ($99.99), personal licence. — [EODHD pricing](https://eodhd.com/pricing)

### Inferences
- Global peers that move Indian IT, auto and semis are all US-listed: Accenture (ACN, NYSE), Nvidia, Apple, TSMC (ADR TSM) and ASML (Nasdaq). A US-only earnings calendar therefore covers them, and earnings dates are also on each company's IR page (free to cite).
- **Lowest-risk calendar:** take release dates and times from official schedules (Fed, ECB, BoJ, RBI MPC press releases, BLS schedule, MoSPI advance release calendar). Show actual values from official APIs. Omit consensus unless a licensed source is bought.

### Gaps
- The RBI MPC 2026-27 schedule, the BLS 2027 release schedule and the MoSPI advance release calendar were not fetched in this session.
- Licensed consensus vendors and prices (Bloomberg, LSEG, FactSet, Trading Economics forecasts) were not found.
- The Investing.com calendar terms were not checked.

## Q6. PMIs, consensus forecasts, market-implied policy probabilities (CME FedWatch)

### Takeaway
Headline PMIs are published free in press releases, but S&P Global prohibits reproduction without permission. The sponsor-branded PMIs (HCOB Eurozone, the China PMI, HSBC India) are, to my understanding, compiled by S&P Global; the current sponsor names were not verified in this session. Its citation policy bars commercial use without written consent, so limited, attributed quoting of headline numbers is the safe practice and anything more needs a licence. CME FedWatch probabilities are licensed through a CME API with unpublished pricing. The free alternative is the Atlanta Fed Market Probability Tracker, which has downloadable history.

### Cited Findings
- **PMI headlines vs sub-indices:** S&P Global's product page says the headline index is free and sub-indices require a subscription. — [S&P Global PMI product page](https://prod.azure.ihsmarkit.com/marketintelligence/en/mi/products/pmi.html)
- **PMI reproduction:** bulletins state that reproduction without permission is prohibited. The S&P Global Market Intelligence citation policy prohibits commercial use without express written permission and limits citations. — [S&P Global monthly PMI bulletin](https://spglobal.com/marketintelligence/en/mi/research-analysis/monthly-pmi-bulletin-september-2025.html); [S&P Global MI citation policy](https://sandpglobal-spglobal-live.cphostaccess.com/marketintelligence/en/legal/disclosures)
- **CME FedWatch API:** a REST API giving FOMC rate probabilities from 30-Day Fed Funds futures, with history from 2015. It needs OAuth API IDs from the CME Customer Center, and access goes through Global Account Management. No public price was found. CME's non-professional terms allow "strictly … personal and private purposes". — [CME FedWatch API](https://www.cmegroup.com/market-data/market-data-api/fedwatch-api.html); [CME FedWatch EOD API (Confluence)](https://cmegroupclientsite.atlassian.net/wiki/spaces/EPICSANDBOX/pages/457320466/CME+FedWatch+End-of-Day+API); [CME non-professional licensing](https://www.cmegroup.com/market-data/files/data-licensing-for-distribution-to-non-professionals.pdf)
- **Atlanta Fed Market Probability Tracker:** probabilities implied by CME options on three-month SOFR futures, for the four nearest quarterly contracts. Updated daily, usually with the previous day's data. The page offers "MPT Source Code" and "MPT Historical Data". One page describes the underlying as fed funds rather than SOFR, an inconsistency. — [Atlanta Fed MPT](https://www.atlantafed.org/research-and-data/data/market-probability-tracker); [Atlanta Fed MPT panel](https://www.atlantafed.org/cenfis/market-probability-tracker?panel=1)
- **SIA/WSTS:** semiconductor sales headlines are free monthly releases; detail is paid. — [SIA](https://www.semiconductors.org/?p=31603)

### Inferences
- For "Fed cut odds" on the dashboard, link to or cite the Atlanta Fed MPT (public institution, downloadable history) rather than reproducing FedWatch. Alternatively, derive a simple expected path from Treasury bill yields (free). That is a heuristic and should be labelled as such.
- For PMIs, show the headline figure with attribution ("S&P Global/HCOB … PMI") and a link to the press release. Do not store or chart long PMI histories without a licence.
- For India, the HSBC India PMI is also an S&P Global product, so the same restrictions apply. This is inferred from the S&P Global branding, not verified.

### Gaps
- No published FedWatch API price, and no S&P Global PMI data-licence price list.
- No source was found on who licenses consensus forecasts for Indian macro (e.g. Reuters/Bloomberg polls).

## Q7. Practical stack for a small team: combinations, caching, attribution, access from AWS/Cloudflare

### Takeaway
A realistic, legal, low-cost setup has three parts:
1. Free official macro and market-reference data (FRED, Treasury, EIA, ECB, World Bank, BLS/BEA, IMF/OECD, MoSPI) pulled by nightly jobs into the site's own database, with per-source attribution.
2. TradingView widgets for the live-looking world-markets strip (delayed, branded, no storage).
3. At most one commercially licensed API with display rights for computed numbers (Twelve Data Venture at $149/mo is the cheapest published), plus CoinGecko Basic ($35/mo) if crypto is shown.

Avoid displaying data from personal-licence plans (FMP, EODHD personal, Tiingo, Finnhub free, Massive individual, Alpha Vantage) and from scraped sources (Yahoo, Investing.com, Forex Factory).

### Cited Findings
- Individual and personal plans forbid external display: Twelve Data ("licensed for personal or internal use"), FMP ("Licence – Personal"; display needs a Data Display and Licensing Agreement), EODHD internal ($499/mo, "Displaying it … not permitted"), Tiingo ("Internal Use Only"), Massive ("Individual use only"). — [Twelve Data](https://twelvedata.com/pricing); [FMP](https://site.financialmodelingprep.com/api/pricing-md); [EODHD commercial](https://eodhd.com/commercial-pricing); [Tiingo](https://www.tiingo.com/about/pricing); [Massive](https://massive.com/pricing)
- Display-capable published prices: Twelve Data Venture $149/mo ($124 annual), "External display data access". EODHD Commercial Enterprise $2,499/mo. Massive Stocks Business $2,499/mo. CoinGecko Basic $35/mo (commercial, attribution required). — [Twelve Data business](https://twelvedata.com/pricing-business); [EODHD commercial](https://eodhd.com/commercial-pricing); [Massive business](https://massive.com/business); [CoinGecko](https://www.coingecko.com/en/api/pricing.md)
- Delay labelling is mandatory for delayed US data ("Prices Delayed 15 Minutes"), and Nasdaq requires the label every 90 seconds on tickers. — [CTA policy](https://ctaplan.com/publicdocs/ctaplan/Policy_Delayed_Market_Data.pdf); [Nasdaq display policy](https://www.nasdaq.com/content/AdministrationSupport/Policy/DisplayRequirementsPolicy)
- Attribution strings required by free sources: FRED's disclaimer sentence; "Source: ECB statistics." with no modification; the e-Stat credit; UK OGL for the BoE Database; CC BY 4.0 credit for the World Bank; "Data provided by Coingecko" with a link. — [FRED terms](https://fred.stlouisfed.org/docs/api/terms_of_use.html); [ECB reuse](https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html); [e-Stat terms](https://www.e-stat.go.jp/api/en/terms-of-use); [BoE legal](https://www.bankofengland.co.uk/legal); [World Bank licences](https://datacatalog.worldbank.org/public-licenses); [CoinGecko](https://www.coingecko.com/en/api/pricing.md)
- TradingView widget data cannot be downloaded or exported, and there is no API. Widgets are display-only. — [TradingView data FAQ](https://www.tradingview.com/widget-docs/faq/data/)
- Bot blocking and IP blocking seen from a cloud IP (observed): BLS website ("Access Denied … Automated retrieval programs"), CME (IP "blocked due to suspected web scraping activity"), Stooq (JS proof-of-work). IMF data.imf.org and oecd.org pages returned 403 to plain curl, while their APIs are separate hosts. Yahoo throttles yfinance with HTTP 429. — [bls.gov/developers](https://www.bls.gov/developers/); [CME fee list URL](https://www.cmegroup.com/market-data/files/june-2026-market-data-fee-list.pdf); [stooq](https://stooq.com/q/d/?s=^spx); [yfinance #2431](https://github.com/ranaroussi/yfinance/discussions/2431)
- Non-display (machine) use is separately licensed by NSE ("real time data, delayed data, snapshot data, End of Day data") and LME ("irrespective of delay class"). The Baltic Exchange also has a non-display policy. — [NSE non-display policy](https://nsearchives.nseindia.com/web/sites/default/files/inline-files/Non_Display_Policy.pdf); [LME non-display FAQ 2026](https://www.lme.com/-/media/files/data/market-data-licencing/non-display/lme-non-display-licence-guidance-and-faqs-july-2026.pdf); [Baltic non-display](https://www.balticexchange.com/en/data-services/Non-Display.html)
- Startup discounts exist: Massive gives 25% or more off the first year for qualifying startups. EODHD says commercial onboarding can take 3 business days. — [Massive business](https://massive.com/business); [EODHD commercial (search snippet)](https://eodhd.com/commercial-pricing)

### Inferences
**Suggested minimum-cost architecture.** This is a synthesis, so validate the licence for each item.
1. **Nightly jobs** on the Sydney EC2 pull:
   - FRED (yields, FX, commodities, macro);
   - Treasury yield curve;
   - EIA weekly inventories (Wednesday);
   - CFTC COT (Friday);
   - BLS/BEA releases;
   - ECB/BoE/e-Stat;
   - World Bank Pink Sheet (monthly);
   - IMF/OECD (monthly/quarterly);
   - UN Comtrade (monthly, under 500 calls/day);
   - MoSPI API and RBI DBIE Excel (Indian egress if blocked).

   Store everything in Postgres and serve from cache. Cloudflare caches the rendered JSON with short TTLs; no per-visitor upstream calls.
2. **World-markets strip:** TradingView Ticker Tape and Market Overview widgets (indices, futures, FX, commodities, crypto) with the delayed label. No storage. Accept the TradingView branding.
3. **Computed analytics (engine):**
   - US ETFs and ADRs (EWJ, EWT, EWY, FXI, EEM, SOXX, XLE, INFY, WIT, HDB, IBN, RDY) from one display-licensed API. Twelve Data Venture is about $1,500/yr annual.
   - Plus FRED, Treasury and EIA daily series as macro drivers.
   - This keeps index-provider and futures-exchange fees out of scope.
4. **Calendar:** official central-bank and agency schedules plus actuals. No consensus until a licence is bought.
5. **Crypto (optional):** CoinGecko Basic at $35/mo with attribution.
6. **Legal checklist before launch:** written confirmation from the chosen vendor that "external display on a public subscription website in India" is covered, including any EOD global-index add-on. A "Delayed/EOD" label. A sources page. The FRED copyright check per series. No raw data downloads offered to users, because redistribution is a separate, higher licence everywhere above.

### Gaps
- No vendor quotes were obtained for custom items (Twelve Data EOD external distribution, FMP display agreement, Finnhub commercial).
- India-specific licensing for showing foreign exchange data to Indian users (any SEBI angle) was not researched.
- No caching or retention clauses were found in vendor terms beyond TradingView's "no export". Each vendor's ToS needs reading for storage limits.
