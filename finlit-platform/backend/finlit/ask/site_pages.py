"""Every FinLit page FinLit AI can read (task #614; the owner, 7 Dec 2026: "our finlit AI not covering lot of pages on our website also as i tested
now it didn't even read result page as i asked question regarding, this is the big major gap and lot of things goings missing, please solve these
kind of issues on very high level").

The audit of 7 Dec 2026: 232 of the 257 data routes the website's pages read were read by no FinLit AI tool; the tools had been added by hand for a
few pages at a time. This module is the one list of the member-facing pages: what each shows, the website routes it reads (the same routes the page
reads, asked as the member through ask/gateway.py, so the member's plan decides what comes back, exactly as on the page), the words that point to it,
and its link. One tool, read_finlit_page, reads any of them. tests/test_ask_614.py fails when a page is added to the website (frontend App.tsx) or a
data route to the API without being listed here, in another FinLit AI tool, or in NOT_READ with the reason, so the gap cannot open again.

Each read is (route, parameters, what it needs): "{symbol}", "{id}", "{query}", "{date}", "{today}", "{from}" and "{to}" in a route or a parameter
are filled from the tool's arguments; a read whose need is missing is left out (said in the result)."""
from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from ..mcp.gateway import Gateway, ToolError
from ..mcp.tools import Out


@dataclass(frozen=True)
class Read:
    route: str
    params: Tuple[Tuple[str, str], ...] = ()
    needs: Optional[str] = None          # "symbol" or "id": the read is made only when the argument is given
    rows: int = 25                       # list rows kept from this read (the rest counted)


@dataclass(frozen=True)
class Page:
    key: str
    title: str
    link: str                            # the page's address; {symbol} / {id} filled when given
    shows: str                           # what the page shows, in the member's words (the tool's description lists it)
    reads: Tuple[Read, ...]
    cues: str = ""                       # words in a question that point to this page (regex, case-insensitive)
    paths: Tuple[str, ...] = ()          # the website paths of this page (regex on location.pathname), for the page the member is on
    id_is: str = ""                      # what `id` means on this page


def R(route: str, needs: Optional[str] = None, rows: int = 25, **params: str) -> Read:
    return Read(route, tuple((k.rstrip("_"), v) for k, v in params.items()), needs, rows)


