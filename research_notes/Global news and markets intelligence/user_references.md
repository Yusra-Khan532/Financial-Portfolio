# Founder's reference examples for the "Global news and global markets" feature: kartavyabhushan.com/stocks#news and Instagram reel DfkS44xS98W

Captured on 6 Dec 2026 (a Sunday, Indian markets closed) with headless Chromium (Playwright). Screenshots are in `refs/` next to this file (internal reference only):

| File | What it shows |
|---|---|
| `refs/kartavyabhushan-news-desktop-1440-viewport.png` | News tab, first screen at 1440 px (header, ticker tape, Google News finder) |
| `refs/kartavyabhushan-news-desktop-1440-fullpage.png` | Whole News tab at 1440 px. The headline widget box can look blank in full-page captures because the embedded widget only paints when on screen |
| `refs/kartavyabhushan-news-live-headlines-desktop-1440-viewport.png` | "Live headlines" list rendered (desktop) |
| `refs/kartavyabhushan-news-phone-390-viewport.png`, `refs/kartavyabhushan-news-phone-390-fullpage.png` | News tab at 390 px |
| `refs/kartavyabhushan-news-live-headlines-phone-390-viewport.png` | Live headlines at 390 px. Shows the cramped two-column layout and cut-off headlines |
| `refs/kartavyabhushan-pulse-desktop-1440-fullpage.png`, `refs/kartavyabhushan-pulse-phone-390-fullpage.png` | "Pulse" tab: economic calendar, macro tiles, and the event-to-sector "Impact guide" |
| `refs/kartavyabhushan-markets-overview-heatmap-desktop-1440-viewport.png` | Markets tab: India/Global/Commodities overview and the sector-grouped Sensex heatmap |
| `refs/kartavyabhushan-markets-desktop-1440-fullpage.png`, `refs/kartavyabhushan-markets-phone-390-fullpage.png` | Markets tab, full page. The widgets show blank here for the same paint reason |
| `refs/instagram-reel-cover-thumbnail.png` | Reel cover frame, from the public oEmbed thumbnail |
| `refs/instagram-reel-page-phone-390.png` | Logged-out reel page: Instagram shows an app or login wall and no video |
| `refs/instagram-reel-embed-phone-390.png` | Public "captioned embed" card: cover, caption, likes |

## Q1. What does kartavyabhushan.com/stocks#news show and do?

### Takeaway
The "News" tab is mostly a launcher, not a newsroom. It has a Google News search builder that only creates links (with a "hide tip-style stories" filter), a third-party TradingView headline widget with 5 category chips, and link-out cards to SEBI, BSE and NSE. No story is summarised, explained ("why it matters"), or tied to Indian sectors or stocks. The best "which sectors does an event affect, how and why" idea on the site is the separate "Pulse" tab's hand-written Impact guide. It covers 12 drivers, and for each gives the typical effect with ▲/▼/◆ markers, the most sensitive sectors, and risks and caveats. That guide is static and not connected to the live news.

### Cited Findings