PAGES: Tuple[Page, ...] = (
    # ---------------------------------------------------------------------------------------------------- results
    Page("results", "Results calendar", "/results",
         "the results calendar: which companies declare quarterly results on which day (the last few days and the next week), the day's declared "
         "results with FinLit's verdict on each (Strong, Good, In line, Weak, Poor, Loss), and when FinLit last updated them",
         (R("/api/results/calendar", from_="{from}", to="{to}", symbols="{symbol}", rows=40), R("/api/results/quarter", status="declared", sort="date", dir="desc", limit="40", date="{date}", rows=40),
          R("/api/results/status")),
         r"\bresults?\b.*\b(today|this week|next week|calendar|upcoming|due|declared|announced|season|schedule)|\b(results? (?:calendar|date|day)|board meeting|who (?:declares|reports))\b"
         r"|\b(aaj|kal) .*result", (r"^/results/?$",)),
    Page("results_quarter", "Latest results (quarter)", "/results/quarter",
         "every company's latest quarterly result in one table: revenue, profit and margin growth year on year and quarter on quarter, FinLit's verdict, "
         "filters by sector, industry, size, index and verdict",
         (R("/api/results/quarter", quarter="{id}", q="{query}", sort="date", dir="desc", limit="50", verdict="{verdict}", rows=50),),
         r"\b(latest|quarterly|q[1-4]) results?\b|\bresults? (?:of|for) (?:the )?(?:quarter|q[1-4])|\b(beat|miss)\w*\b.*\bresults?|\bstrong results\b|\bweak results\b",
         (r"^/results/quarter/?$",), "the quarter as its end month, for example 2026-09 for July to September 2026 (Q2 FY27); without it the latest"),
    # ---------------------------------------------------------------------------------------------------- markets
    Page("markets", "Markets today", "/markets",
         "the market today: Nifty, Sensex and every NSE index with the day's move and valuation, global markets (US, Europe, Asia, crude, gold, the "
         "dollar), FII and DII flows and commodity prices",
         (R("/api/indices", rows=40), R("/api/global-markets"), R("/api/flows", rows=10), R("/api/commodity-prices")),
         r"\b(market today|markets today|how (?:is|was) the market|nifty|sensex|bazaar|global markets?|dow|nasdaq|s&p|wall street|asian markets?)\b",
         (r"^/markets/?$", r"^/dashboard/?$")),
    Page("indices", "Index valuations", "/premium/markets",
         "every NSE index's P/E and P/B against its own five years, and its returns; with id, one index's daily level and valuation history",
         (R("/api/indices/board", rows=60), R("/api/indices/{id}/valuation", needs="id"), R("/api/indices/{id}/history", needs="id", rows=30)),
         r"\b(index (?:p/?e|valuation)|nifty (?:p/?e|valuation)|is the (?:market|nifty) (?:expensive|cheap)|index returns?)\b",
         (r"^/premium/markets/?$",), "the index code, for example NIF50"),
    Page("global_markets", "Global markets", "/markets",
         "FinLit's world figures from its own store, each with its source, delay and time: US, European and Asian indices, bond yields, crude, gold, "
         "the dollar index and currencies", (R("/api/global-markets"),),
         r"\b(global|world|us|american|european|china|japan) (?:markets?|stocks|indices|yields?)\b|\b(crude|brent|dollar index|dxy|us 10[- ]year)\b"),
    Page("seasonality", "Seasonality and cycles", "/markets/seasonality",
         "how each Indian index, sector and theme has done month by month (the average and median month, how often it rose, best and worst years), "
         "which sectors led the NIFTY 500 in a chosen month, and the leading and lagging turns of each sector over the years; it describes the past and is not a forecast",
         (R("/api/markets/seasonality", rows=40), R("/api/markets/cycles", rows=40)),
         r"\b(seasonality|seasonal(?:ly)?|month(?:ly)? pattern|best months?|worst months?|sector cycles?|sector rotation (?:by|over the) (?:month|years?)|which sectors? (?:lead|led) in)\b",
         (r"^/markets/seasonality/?$",)),
    Page("world_markets", "World markets screen", "/world/markets",
         "every world market on one screen, each tile with its source, delay, time and whether its market is open: world indices, US index futures, "
         "India funds and ADRs abroad, currencies, rates, commodities, crypto and volatility, GIFT Nifty (with the overnight India proxies when its "
         "price is old), the ADR table in rupees beside the NSE close, FinLit's gauges and India beside sixteen emerging economies, each with how "
         "that market reaches India", (R("/api/world/markets", rows=80),),
         r"\b(gift nifty|sgx nifty|adrs?|us futures|dow futures|nasdaq futures|emerging markets?|world markets? screen|overnight (?:cues?|markets?)|"
         r"bitcoin|ether(?:eum)?|vix)\b", (r"^/world/markets/?$",)),
    Page("commodities", "Commodities", "/premium/markets",
         "MCX commodity prices (gold, silver, crude, natural gas, base metals) with their day change; with id, one commodity's history",
         (R("/api/commodity-prices"), R("/api/commodity-prices/history", needs="id", code="{id}", range="1Y", rows=30), R("/api/premium/commodities")),
         r"\b(gold|silver|crude|natural gas|copper|aluminium|zinc|commodit\w*|mcx)\b", (r"^/commodities/?$",), "the commodity code, for example GOLD"),
    Page("fii_dii", "FII and DII flows", "/fii-dii",
         "daily net buying and selling by foreign and domestic institutions, with month and period totals, and NSDL's fortnightly FPI flows by sector",
         (R("/api/flows", rows=30), R("/api/flows/sectors", rows=30)),
         r"\b(fii|dii|fpi|foreign (?:investors?|institutions?)|domestic institutions?|institutional (?:flows?|buying|selling))\b", (r"^/fii-dii/?$",)),
    Page("deals", "Block and Bulk Deals", "/markets/block-bulk-deals",   # task #751 E1: the deals' own Markets page (they were on the News page)
         "NSE's bulk, block and short-selling deals of the last days, at a glance and trade by trade; with symbol, every deal in one share; with id, "
         "every deal by one client",
         (R("/api/deals/summary", days="7"), R("/api/deals", days="7", q="{query}", rows=40), R("/api/deals/stock/{symbol}", needs="symbol", rows=40),
          R("/api/deals/client/{id}", needs="id", rows=40)),
         r"\b(bulk deals?|block deals?|short[- ]sell\w*|who bought|who sold|big investors? (?:bought|sold))\b", (r"^/deals/?$", r"^/markets/block-bulk-deals/?$"), "the client's name"),
    Page("ipo", "IPOs", "/ipo/{id}",
         "upcoming, open and recent IPOs with price band, dates and size, every past IPO's listing gain against its grey-market premium (GMP); with id, "
         "one IPO in full",
         (R("/api/ipos", rows=30), R("/api/ipos/gmp-record", rows=30), R("/api/ipos/record/{id}", needs="id")),
         r"\b(ipo|ipos|gmp|grey market|listing gain|public issue|subscription status|sme ipo)\b", (r"^/ipo/?$", r"^/ipo/all/?$", r"^/ipo/(?P<id>\d+)/?$"),
         "the IPO's record number"),
    Page("options", "Option chain", "/premium/options",
         "the F&O underlyings, their expiries, and with id (the underlying) the option chain of the nearest expiry",
         (R("/api/options/underlyings", rows=40), R("/api/options/expiries", needs="id", u="{id}")),
         r"\b(option chain|options? data|open interest|\boi\b|put[- ]call|pcr|expiry|strike)\b", (r"^/premium/options/?$",), "the underlying, for example NIFTY"),
    Page("lab", "Trading lab", "/lab",
         "the trading lab's reads: market mood, global cues before the open, the scanner, the RSI grid of F&O stocks, order flow and money flow",
         (R("/api/lab/mood"), R("/api/lab/global"), R("/api/lab/scanner", rows=30), R("/api/lab/flow"), R("/api/lab/flow/money", rows=30)),
         r"\b(market mood|global cues|order flow|money flow|rsi grid|scanner|gift nifty|pre[- ]?open)\b", (r"^/lab/?$", r"^/lab/flow/?$")),
    # ---------------------------------------------------------------------------------------------------- sectors and the economy
    Page("sector", "Sector or industry page", "/sectors/{id}",
         "one NSE sector or industry group on Sector Pulse: its state and how it got there, its stocks and how many are rising, its year, its "
         "Sector Rotation box, and its Global links (the world drivers and Global Desk stories that reach the group, and how)", (R("/api/sectors/{id}", needs="id", rows=40), R("/api/sectors/{id}/year", needs="id", rows=20), R("/api/rotation/{id}", needs="id"),
          R("/api/world/links/sector/{id}", needs="id", rows=12)),
         r"\b(industry|sector) (?:page|group)\b", (r"^/sectors/(?!rotation)(?P<id>[a-z0-9-]+)/?$",), "the sector's slug as in its address"),
    Page("sector_map", "Sector map and what happened next", "/sectors",
         "the industry map (every industry as a point: stocks rising, distance from its high), what happened next after each state in the past, "
         "and every group's weekly state over the last year",
         (R("/api/sector-map", rows=60), R("/api/sector-next", rows=30), R("/api/sector-playback", rows=20)),
         r"\b(industry map|sector map|what happened next|playback)\b"),
    Page("macro_outlook", "Macro outlook by sector", "/outlook/{symbol}",
         "how the economy bears on each of the 18 sectors: each sector's macro score, sentiment and the indicators behind it; with id, one sector's "
         "indicators and history; with symbol, one company's macro outlook",
         (R("/api/macro/sector-impact", q="{query}", rows=30), R("/api/macro/sectors/{id}/indicators", needs="id"), R("/api/stocks/{symbol}/macro-outlook", needs="symbol")),
         r"\b(macro (?:outlook|impact|score|backdrop)|how (?:does|will) (?:inflation|rates?|the economy|rbi) (?:affect|impact)|tailwinds?|headwinds?)\b",
         (r"^/outlook/?$", r"^/outlook/(?P<symbol>[A-Za-z0-9&._-]+)/?$"), "the sector's name"),
    Page("world", "World news and drivers", "/world/drivers",
         "the Global Desk: the market-moving world stories (each with the Indian sectors and listed shares it reaches), the drivers (oil, rates, "
         "the dollar, China ...) and how they "
         "reach Indian sectors, the gauges and the coming events calendar",
         (R("/api/world/stories", hours="48", limit="20", rows=20), R("/api/world/drivers", rows=30), R("/api/world/gauges", rows=30),
          R("/api/world/calendar", rows=30), R("/api/world/drivers/{id}", needs="id")),
         r"\b(world news|global news|geopolit\w*|war|tariffs?|fed|federal reserve|opec|china|us economy|economic calendar|global events?|drivers?)\b",
         (r"^/world/(?:sources|drivers|gauges|calendar)(?:/(?P<id>[A-Za-z0-9_-]+))?/?$",), "the driver's code"),
    Page("world_desk", "Global Desk", "/world/story/{id}",
         "the Global Desk's feed: only market-moving world news of the last hours, each story with the Indian sectors and listed shares it "
         "reaches, its outlets, drivers, importance and FinLit's "
         "summary where one was made; with id, one story: its reports, its timeline and how it reaches India (the matched drivers, the channels "
         "and the NSE sectors)", (R("/api/world/stories", hours="24", limit="30", rows=30), R("/api/world/stories/{id}", needs="id", rows=30),
                                 R("/api/world/stories/{id}/impact", needs="id"), R("/api/world/stories/{id}/questions", needs="id")),
         "", (r"^/world/?$", r"^/world/story/(?P<id>[0-9]+)/?$"), "the story's number"),
    Page("world_brief", "India pre-open brief", "/world/brief",
         "the India pre-open brief (from 07:50 IST) and the evening wrap (from 20:30 IST), built from FinLit's own figures: GIFT Nifty or the "
         "overnight India signal, the US close and India's funds and ADRs in New York, Asia, Brent, the rupee, the US 10-year, FPI and DII flows, "
         "the night's top stories with how each reaches India and the day's calendar; the evening: the Nifty 50 close, breadth and sector medians",
         (R("/api/world/brief", rows=30),),
         r"\b(pre[- ]?open brief|morning brief|evening wrap|market wrap|before the open|overnight brief)\b", (r"^/world/brief/?$",)),
    # Global Desk Part 17 (task #642, docs/WORLD.md D93-D96): the sector heat map and the analog explorer, behind the world_desk switch and the Gold tier.
    Page("world_sectors", "Sector heat from world events", "/world/sectors",
         "an exposure map, not a forecast: NSE's 22 sectors against the world drivers in the news in the last 24 hours (or 7 days), each cell's "
         "intensity (coverage of matched stories plus the size of the driver's market move, never a direction), the channel rules behind it, its "
         "stories and Sector Pulse's breadth beside each sector; and the analog explorer: how FinLit's sectors moved against the Nifty 500 after "
         "each of the eight market triggers in the past (N, median, IQR, share positive at 1, 5 and 20 sessions), with id, one trigger",
         (R("/api/world/sector-heat", window="24h", rows=22), R("/api/world/analogs", rows=20),
          R("/api/world/analogs", needs="id", trigger="{id}", rows=40), R("/api/world/events", rows=20)),
         "", (r"^/world/sectors/?$",), "the trigger's key, such as brent_up_5pct_week"),
    Page("world_methodology", "Global Desk methodology and corrections", "/world/methodology",
         "how the Global Desk forms stories, tags their drivers and links them to India; the sources and their lanes with delays and as-of times; "
         "the gold set's size, versions and scores for tagging and linking; and the corrections log",
         (R("/api/world/methodology", rows=40),),
         r"\b(methodology|how (?:does|do) (?:finlit|the (?:global )?desk) (?:tag|link|check|form|cluster)\w*|gold set|corrections? log)\b",
         (r"^/world/methodology/?$",)),
    Page("news_journal", "News journal", "/news/journal/{id}",
         "FinLit's written news journal: the day's stories explained, newest first; with id, one story in full",
         (R("/api/news-journal", limit="15", rows=15), R("/api/news-journal/{id}", needs="id")),
         r"\b(news journal|journal)\b", (r"^/news/journal/?$", r"^/news/journal/(?P<id>[a-z0-9-]+)/?$"), "the story's slug"),
    # ---------------------------------------------------------------------------------------------------- companies
    Page("concalls", "Concall monitor", "/concalls",
         "the latest and upcoming earnings calls with their AI summaries; with symbol, a company's earnings-call summaries by quarter",
         (R("/api/concalls", tab="latest", q="{query}", limit="30", rows=30), R("/api/earnings-calls/{symbol}", needs="symbol", rows=8)),
         r"\b(concalls?|con calls?|earnings calls?|conference calls?|management commentary|what did management say)\b", (r"^/concalls/?$",)),
    Page("company_brief", "Company brief and ownership", "/stocks/{symbol}",
         "a company's AI brief, its ownership insights (who bought and sold, pledges), the screens it is on, its leadership label against its peers, "
         "its filing scores, its trading facts (F&O, surveillance, margin), and its Global links (the world drivers and Global Desk stories "
         "that reach the company, and how: named in the story, through its own filings, or through a channel rule)",
         (R("/api/stocks/{symbol}/brief", needs="symbol"), R("/api/stocks/{symbol}/ownership-insights", needs="symbol"),
          R("/api/screener/presets/for/{symbol}", needs="symbol"), R("/api/stocks/{symbol}/leadership", needs="symbol"),
          R("/api/stocks/{symbol}/filing-scores", needs="symbol", rows=10), R("/api/stocks/{symbol}/trading", needs="symbol"),
          R("/api/world/links/stock/{symbol}", needs="symbol", rows=12)),
         r"\b(brief|leader|laggard|in line|which screens|surveillance|asm|gsm|f&o stock|margin trading)\b", (r"^/stocks/(?P<symbol>[A-Za-z0-9&._-]+)/?$",)),
    Page("timeline", "Company timeline", "/timeline/{symbol}",
         "a company's milestones over the years: listings, splits, bonuses, acquisitions, management changes, big orders, with dates",
         (R("/api/stocks/{symbol}/milestones", needs="symbol", rows=40),),
         r"\b(timeline|milestones?|history of the company|when did .* (?:list|split|acquire))\b", (r"^/timeline/(?P<symbol>[A-Za-z0-9&._-]+)/?$",)),
    Page("stress_lab", "Stress Lab", "/research/stress-lab/{symbol}",
         "how a company's profit and balance sheet hold up when sales, margins, rates or the rupee move against it, with its peer; without a symbol, "
         "the companies covered", (R("/api/stress/{symbol}/page", needs="symbol"), R("/api/stress/covered", rows=40)),
         r"\b(stress[- ]?test\w*|stress lab|what if (?:sales|revenue|margins?|rates?)|downside scenario|worst case)\b",
         (r"^/research/stress-lab/?$", r"^/research/stress-lab/(?P<symbol>[A-Za-z0-9&._-]+)/?$")),
    Page("dcf", "DCF and reverse valuation", "/dcf-calculator",
         "a company's discounted cash flow inputs (cash flows, growth, the cost of capital) and the growth its price assumes (reverse DCF)",
         (R("/api/dcf/company/{symbol}", needs="symbol"),),
         r"\b(dcf|discounted cash flow|intrinsic value|fair value|reverse (?:dcf|valuation)|growth (?:the|its) price (?:assumes|implies))\b",
         (r"^/dcf(?:-calculator)?/?$", r"^/reverse-valuation/?$")),
    Page("prism_history", "FinLit Prism history", "/prism/{symbol}",
         "how a company's FinLit Prism score, its four parts and its two technical views moved over time (Gold)",
         (R("/api/prism/history", needs="symbol", symbol="{symbol}", rows=30),),
         r"\b(prism (?:history|trend|over time|changed|moved))\b", (r"^/prism/(?P<symbol>[A-Za-z0-9&._-]+)/?$",)),
    Page("technicals", "Technicals against the sector", "/stocks/{symbol}",
         "a company's technical position against its sector group: trend, strength and where it sits in its sector",
         (R("/api/technicals/{symbol}/sector", needs="symbol"),),
         r"\b(technicals?|trend|relative strength|rsi|moving average|support|resistance)\b"),
    Page("discovery", "Discovery", "/discover",
         "companies grouped by the themes their newest investor presentations and calls talk about (AI, defence, solar, batteries ...), with the "
         "passages and pages; with symbol, one company's themes and passages",
         (R("/api/discovery/board", rows=40), R("/api/discovery/company", needs="symbol", symbol="{symbol}")),
         r"\b(discover\w*|themes?|which companies (?:are|talk) (?:in|about)|exposure to)\b", (r"^/discover(?:/.*)?$", r"^/discovery/?$")),
    Page("superinvestors_tracked", "Tracked superinvestors", "/superinvestors/{id}",
         "the superinvestors FinLit tracks and what each bought and sold in the latest quarter; with id, one investor's portfolio",
         (R("/api/superinvestors/tracked", rows=40), R("/api/superinvestors/{id}", needs="id")),
         r"\b(superinvestors?|big investors?|ace investors?|jhunjhunwala|kacholia|damani|dolly khanna|vijay kedia)\b",
         (r"^/superinvestors/?$", r"^/superinvestors/(?:name/)?(?P<id>[A-Za-z0-9_-]+)/?$"), "the investor's key"),
    Page("screens", "Ready-made screens", "/screener",
         "FinLit's ready-made stock screens with today's count, the theme screens and the top gainers; with id, one screen's companies",
         (R("/api/screener/ready", rows=40), R("/api/screener/presets", rows=40), R("/api/screener/presets/{id}", needs="id", rows=40), R("/api/screener/gainers", rows=20)),
         r"\b(ready[- ]made screens?|preset screens?|top gainers?|gainers|losers|stocks? (?:to|that) (?:screen|filter))\b",
         (r"^/screener/?$", r"^/query-builder/?$"), "the screen's id"),
    Page("taxonomy", "Industry classification", "/companies",
         "NSE's four-level classification (macro sector, sector, industry, basic industry) and, with symbol, a company's place in it",
         (R("/api/taxonomy", rows=40), R("/api/taxonomy/company/{symbol}", needs="symbol")),
         r"\b(classification|macro sector|basic industry|which (?:sector|industry) (?:is|does))\b", (r"^/companies(?:/[A-Za-z])?/?$",)),
    # ---------------------------------------------------------------------------------------------------- funds and ETFs
    Page("funds", "Mutual funds", "/funds/{id}",
         "mutual fund schemes (with query, the schemes whose name matches), the funds members look at most, and with id (the scheme code) one "
         "scheme in full: NAV, returns, risk, costs, portfolio, its Mutual Fund Score, its AUM watch, and its Global links (the share of its weight that each world driver reaches "
         "through its holdings)",
         (R("/api/mf/hot", rows=20), R("/api/mf/search", q="{query}", limit="20", rows=20), R("/api/mf/{id}", needs="id"), R("/api/mf/{id}/facts", needs="id"), R("/api/mf/{id}/score", needs="id"),
          R("/api/mf/{id}/portfolio", needs="id", rows=20), R("/api/mf/{id}/aum-watch", needs="id"),
          R("/api/world/links/fund/{id}", needs="id", rows=12)),
         r"\b(mutual funds?|mf|scheme|nav|sip in)\b", (r"^/funds/?$", r"^/funds/screener/?$", r"^/funds/(?P<id>\d+)(?:/similar)?/?$"), "the scheme code"),
    Page("fund_scores", "Mutual Fund Score", "/fund-score-screener",
         "the Mutual Fund Score: each sub-category's median score and band counts, the Fund Score Screener (Gold), and with id (the sub-category) "
         "its leaderboard", (R("/api/mf/scores/categories", rows=60), R("/api/mf/score-screener", rows=40), R("/api/mf/leaderboard", needs="id", sub="{id}", rows=30)),
         r"\b(fund score|mutual fund score|best scored funds?|leaderboard|top (?:rated|scored) funds?)\b",
         (r"^/fund-score-screener/?$", r"^/methodology/mf-score/?$"), "the sub-category, for example Flexi Cap"),
    Page("fund_insights", "Mutual fund insights", "/funds/insights",
         "the monthly mutual fund industry picture: inflows and outflows by category, AUM, SIP flows, with the month before",
         (R("/api/mf/insights", rows=40),), r"\b(fund (?:flows?|inflows?|outflows?)|amfi|industry aum|mutual fund industry)\b", (r"^/funds/insights/?$",)),
    Page("sip_pulse", "SIP Pulse", "/sip-pulse",
         "AMFI's SIP flows by category and FinLit's sector fund groups: where monthly SIP money is going", (R("/api/mf/sip-pulse", rows=40),),
         r"\b(sip (?:flows?|pulse|book|inflows?)|where (?:is )?sip money)\b", (r"^/sip-pulse/?$",)),
    Page("fund_compare", "Fund compare", "/funds/compare",
         "two to four schemes side by side (with id, the scheme codes separated by commas): facts, returns, risk and the NAV lines",
         (R("/api/mf/compare", needs="id", ids="{id}", range="3Y"),), r"\b(compare (?:the )?funds?|fund vs|which fund)\b", (r"^/funds/compare/?$",),
         "the scheme codes, comma separated"),
    Page("etfs", "ETFs", "/etfs/{symbol}",
         "ETFs listed on NSE with price, NAV, premium and returns; with symbol, one ETF in full: tracking against its index, portfolio, facts, score, "
         "and its Global links (the share of its weight that each world driver reaches through its holdings)",
         (R("/api/etf", q="{query}", limit="40", rows=40), R("/api/etf/{symbol}", needs="symbol"), R("/api/etf/{symbol}/facts", needs="symbol"),
          R("/api/etf/{symbol}/portfolio", needs="symbol", rows=20), R("/api/etf-vs-index/for/{symbol}", needs="symbol"), R("/api/mf/etf/{symbol}/score", needs="symbol"),
          R("/api/world/links/etf/{symbol}", needs="symbol", rows=12)),
         r"\b(etfs?|exchange traded|index funds?|tracking error|niftybees|goldbees)\b", (r"^/etfs/?$", r"^/etfs/(?P<symbol>[A-Za-z0-9&._-]+)/?$")),
    Page("etf_vs_index", "ETF against index fund", "/etfs/compare-index-funds",
         "the indices that ETFs and index funds follow, with the products of each, so an ETF and an index fund on the same index can be compared",
         (R("/api/etf-vs-index/options", rows=40),), r"\b(etf (?:vs|or|against) index fund|index fund (?:vs|or) etf)\b", (r"^/etfs/compare-index-funds/?$",)),
    # ---------------------------------------------------------------------------------------------------- FinLit Learn docs (task #640)
    Page("learn_docs", "FinLit Learn docs", "/learn",
         "FinLit Learn's sector, industry and economy docs: each section's one-line answer, text and tables as this member's plan opens them, with the "
         "doc, section and as-of date to cite; with id, one doc (its address, for example /learn/economy/cpi-inflation); with a query, also the parts "
         "of the docs (each sub-heading, company profile or question, Full reports included) that answer it best, searched across every doc when no "
         "id is given",
         (R("/api/learn/ai", id="{id}", q="{query}", rows=20),),
         r"\b(finlit learn|learn docs?|sector docs?|industry docs?|economy docs?|index docs?|tool guides?)\b",
         (r"^/learn/?$", r"^(?P<id>/learn/(?:sectors|economy|indices|tools)/[A-Za-z0-9/_-]+?)/?$"), "the doc's address, for example /learn/economy/cpi-inflation"),
)

BY_KEY: Dict[str, Page] = {p.key: p for p in PAGES}

# Website routes no page above reads, each with why FinLit AI does not need it (tests/test_ask_614.py): the member's own account and settings,
# admin and job routes, a file or an export, a lookup another FinLit AI tool already makes, or a page with no data of its own.
NOT_READ: Dict[str, str] = {
    "ipo/:id/drhp": "the reader of an IPO's offer document (task #927): the PDF itself, streamed from SEBI, the company or its lead manager and never kept; FinLit holds the link only",
    "ipo/year/:year": "one year's IPOs by name and date (task #921): a list of links to the IPO pages, which the IPO tools read",
    "funds/house/:slug": "one fund house's funds by name (task #921): a list of links to the fund pages, which the fund tools read",
    "research/data|research/data/:slug": "FinLit's monthly data stories (task #787): a table worked out once a month from the stored company figures FinLit AI already reads through the screener; the page, its CSV and its Markdown copy carry the story itself",
    "login|forgot-password|reset-password|verify-email|unsubscribe|account|account/:tab|admin|admin/login|admin/feedback|admin/alerts-news|admin/community|console": "the member's account or the team's console",
    "plans|faq|services|about|contact|feedback|why-we-exist|mcp|browser-extension|legal/:doc|status|leadership-label|tools|premium|my-investments|research|calculators|methodology":
        "the site's own information and menu pages (Research is the menu of research tools; Calculators and Methodology, task #665, list the calculators and the method pages), no market data of their own",
    "editorial-policy|corrections|data-sources": "the trust pages (task #679): how FinLit makes, checks and corrects what it publishes and where its figures come from, fixed text with no market data of their own",
    "eps-calculator|sip-calculator|xirr-calculator|sharpe-ratio-calculator|sortino-ratio-calculator": "calculators: FinLit AI works the same sums from the member's figures",
    "learn/sector-rotation|learn/sector-signals|learn/fno-academy|learn/fno-academy/:slug|glossary|glossary/:id|learn/paths|learn/paths/:slug|blog|blog/:slug":
        "learning pages: lookup_glossary and get_insights_and_blogs read them (learn/paths, task #786: ordered lists of glossary terms)",
    "forum/*": "members' forum posts: their own words, not FinLit's data",
    "filing/:id/:page": "one page of a kept filing, opened from an answer's figure (task #840, D7): search_documents reads the same pages",
    "alerts|alerts/sent|watchlist|holdings|mf-portfolio|etf-portfolio|portfolio": "the member's own lists: get_my_portfolio, get_my_funds and get_my_watchlists read them",
    "my-investments/report": "My investments report (task #957): the member's own holdings in one report, worked out by code from the lists, scores, prices and filings that get_my_portfolio, get_my_funds and the company tools already read",
    "brief": "the member's own morning brief (task #831, D10): built from their holdings and watchlists, which get_my_portfolio and get_my_watchlists read; its filings, results and policy lines are read by get_news_and_filings and get_india_economy",
    "research-reports": "the member's own requested research reports (task #804): built by code from the company pages and FinLit Learn documents that get_company_card, get_company_section, get_financials and search_documents already read; a report itself is the member's own",
    "world/alerts|world/digest": "the member's own Global Desk alerts and exposure digests (task #648): built from their saved feeds, holdings and watchlists, which get_my_portfolio and get_my_watchlists read; the stories themselves are on the Global Desk's pages",
    "stocks/:symbol|compare|graphs|graphs/advanced/:section|prism|prism/:symbol|premium/report|premium/report/:symbol": "company pages: get_company_card, get_company_section, get_finlit_prism and get_financials read them",
    "advanced-score-screener|sectors|sectors/rotation|superinvestors|superinvestors/name/:key|superinvestors/:key|macro|news|documents|timeline|research/stress-lab|research/stress-lab/:symbol|outlook|outlook/:symbol|dcf|reverse-valuation":
        "read by a dedicated tool (screen_by_finlit_score, get_sector_pulse, get_sector_rotation, get_superinvestors, get_india_economy, get_news_and_filings) or a registry page",
}