**Page identity and positioning**
- The page title is "Stock Evaluation Lab — Kartavya Bhushan". The meta description calls it a "Free, education-only toolkit to learn stock evaluation … Not investment advice". — [kartavyabhushan.com/stocks](https://kartavyabhushan.com/stocks)
- It is a single-page app with hash routes. The tabs are Markets (`#dashboard`), Pulse, Evaluate, News, Learn, Journal and Legal. Each tab's widgets load only the first time that tab is opened (`if(valid==="news" && !newsLoaded) loadNews("all_symbols")`). — [kartavyabhushan.com/stocks](https://kartavyabhushan.com/stocks) (page source)
- A sticky header holds the brand, the tab pill-nav, a dark-mode toggle and a link back to the home page. Under it runs a TradingView "ticker tape" across the whole site with Sensex, USD/INR, Gold, Brent crude, S&P 500 and Bitcoin. — [kartavyabhushan.com/stocks](https://kartavyabhushan.com/stocks) (source `TAPE` config; screenshot `refs/kartavyabhushan-news-desktop-1440-viewport.png`)

**News tab layout, top to bottom** (screenshots `refs/kartavyabhushan-news-desktop-1440-fullpage.png`, `refs/kartavyabhushan-news-live-headlines-desktop-1440-viewport.png`)
1. Hero: eyebrow "GOOGLE NEWS FINDER · TRADINGVIEW HEADLINES", the heading "Market news", and the line "Build a filtered Google News search for exactly what you want to follow, or browse live headlines from TradingView's licensed news partners." — [kartavyabhushan.com/stocks#news](https://kartavyabhushan.com/stocks#news)
2. "Google News finder" card (two columns on desktop) — [kartavyabhushan.com/stocks#news](https://kartavyabhushan.com/stocks#news):
   - Topic chips (pick one): Markets, Results & earnings, Economy & RBI, IPOs, SEBI & regulation, Global markets, Commodities & rupee, No topic. Each chip maps to a preset Boolean query. For example, "Global markets" becomes `("Wall Street" OR "Federal Reserve" OR "global markets" OR Nasdaq)` and "Commodities & rupee" becomes `(gold OR crude OR "rupee" OR "dollar index") prices India`.
   - A free-text "Company or keyword" box.
   - Source chips (pick several, which builds a `site:` OR-filter): Economic Times, Mint, Business Standard, BusinessLine, Moneycontrol, Financial Express, NDTV Profit, Reuters. "None selected = all sources."
   - Time range: Past hour / 24 hours (default) / 7 days / 30 days, which becomes `when:1h|1d|7d|30d`.
   - Language: English or हिन्दी (Hindi), which switches Google News to `hl=hi&gl=IN&ceid=IN:hi`.
   - A checkbox "Hide tip-style stories ("stocks to buy", targets, multibaggers)", ticked by default. It appends negative terms: `-"stocks to buy" -"shares to buy" -"target price" -multibagger -"buy or sell" -"stock picks" -"stocks to watch" -"intraday" -"should you buy" -"top picks" -"trading ideas" -"buy, sell"`.
   - "Search that will open": a monospace preview of the exact query string, then "Open in Google News ↗" and "☆ Save search". Saved searches are kept in the browser's localStorage, up to 12, and can be edited or deleted.
   - A note: "This site doesn't copy or display Google News content. It builds the search link, and Google shows the results on its own site."
3. "Live headlines · TradingView news feed" — [kartavyabhushan.com/stocks#news](https://kartavyabhushan.com/stocks#news):
   - Category chips: Top stories, Stocks, Indices, Commodities, Currencies. In code these map to the TradingView "timeline" widget's `feedMode: all_symbols`, or `feedMode: market` with `stock`, `index`, `futures` or `forex`.
   - A search box ("Search news for a stock, e.g. TCS or Tata Motors") whose button opens Google News in a new tab. The headlines in the page are not filtered. The code supports per-symbol feeds (`feedMode:"symbol", symbol:"BSE:"+sym`), but no control in the interface uses it.
   - Layout is a `2fr 1fr` grid. On the left is the headline widget in a 720 px-tall card. On the right are two link cards. "Official SEBI updates" has Circulars ↗ and Press releases ↗, which open sebi.gov.in listings. "Exchange announcements" has BSE ↗ and NSE ↗, which open the corporate-filings pages.
- What a rendered headline looks like: a small symbol logo, a relative time ("2 days ago", "3 days ago", "4 days ago"), then the headline prefixed with a ticker ("XAUUSD: …", "ES: …", "BTCUSD: …", "DXY: …", "NVDA: …", "DJI: …"). The widget showed no source or publisher name and no summary, and ended with "Keep reading". At capture time the "Top stories" feed was US- and global-centric (OpenAI, Nvidia, S&P 500 futures, Dow, Bitcoin, the dollar index, the euro) with nothing India-specific. — [kartavyabhushan.com/stocks#news](https://kartavyabhushan.com/stocks#news) (text read from the timeline iframe; screenshot `refs/kartavyabhushan-news-live-headlines-desktop-1440-viewport.png`). Note: these headlines are TradingView feed content as displayed. I did not verify them, and they are not cited here as facts.

**Data sources and APIs observed** (network capture of the page)
- All market data, charts and headlines are TradingView embed widgets. Each is loaded from `https://s3.tradingview.com/external-embedding/embed-widget-<name>.js` and renders as an iframe on `www.tradingview-widget.com/embed-widget/<name>/`. Widgets seen: `ticker-tape`, `timeline` (news), `market-overview`, `stock-heatmap`, `mini-symbol-overview`, `events` (economic calendar), `symbol-info`, `advanced-chart`. — [kartavyabhushan.com/stocks](https://kartavyabhushan.com/stocks) (source and network log)
- Live data runs over a WebSocket to `wss://widgetdata.tradingview.com/socket.io/websocket`. My capture saw no separate HTTP news API call, so the headlines most likely arrive over that socket. Other calls seen:
  - Calendar events: `https://chartevents-reuters.tradingview.com/events`
  - Macro series: `https://widgets.tradingview-widget.com/data/economic/countries/{in,us}/{intr,iryy}.json`
  - Widget rules: `widget-sheriff.tradingview-widget.com`
  - TradingView analytics: `snowplow-pixel.tradingview.com`
  - The site's own Cloudflare beacon: `kartavyabhushan.com/cdn-cgi/rum`

  — network capture of [kartavyabhushan.com/stocks](https://kartavyabhushan.com/stocks)
- The site has no news backend of its own: "This site does not collect, store or redistribute that data itself. The Google News finder only builds search links." — [kartavyabhushan.com/stocks#legal](https://kartavyabhushan.com/stocks#legal)

**Attribution and disclaimers shown**
- Every widget carries a "Track all markets on TradingView" credit link. A data note says: "Market data, charts and news on this site are embedded from TradingView under its licences. BSE data is delayed by at least 15 minutes. Shown for information only, not as a recommendation." — [kartavyabhushan.com/stocks](https://kartavyabhushan.com/stocks)
- The footer disclaimer reads: "For education only. Nothing on this site is investment advice, a research report or a recommendation to buy, sell or hold any security. The author is not a SEBI-registered Investment Adviser or Research Analyst… Consult a SEBI-registered adviser before investing." The footer also has the badges "Education only · No login · No ads · No tracking" and the line "Not affiliated with SEBI, NSE, BSE or TradingView." — [kartavyabhushan.com/stocks](https://kartavyabhushan.com/stocks)

**Live and refresh behaviour**
- A market-status pill is computed in the browser from IST time and refreshed every 60 s. It reads "Market hours · 9:15 AM–3:30 PM IST", "Pre-open session" or "Market closed · opens 9:15 AM IST, Mon–Fri". Hero eyebrows show a pulsing green "live" dot. The ticker tape and widgets update themselves through TradingView. The page adds no refresh logic of its own for news. — [kartavyabhushan.com/stocks](https://kartavyabhushan.com/stocks) (source `marketStatus`, `setInterval(marketStatus,60000)`)
- Switching dark mode re-renders every widget with the matching colour theme (`tvRefreshAll`). — [kartavyabhushan.com/stocks](https://kartavyabhushan.com/stocks)

**Mobile behaviour (390 px)**
- Below 760 px the top tabs are hidden and a fixed, frosted bottom tab bar appears with 6 icons (Markets, Pulse, Evaluate, News, Learn, Journal). The active tab is shown as a dark pill. Chips wrap onto several lines. — [kartavyabhushan.com/stocks](https://kartavyabhushan.com/stocks) (CSS `@media(max-width:760px)`; `refs/kartavyabhushan-news-phone-390-viewport.png`)
- The Live headlines grid is set with an inline `grid-template-columns:2fr 1fr` and does not collapse on phones. The headline column is only about 150 CSS px wide, so headlines get cut to about 3–4 words ("XAUUSD: Gold Seesaws…"). The SEBI and exchange cards sit squeezed beside it. The sticky header plus ticker tape take roughly 170 px of an 844 px-tall screen. — screenshot `refs/kartavyabhushan-news-live-headlines-phone-390-viewport.png` of [kartavyabhushan.com/stocks#news](https://kartavyabhushan.com/stocks#news)

**Related tabs that matter for a global-news feature**
- Markets tab:
  - "Markets · Indices, global markets, commodities and currencies" is a TradingView market-overview widget. Its tabs are India (Sensex, USD/INR, Gold), Global (S&P 500, Nasdaq 100, Nikkei 225, DAX) and Commodities & FX (Gold, Silver, Brent, USD/INR), with 1M/3M/1Y/5Y/All ranges.
  - Next to it is a Sensex "stock-heatmap": tiles grouped by sector (Finance, Energy minerals, Communications, Technology services, Consumer durables/non-durables, Utilities, Transportation, and so on), sized by market cap and coloured by % change on a −3% to +3% scale.
  - Below is a "Chart any BSE stock" lookup.

  — [kartavyabhushan.com/stocks#dashboard](https://kartavyabhushan.com/stocks#dashboard); screenshot `refs/kartavyabhushan-markets-overview-heatmap-desktop-1440-viewport.png`
- Pulse tab ("What could move markets today"):
  - A banner: "Context, not calls. The impact guide explains how these drivers have typically affected markets in the past. Markets react to surprises versus expectations, not to the headline itself. Nothing here predicts any price or recommends any action."
  - Sections:
    - "Today's key events": a TradingView economic calendar filtered to high and medium importance (`importanceFilter:"0,1"`) and the countries India, US, Euro area, China, Japan and UK. Rows show the date, time, country flag, importance bars, event name, then actual, forecast and prior.
    - "Rates & data, month by month": 9 tiles, each with a one-line "why it matters" and a 5-year mini chart. The tiles are RBI repo, India CPI, US CPI, EUR/INR, USD/INR, Brent, Gold, US Fed funds and Silver. Example: Brent is captioned "India imports most of its oil, so crude feeds into inflation, the deficit and the rupee."
    - "Impact guide": expandable cards.

  — [kartavyabhushan.com/stocks#pulse](https://kartavyabhushan.com/stocks#pulse); screenshot `refs/kartavyabhushan-pulse-desktop-1440-fullpage.png`
- Impact guide structure. Each of the 12 cards has:
  - a title and a cadence tag, such as "US Federal Reserve decision · Global · ~8 per year" or "Geopolitical shock · Event · unscheduled";
  - "what it is";
  - "Typical effect" lines with ▲ (positive), ▼ (negative) or ◆ (mixed) markers;
  - "Most sensitive" (sectors and assets);
  - "Risks & caveats".

  The 12 drivers are: RBI repo decision, CPI print, GDP, US Fed decision, Crude oil spike, Rupee move, FPI flows, Union Budget, Monsoon/IMD, Earnings season, Geopolitical shock, SEBI rule changes. — [kartavyabhushan.com/stocks#pulse](https://kartavyabhushan.com/stocks#pulse)
- Two cards quoted in full, because they are the closest match to FinLit's "which Indian sectors, how and why" brief — [kartavyabhushan.com/stocks#pulse](https://kartavyabhushan.com/stocks#pulse):
  - **US Federal Reserve decision**
    - Typical effect: "▼ Hawkish: stronger dollar, foreign outflows from India, rupee pressure"; "▲ Dovish: risk appetite improves and inflows into emerging markets"; "◆ IT exporters can gain from a weaker rupee".
    - Most sensitive: "Large caps with high foreign ownership, rupee, IT, metals".
    - Risk: "The 'dot plot' and press conference often move markets more than the rate decision."
  - **Crude oil spike**
    - Typical effect: "▼ Higher inflation, a wider current account deficit and a weaker rupee"; "▼ Input-cost pressure: paints, tyres, aviation, chemicals"; "▲ Upstream oil producers typically benefit".
    - Most sensitive: "Oil marketing companies, aviation, paints, tyres, rupee".
    - Risk: "Government tax and pricing decisions can blunt or delay the pass-through."
- Footnote under the guide: "Typical effects are generalisations. Real outcomes vary." The official sources are linked: RBI, MoSPI, US Federal Reserve, IMD. — [kartavyabhushan.com/stocks#pulse](https://kartavyabhushan.com/stocks#pulse)

### Inferences
- The site does not have a "global news to Indian sectors" engine. It has two halves that are not connected: a generic headline feed (News tab) and a static, well-written event-to-sector primer (Pulse tab). FinLit's chance is to join them. Each live story would be tagged with a driver type (Fed, crude, rupee, geopolitics, and so on), and the matching impact card, plus the specific Indian sectors and stocks, would appear inline with the story.
- Because the headlines sit inside a third-party iframe, the site cannot filter, label, summarise or translate them. It also cannot remove sensational or tip-like headlines from that feed. Its "hide tip-style stories" filter only applies to the Google News link it builds. FinLit would need its own licensed feed or an aggregator API to do story-level tagging and compliance filtering.
- The stylesheet still defines a card-grid news layout that the current markup does not use: `.news-grid`, a `.news.lead` card spanning 2 columns with a dark gradient background and 24 px headline, and a bold coloured `.src` source label. This suggests an earlier custom news-card design (lead story plus source label) was replaced by the widget.
- The "No tracking" badge sits uneasily with the TradingView Snowplow analytics pixel and the Cloudflare RUM beacon seen in the network log. Any similar claim by FinLit would need to account for third-party embeds.
- The relative timestamps were 2–4 days old at capture. The capture was on a Sunday, so this may be the weekend, but the widget does not let the site show how fresh the feed is or when it last updated.

### Gaps
- I could not determine which news providers feed TradingView's timeline widget for an India locale. The widget showed no provider names, and I did not open individual stories.
- I did not test the timeline widget during Indian market hours, or the Stocks, Indices, Commodities and Currencies chips. Their content may be more India-relevant than "Top stories" was.
- I did not review TradingView's embed-widget licence terms. Whether FinLit could use the same widgets commercially, and what attribution would be required, needs checking against TradingView's own terms.

## Q2. What does the Instagram reel (instagram.com/reel/DfkS44xS98W) show?

### Takeaway
I could not watch the video. Logged out, Instagram shows only "Watch this reel in the app / Open Instagram / Sign up", and the public embed's play control just links back to that same wall. The available metadata shows this:
- It is a reel by @eursgd (display name "Dorian Kristen", 29K followers) posted on 10 Nov 2026.
- The caption is "The ultimate Bloomberg Terminal alternative. Comment "Terminal" for access."
- The cover frame shows the words "THE BLOOMBERG TERMINAL" over a photo of a four-monitor Bloomberg terminal setup.

Which product or tool the video demonstrates is unknown.

### Cited Findings
- oEmbed metadata — [Instagram oEmbed](https://www.instagram.com/api/v1/oembed/?url=https://www.instagram.com/reel/DfkS44xS98W/):
  - title: "The ultimate Bloomberg Terminal alternative.\nComment "Terminal" for access."
  - author_name: `eursgd`, author_url https://www.instagram.com/eursgd, author_id 65587174258
  - media_id 4027427040860561174_65587174258
  - cover thumbnail 640×1137 (portrait reel)
- Page meta: og:title is "Dorian Kristen on Instagram: "The ultimate Bloomberg Terminal alternative. Comment "Terminal" for access."". og:description is "1,633 likes, 380 comments - eursgd on November 10, 2026". — [Instagram reel page](https://www.instagram.com/reel/DfkS44xS98W/)
- The public captioned embed shows:
  - the account `eursgd` with "21 posts · 29K followers";
  - the audio track "Aloboi · Dies Irae (Speed Raw)";
  - a "Play / Watch on Instagram" overlay;
  - 1,633 likes and "View all 380 comments";
  - the same two-line caption.

  The caption has no hashtags and no link. — [Instagram embed](https://www.instagram.com/reel/DfkS44xS98W/embed/captioned/); screenshot `refs/instagram-reel-embed-phone-390.png`
- Logged out, the reel page shows only "Continue on web | Watch this reel in the app | Open Instagram | Sign up". The plain-HTTP fetch was redirected to `/accounts/login/` with HTTP 429. Clicking the embed's media opens the same reel page in a new tab, and no `<video>` element ever loaded. — [Instagram reel page](https://www.instagram.com/reel/DfkS44xS98W/); screenshot `refs/instagram-reel-page-phone-390.png`
- The cover frame shows large white text "THE BLOOMBERG TERMINAL" on black, above a photo of a Bloomberg-branded four-monitor terminal. The screens show dense multi-panel dark layouts with green, red and blue tables, charts, pie charts and a world map, with a Bloomberg keyboard in front. — oEmbed `thumbnail_url` from [Instagram oEmbed](https://www.instagram.com/api/v1/oembed/?url=https://www.instagram.com/reel/DfkS44xS98W/); screenshot `refs/instagram-reel-cover-thumbnail.png`

### Inferences
- The caption ("Comment "Terminal" for access") follows the common comment-to-get-a-DM-link pattern. The reel is probably promoting a specific dashboard or tool as a cheaper, "terminal-like" alternative. The founder's phrase "Bloomberg-terminal-level" matches the cover. What the reel actually demonstrates (panels, news layout, maps, impact linking) cannot be determined from what I could access, so none of it should be assumed.
- The one visual signal available, the cover, is the classic Bloomberg look: dark background, dense multi-panel grid, colour-coded up/down tables, charts and a world map in one view. That suggests the founder wants a dense, information-rich "terminal" aesthetic rather than a blog-style news list.

### Gaps
- The video's content (which tool, which screens, any news-to-stock linking) could not be seen. The founder should name the tool shown, or share a screen recording or screenshots. Then the planners can study it directly.
- I did not try to read the 380 comments, which would need a login, or to follow the DM funnel, which would need commenting. Both are out of scope.

## Q3. Which ideas should FinLit adopt, and what should it avoid?

### Takeaway
Adopt four things from kartavyabhushan:
- the event-to-sector Impact card format (typical effect ▲/▼/◆, most sensitive sectors, risks and caveats, cadence tag, "context, not calls");
- the "why it matters to India" one-liners on macro tiles;
- the importance- and country-filtered economic calendar;
- the source, time and language filters with an explicit tip-story exclusion list.

Go further than kartavyabhushan by attaching those impact cards to each live story. Avoid its weaknesses: a generic, unexplained iframe feed; no publisher attribution per story; sending users off-site to read; and a layout that breaks on phones. Never use advice-like wording.

### Cited Findings (features worth adopting, as observed)
- **Event-to-impact card schema.** "Typical effect" lines carry a direction marker (▲ positive / ▼ negative / ◆ mixed), followed by "Most sensitive" (sectors and assets), "Risks & caveats", a cadence tag (e.g. "Policy · ~every 2 months", "Event · unscheduled"), and a one-sentence "what it is". — [kartavyabhushan.com/stocks#pulse](https://kartavyabhushan.com/stocks#pulse)
- **Hedged, non-predictive language.** The site uses "typically", "can", "often", "Markets react to surprises versus expectations, not to the headline itself", "Typical effects are generalisations. Real outcomes vary.", and "Initial reactions often reverse". — [kartavyabhushan.com/stocks#pulse](https://kartavyabhushan.com/stocks#pulse)
- **Macro tiles with an India-specific "why it matters" line** and a 5-year mini chart. Example: US Fed funds is captioned "Global cost of money. Higher US rates can pull foreign money out of India." — [kartavyabhushan.com/stocks#pulse](https://kartavyabhushan.com/stocks#pulse)
- **Economic calendar** limited to high and medium importance and to the economies that matter for India (IN, US, EU, CN, JP, GB). It shows actual, forecast and prior values. — [kartavyabhushan.com/stocks#pulse](https://kartavyabhushan.com/stocks#pulse)
- **Global context strip.** A persistent ticker (Sensex, USD/INR, Gold, Brent, S&P 500, Bitcoin) and an overview tabbed India / Global / Commodities & FX. — [kartavyabhushan.com/stocks](https://kartavyabhushan.com/stocks)
- **Sector heatmap.** Index constituents grouped by sector, sized by market cap and coloured by % change. — [kartavyabhushan.com/stocks#dashboard](https://kartavyabhushan.com/stocks#dashboard)
- **News filters.** Topic presets (including "Global markets" and "Commodities & rupee"), Indian publisher chips plus Reuters, time windows of 1h/24h/7d/30d, an English/Hindi switch, saved searches, and a transparent preview of the exact query. — [kartavyabhushan.com/stocks#news](https://kartavyabhushan.com/stocks#news)
- **Tip-story exclusion list**, on by default: "stocks to buy", "shares to buy", "target price", multibagger, "buy or sell", "stock picks", "stocks to watch", "intraday", "should you buy", "top picks", "trading ideas", "buy, sell". — [kartavyabhushan.com/stocks#news](https://kartavyabhushan.com/stocks#news)
- **Primary-source shortcuts** beside the news: SEBI circulars and press releases, and BSE/NSE corporate announcements. RBI, MoSPI, the Fed and IMD are linked as official sources. — [kartavyabhushan.com/stocks#news](https://kartavyabhushan.com/stocks#news), [#pulse](https://kartavyabhushan.com/stocks#pulse)
- **Clear data-delay and attribution notes.** "BSE data is delayed by at least 15 minutes", a per-widget credit, and a "Not affiliated with SEBI, NSE, BSE or TradingView" line. — [kartavyabhushan.com/stocks](https://kartavyabhushan.com/stocks)
- **Mobile bottom tab bar** with 6 icon tabs, and a market-open/closed pill in IST. — [kartavyabhushan.com/stocks](https://kartavyabhushan.com/stocks)

### Cited Findings (weaknesses to avoid, as observed)
- **Headlines carry no context.** There is no summary, no "why it matters", no Indian sector or stock tags, and no publisher name. Each item is only a ticker prefix, a relative time and a headline. At capture the "Top stories" feed was mostly US tech and crypto. — [kartavyabhushan.com/stocks#news](https://kartavyabhushan.com/stocks#news); `refs/kartavyabhushan-news-live-headlines-desktop-1440-viewport.png`
- **Search sends users away.** The stock search and the finder both open Google News in a new tab. The site states it "doesn't copy or display Google News content". — [kartavyabhushan.com/stocks#news](https://kartavyabhushan.com/stocks#news)
- **No grouping.** Stories are not grouped by region or by importance. The only grouping is TradingView's asset-class chips. — [kartavyabhushan.com/stocks#news](https://kartavyabhushan.com/stocks#news)
- **The phone layout breaks.** The 2-column news grid does not stack at 390 px, so headlines get cut to a few words. — `refs/kartavyabhushan-news-live-headlines-phone-390-viewport.png`
- **Engagement bait.** The reel gates access behind "Comment "Terminal" for access". — [Instagram reel page](https://www.instagram.com/reel/DfkS44xS98W/)

### Inferences
**Concrete ideas for FinLit's Global news and markets feature**

1. **Impact card on every story.** Each global story gets a structured block:
   - which driver it is (Fed, crude, rupee, China data, geopolitics, tariffs, and so on);
   - "How it typically reaches India", as the transmission channel (rupee, crude import bill, FPI flows, input costs, export demand);
   - Indian sectors exposed, each with ▲/▼/◆ and a one-line why;
   - example listed companies, shown as "companies with exposure", not as picks;
   - "Risks & caveats";
   - an "As of" timestamp and the source.

   This is the Pulse Impact guide's schema, made live and specific to each story.
2. **Driver library as the explainer layer.** Keep evergreen cards (about 12 to start, matching the Pulse list, plus global ones such as China stimulus, US tariffs, Middle East supply shocks, the dollar index and US yields) that stories link into. The library would teach the method, and the live stories would show it being applied.
3. **Global calendar plus "what to watch" for India.** Filter to high and medium importance and to India-relevant economies. Show actual, forecast and prior, and add a one-line "India angle" for each scheduled event.
4. **Macro tiles with India "why it matters" lines.** Cover Brent, DXY, USD/INR, the US 10-year yield, Fed funds, gold, copper, China PMI, and FPI flows.
5. **Organise stories along several axes.** Group by region (US, Europe, China, Japan, Middle East, Emerging markets), by importance (high/medium/low badges), by Indian sector affected, and by time ("Last hour / Today / This week"). The reference only offers asset-class chips.
6. **Name the publisher on every story** and link to the original. Add a visible "Updated hh:mm IST" so freshness is clear. The reference widget shows neither.
7. **Compliance filter at ingestion.** Reuse the tip-word exclusion list, extended with terms such as "target", "multibagger", "buy/sell/hold", "accumulate", "stop loss" and "price target", as a server-side filter and a lint for any AI-written summary.
8. **Primary-source links next to stories**: RBI, SEBI, PIB, MoSPI, BSE/NSE filings, the Fed, the ECB, China's NBS.
9. **Hindi toggle.** The reference offers Hindi for search, which signals demand.
10. **Terminal-density desktop, stacked mobile.** The Bloomberg-style multi-panel grid the reel's cover evokes (news list, impact panel, world map or regional heatmap, calendar, global indices strip) should collapse to a single column with tabs on phones. It should not repeat the reference's squeezed two-column layout.
11. **Sector heatmap linked to news.** Clicking a sector tile filters the news to stories tagged with that sector. This is an extension the reference does not have, since its heatmap and news are unconnected.

**Things to avoid**
- Any buy/sell/hold, target, "stocks to buy" or "top picks" wording, in FinLit's own copy or in third-party headlines shown in the page. An embedded iframe feed would make that impossible to control.
- Predictive phrasing ("will rise"). Use "has typically", "can" and "historically".
- Gating features behind comments, DMs or logins, as the reel does.
- Unexplained, US-centric headline dumps.
- Sending users off-site for core reading.
- "No tracking" claims that third-party embeds would contradict.
- Fixed side-by-side grids that don't stack on phones.

### Gaps
- What the Instagram reel's tool actually looks like, so its specific layout ideas (if any) cannot be listed. Ask the founder.
- Whether TradingView or other widget licences allow commercial reuse on finlitventures.com was not checked. That falls to the data-sourcing research.