# ---------------------------------------------------------------------------------------------------- the reader
LIST_ROWS = 25
TEXT_CHARS = 600
READ_CHARS = 7000           # one read's share; the whole result is capped again by ask/tools.py


def compact(x: Any, rows: int = LIST_ROWS, depth: int = 0) -> Any:
    """A page's answer made small enough to read: long lists cut to `rows` (with how many there were), long texts cut, deep nesting summarised.
    Pure: tested."""
    if depth > 6:
        return "…"
    if isinstance(x, dict):
        return {k: compact(v, rows, depth + 1) for k, v in x.items() if v not in (None, "", [], {}) and not str(k).lower().endswith(("svg", "png", "html"))}
    if isinstance(x, list):
        keep = [compact(v, rows if depth else rows, depth + 1) for v in x[:rows]]
        if len(x) > rows:
            keep.append({"more": len(x) - rows, "note": f"{len(x)} rows in all; the first {rows} shown"})
        return keep
    if isinstance(x, str) and len(x) > TEXT_CHARS:
        return x[:TEXT_CHARS].rstrip() + "…"
    return x


def _today() -> date:
    from .service import IST
    return datetime.now(IST).date()


def fill(template: str, a: Dict[str, Any]) -> str:
    t = _today()
    vals = {"symbol": str(a.get("symbol") or "").upper(), "id": str(a.get("id") or ""), "query": str(a.get("query") or ""),
            "date": str(a.get("date") or ""), "today": t.isoformat(), "verdict": str(a.get("verdict") or ""),
            "from": str(a.get("date") or (t - timedelta(days=3)).isoformat()), "to": ((date.fromisoformat(a["date"]) if a.get("date") else t) + timedelta(days=7)).isoformat()}
    return re.sub(r"\{(\w+)\}", lambda m: vals.get(m.group(1), ""), template)


def link_of(page: Page, a: Dict[str, Any]) -> str:
    if "{symbol}" in page.link and not a.get("symbol"):
        return re.sub(r"/\{symbol\}$", "", page.link) or "/"
    if "{id}" in page.link and not a.get("id"):
        return re.sub(r"/\{id\}$", "", page.link) or "/"
    return fill(page.link, a)


async def _one(gw: Gateway, r: Read, a: Dict[str, Any], title: str) -> Tuple[str, Any]:
    route = fill(r.route, a)
    params = {k: fill(v, a) for k, v in r.params}
    params = {k: v for k, v in params.items() if v != ""}
    try:
        got = await gw.json(route, params or None, subject=f"FinLit's {title} page")
    except ToolError as e:
        return route, {"error": str(e)}
    return route, compact(got, r.rows)


async def read_finlit_page(gw: Gateway, a: Dict[str, Any]) -> Out:
    page = BY_KEY.get(str(a.get("page") or ""))
    if page is None:
        return Out({"error": "No such FinLit page.", "pages": [p.key for p in PAGES]}, source="FinLit's website")
    todo = [r for r in page.reads if not r.needs or a.get(r.needs)]
    left_out = [f"{r.route} needs {r.needs}" for r in page.reads if r.needs and not a.get(r.needs)]
    got = await asyncio.gather(*[_one(gw, r, a, page.title) for r in todo])
    link = link_of(page, a)
    notes = [f"Read as this member sees the page; link it as finlitventures.com{link}."]
    if left_out and not todo:
        notes.append(f"Give {page.reads[0].needs or 'symbol'} to read this page ({page.id_is or 'see the page description'}).")
    elif left_out:
        notes.append("Not read without more: " + "; ".join(left_out) + (f" ({page.id_is})" if page.id_is else "") + ".")
    return Out({"page": page.title, "link": link, "shows": page.shows, "reads": {route: data for route, data in got}}, source=f"FinLit's {page.title} page (finlitventures.com{link})",
               routes=[route for route, _ in got], notes=notes)


# ---------------------------------------------------------------------------------------------------- the page the member is on, and pages for a question
_PATHS = [(re.compile(rx), p) for p in PAGES for rx in p.paths]
_CUES = [(re.compile(p.cues, re.I), p) for p in PAGES if p.cues]


def page_for_path(path: Optional[str]) -> Optional[Tuple[Page, Dict[str, str]]]:
    """The registry page of a website address (location.pathname) and what the address names (symbol, id). Pure: tested."""
    p = (path or "").split("?")[0].split("#")[0]
    for rx, page in _PATHS:
        m = rx.match(p)
        if m:
            args = {k: (v.upper() if k == "symbol" else v) for k, v in m.groupdict().items() if v}
            return page, args
    return None


def pages_for(question: str, limit: int = 3) -> List[Page]:
    """The registry pages whose words appear in the question, most specific first. Pure: tested."""
    q = question or ""
    hits = [(len(m.group(0)), p) for rx, p in _CUES for m in [rx.search(q)] if m]
    hits.sort(key=lambda h: -h[0])
    out: List[Page] = []
    for _, p in hits:
        if p not in out:
            out.append(p)
    return out[:limit]


ON_PAGE = re.compile(r"\b(this|these|that|here|above|below|on (?:the|this) page|this page|the page|is page|ye|yeh|yahan|ismein|isme|is page)\b", re.I)


def page_note(path: Optional[str], question: str) -> Tuple[str, Optional[Tuple[str, Dict[str, str]]]]:
    """The note's lines about FinLit's pages for this question, and the page to read first ((key, args)) when the question is about the page the
    member is on. Pure: tested."""
    lines: List[str] = []
    first = None
    here = page_for_path(path)
    if here:
        page, args = here
        call = ", ".join([f'page="{page.key}"'] + [f'{k}="{v}"' for k, v in args.items()])
        lines.append(f"The member asked from FinLit's {page.title} page ({link_of(page, args)}). If the question is about what that page shows, read it "
                     f"first with read_finlit_page({call}).")
        if ON_PAGE.search(question or "") or len((question or "").split()) <= 6 or page.key == "learn_docs":
            first = (page.key, {**args, "query": (question or "")[:80]} if page.key == "learn_docs" else args)   # task #640: asked from a doc, the doc is read first
    for p in pages_for(question):
        if here and p.key == here[0].key:
            continue
        lines.append(f"FinLit's {p.title} page shows {p.shows.split(':')[0].split(';')[0]}: read it with read_finlit_page(page=\"{p.key}\") before the web.")
    return "\n".join(lines), first


def tool_description() -> str:
    lines = ["Reads any page of the FinLit website as this member sees it (their plan decides what comes back), with its link. Use it before the web "
             "for anything one of these pages shows. Pages (page: what it shows):"]
    for p in PAGES:
        need = []
        if any(r.needs == "symbol" for r in p.reads):
            need.append("symbol")
        if any(r.needs == "id" for r in p.reads):
            need.append(f"id = {p.id_is}" if p.id_is else "id")
        lines.append(f"- {p.key}: {p.shows}" + (f" [optional: {', '.join(need)}]" if need else ""))
    return "\n".join(lines)


SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "page": {"type": "string", "enum": [p.key for p in PAGES], "description": "Which FinLit page."},
        "symbol": {"type": "string", "maxLength": 24, "description": "An NSE symbol, for a page about one company or ETF."},
        "id": {"type": "string", "maxLength": 120, "description": "What the page's description says id is (a sector slug, a scheme code, an index code, an IPO number, a quarter ...)."},
        "query": {"type": "string", "maxLength": 80, "description": "Words to filter the page's list by (a company or fund name, a sector)."},
        "date": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$", "description": "A day (YYYY-MM-DD) for a page by date, for example the results calendar."},
        "verdict": {"type": "string", "enum": ["Strong", "Good", "In line", "Weak", "Poor", "Loss"], "description": "Latest results: only this verdict."},
    },
    "required": ["page"],
    "additionalProperties": False,
}


def tool() -> Any:
    """The read_finlit_page tool (ask/tools.py lists it with FinLit's other page tools)."""
    from ..mcp.tools import Tool
    return Tool("read_finlit_page", "Any FinLit page", tool_description(), {k: v for k, v in SCHEMA["properties"].items()}, read_finlit_page, ["page"])


def label(args: Dict[str, Any]) -> str:
    page = BY_KEY.get(str((args or {}).get("page") or ""))
    return f"Reading FinLit's {page.title} page" if page else "Reading a FinLit page"
