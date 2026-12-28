"""The world markets screen (Global Desk Part 7, docs/WORLD.md, task #588, decisions D57-D60): one cross-asset screen, every tile with its value,
change, source, delay, as-of time and class, and a one-line India angle written by FinLit.

The tiles (TILES), each with a chain of (register id, store symbol, what that source quotes), first choice first (D57):
  * world indices: Yahoo Finance's delayed prices first, then the end-of-day closes the world-markets job already stores (FRED, Twelve Data, EODHD);
  * US index futures (S&P 500, Nasdaq 100, Dow), US and India funds and the Indian ADRs in New York: Yahoo Finance;
  * currencies: Yahoo Finance's delayed rates first, then the Federal Reserve's H.10 and FBIL's reference rate; the ICE dollar index (DXY) and the
    Fed's broad dollar index are two tiles, each named for what it is;
  * rates: the US 2-year and 10-year (Federal Reserve H.15, the US Treasury, FRED), the effective Fed funds rate (New York Fed), India's 10-year
    (CCIL), and the ECB, Bank of England and Bank of Japan rates the world-gauges job stores;
  * commodities: Brent, WTI, natural gas, gold, silver and copper futures (Yahoo Finance) with the official spot prices behind them (EIA, Twelve
    Data, EODHD), and the World Bank Pink Sheet's monthly prices of palm and soybean oil, coal, urea and DAP;
  * crypto: bitcoin and ether from Coinbase (the 24-hour move), Yahoo Finance's daily closes for the week and month;
  * volatility: the US VIX (Yahoo Finance delayed, Cboe's official close behind it);
  * GIFT Nifty (D3): NSE IX's market watch, then its daily settlement (bhavcopy), then FinLit's overnight India proxy when the last trade is more
    than 15 minutes old (D59);
  * FinLit's computed gauges (Part 26) as they are, "Computed by FinLit";
  * emerging markets: India beside sixteen economies, World Bank figures and each country's main index (ported from lab-global-em).
A tile whose figure is missing shows a dash and the reason (FinLit paused the source, no key on the server, the last read failed, the newest close
is older than its limit, nothing stored yet); nothing is guessed. Every India line describes how a market reaches India, never what to do (D58);
tests run finlit.wording.problems over each one.

The job, `world-screen` (refresh-world-screen --max-minutes 2, every 5 minutes; jobs/registry.py): reads what is due (world/screen_feeds.py: NSE IX
and Coinbase every run, Yahoo Finance every 10 minutes in three calls, the NSE IX bhavcopy when a settlement is missing, Cboe and CCIL every 6 hours,
the World Bank weekly), writes the latest prices to world_quotes_live and the finished sessions to world_quotes_daily (migration 207), and clears
the cached answer. Read by GET /api/world/markets (world/screen_api.py). Describes; never advises. Information only, not investment advice.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple
from zoneinfo import ZoneInfo

import httpx

from . import gauges as G
from . import markets as M
from . import screen_feeds as F
from .adapters.http import Http

log = logging.getLogger("finlit.world.screen")

IST = ZoneInfo("Asia/Kolkata")
META = "world.screen"             # macro_meta: when each feed was last asked and why it did not answer
EM_META = "world.em"              # macro_meta: the World Bank figures of the emerging-markets table
DEADLINE_MIN = 2.0
FEED_OF = {"yahoo": "yahoo-chart", "nseix": "nseix-live", "bhavcopy": "nseix-bhavcopy", "cboe": "cboe-vix-csv", "ccil": "ccil-yields",
           "coinbase": "coinbase-ticker", "worldbank": "worldbank-wdi"}
DUE_MIN = {"nseix": 0, "coinbase": 0, "yahoo": 9, "bhavcopy": 55, "cboe": 360, "ccil": 360, "worldbank": 7 * 24 * 60 - 30}
LIVE_MAX_MIN = 30                 # a live price read longer ago than this (the job runs every 5 minutes) is not served; the next source serves
GIFT_STALE_MIN = 15               # GIFT Nifty: a last trade older than this flips the tile to the overnight India proxies (zero-budget report)
HISTORY_D = 45
STALE_OF = {"worldbank-pinksheet": 75, "ccil-yields": 10, "nseix-bhavcopy": 6}   # days; the Pink Sheet is monthly, published early the next month
DISCLAIMER = ("Information only, not investment advice. Each figure names its source, its delay and the time or day it is for; a dash says why a "
              "figure is missing. The India lines describe how a market can reach India; they are not forecasts.")
SHORT = {**M.SHORT, "nseix-live": "NSE IX", "nseix-bhavcopy": "NSE IX (daily settlement)", "cboe-vix-csv": "Cboe", "ccil-yields": "CCIL",
         "coinbase-ticker": "Coinbase", "worldbank-pinksheet": "World Bank (Pink Sheet)", "ecb-policy-rates": "ECB", "boe-bank-rate": "Bank of England",
         "boj-api": "Bank of Japan", "worldbank-wdi": "World Bank", "finlit-overnight-proxy": "FinLit"}
LIVE_DELAY = {"yahoo-chart": "Delayed 15 min", "nseix-live": "Exchange's last trade", "coinbase-ticker": "Live (24-hour move)"}

TABS: Tuple[Tuple[str, str, str], ...] = (
    ("indices", "Indices", "The main stock indices abroad, by region"),
    ("futures", "US futures", "US index futures, traded almost round the clock"),
    ("funds", "Funds and ADRs", "US funds that stand for a market, India's funds and companies in New York"),
    ("fx", "Currencies", "The rupee, the dollar and the major currencies"),
    ("rates", "Rates", "Government bond yields and central bank rates"),
    ("commodities", "Commodities", "Energy, metals, edible oils and fertilisers"),
    ("crypto", "Crypto", "Bitcoin and ether"),
    ("volatility", "Volatility", "How much markets expect, or have seen, prices swing"),
)

Y = "yahoo-chart"
RATES = (("fed-h15", "US Federal Reserve (H.15)"), ("treasury-yield-curve", "US Treasury par yield"), ("fred-csv", "FRED copy"))
H10 = (("fed-h10", "Federal Reserve H.10 (noon rate in New York)"), ("fred-csv", "FRED copy of H.10"))


def _t(key: str, label: str, tab: str, group: str, unit: str, chain: Iterable[Tuple[str, str, str]], india: str, driver: Optional[str] = None,
       unit_of: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    return {"key": key, "label": label, "tab": tab, "group": group, "unit": unit, "chain": tuple(chain), "india": india, "driver": driver,
            "unitOf": unit_of or {}}


def _ix(key: str, label: str, group: str, ysym: str, india: str, driver: Optional[str] = None, eod: Tuple[Tuple[str, str, str], ...] = ()):
    return _t(key, label, "indices", group, "pts", ((Y, key, f"index level ({ysym})"), *eod), india, driver)


FRED_IX = lambda s: (("fred-csv", s, "daily close"),)                         # noqa: E731
KEYED = lambda s: (("twelvedata-free", s, "daily close"), ("eodhd-free", s, "daily close"))   # noqa: E731

# Yahoo Finance symbol and store class of every store symbol the screen reads from Yahoo (US funds and ADRs keep Part 26's symbols and classes).
# The store's class column knows index, fund, commodity, fx, rate, stock and count: an index future is kept as index and a commodity future or a
# crypto price as commodity there, while the tile names the instrument itself (SHOWN_CLASS).
YAHOO: Dict[str, Tuple[str, str]] = {
    "sp500": ("^GSPC", "index"), "nasdaq": ("^IXIC", "index"), "dow": ("^DJI", "index"), "russell2000": ("^RUT", "index"),
    "ftse": ("^FTSE", "index"), "dax": ("^GDAXI", "index"), "cac": ("^FCHI", "index"), "stoxx50": ("^STOXX50E", "index"),
    "nikkei": ("^N225", "index"), "hangseng": ("^HSI", "index"), "shanghai": ("000001.SS", "index"), "kospi": ("^KS11", "index"),
    "taiex": ("^TWII", "index"), "asx200": ("^AXJO", "index"), "sti": ("^STI", "index"),
    "esf": ("ES=F", "index"), "nqf": ("NQ=F", "index"), "ymf": ("YM=F", "index"),
    "spy": ("SPY", "fund"), "qqq": ("QQQ", "fund"), "ewj": ("EWJ", "fund"), "ewt": ("EWT", "fund"), "ewy": ("EWY", "fund"), "fxi": ("FXI", "fund"),
    "eem": ("EEM", "fund"), "xle": ("XLE", "fund"), "soxx": ("SOXX", "fund"), "inda": ("INDA", "fund"), "epi": ("EPI", "fund"), "smin": ("SMIN", "fund"),
    "adr_infy": ("INFY", "stock"), "adr_wit": ("WIT", "stock"), "adr_hdb": ("HDB", "stock"), "adr_ibn": ("IBN", "stock"), "adr_rdy": ("RDY", "stock"),
    "usdinr": ("INR=X", "fx"), "dxy_ice": ("DX-Y.NYB", "fx"), "eurusd": ("EURUSD=X", "fx"), "gbpusd": ("GBPUSD=X", "fx"), "usdjpy": ("JPY=X", "fx"),
    "usdcny": ("CNY=X", "fx"),
    "brent_f": ("BZ=F", "commodity"), "wti_f": ("CL=F", "commodity"), "natgas_f": ("NG=F", "commodity"), "gold_f": ("GC=F", "commodity"),
    "silver_f": ("SI=F", "commodity"), "copper_f": ("HG=F", "commodity"),
    "btc": ("BTC-USD", "commodity"), "eth": ("ETH-USD", "commodity"), "usvix": ("^VIX", "index"),
}
# Emerging markets (ported from lab-global-em, lab/em.py COUNTRIES): ISO3 -> (country, Yahoo symbol of the main index, index name).
EM: Dict[str, Tuple[str, Optional[str], str]] = {
    "IND": ("India", "^NSEI", "Nifty 50"), "CHN": ("China", "000001.SS", "Shanghai Composite"), "BRA": ("Brazil", "^BVSP", "Bovespa"),
    "IDN": ("Indonesia", "^JKSE", "Jakarta Composite"), "MEX": ("Mexico", "^MXX", "IPC"), "ZAF": ("South Africa", "^J203.JO", "All Share"),
    "TUR": ("Türkiye", "XU100.IS", "BIST 100"), "SAU": ("Saudi Arabia", "^TASI.SR", "Tadawul All Share"), "KOR": ("South Korea", "^KS11", "KOSPI"),
    "VNM": ("Vietnam", "^VNINDEX.VN", "VN-Index"), "THA": ("Thailand", "^SET.BK", "SET"), "MYS": ("Malaysia", "^KLSE", "FTSE Bursa KLCI"),
    "PHL": ("Philippines", "PSEI.PS", "PSEi"), "POL": ("Poland", "WIG20.WA", "WIG20"), "CHL": ("Chile", None, "IPSA"),
    "ARG": ("Argentina", "^MERV", "Merval"), "EGY": ("Egypt", "^CASE30", "EGX 30"),
}
for _iso, (_n, _ys, _i) in EM.items():
    if _ys:
        YAHOO.setdefault(f"em_{_iso.lower()}", (_ys, "index"))
EM_INDICATORS: Dict[str, Tuple[str, str, str]] = {   # key -> (World Bank indicator, label, unit)
    "growth": ("NY.GDP.MKTP.KD.ZG", "GDP growth", "%"),
    "inflation": ("FP.CPI.TOTL.ZG", "Inflation (consumer prices)", "%"),
    "currentAccount": ("BN.CAB.XOKA.GD.ZS", "Current account", "% of GDP"),
    "trade": ("NE.TRD.GNFS.ZS", "Trade", "% of GDP"),
    "gdpPerPerson": ("NY.GDP.PCAP.CD", "GDP per person", "US$"),
    "reserves": ("FI.RES.TOTL.MO", "Reserves", "months of imports"),
}
EM_LINE = ("India beside other emerging economies: funds that invest across emerging markets compare growth, inflation, the current account and "
           "reserves when they divide money between countries, so these figures sit behind part of the foreign money that reaches Indian shares.")
COINBASE = {"btc": "BTC-USD", "eth": "ETH-USD"}

TILES: Tuple[Dict[str, Any], ...] = (
    # ---------------------------------------------------------------------------------------------------- indices
    _ix("sp500", "S&P 500", "United States", "^GSPC", "The 500 largest US companies; a large move tends to show in Asian trading the next morning, "
        "the Nifty included, as global funds price Indian shares beside US ones.", "fpi-flows", FRED_IX("sp500")),
    _ix("nasdaq", "Nasdaq Composite", "United States", "^IXIC", "Heavy in the US technology companies that are clients and peers of Indian IT "
        "service firms; often read beside the Nifty IT index.", "it-peers", FRED_IX("nasdaq")),
    _ix("dow", "Dow Jones", "United States", "^DJI", "Thirty large US companies; part of the overnight picture Indian markets open against.",
        "fpi-flows", FRED_IX("dow")),
    _ix("russell2000", "Russell 2000", "United States", "^RUT", "Smaller US companies that earn mostly at home: a read on US domestic demand, "
        "which buys Indian goods and services.", None),
    _t("ftse", "FTSE 100", "indices", "Europe", "pts", ((Y, "ftse", "index level (^FTSE)"), ("twelvedata-free", "ftse", "daily close"),
                                                       ("eodhd-free", "ftse_isf", "iShares Core FTSE 100 UCITS ETF (ISF), a fund that tracks the index"),
                                                       ("eodhd-free", "ftse_vuke", "Vanguard FTSE 100 UCITS ETF (VUKE), a fund that tracks the index")),
       "London-listed miners and oil companies weigh heavily in it, so it moves with metal and energy prices that feed India's import bill.",
       "base-metals", unit_of={"ftse_isf": "GBX", "ftse_vuke": "GBP"}),
    _ix("dax", "DAX", "Europe", "^GDAXI", "Germany's 40 largest companies; Europe is one of the largest markets for Indian exporters.", None, KEYED("dax")),
    _ix("cac", "CAC 40", "Europe", "^FCHI", "France's 40 largest companies; part of the picture of demand in Europe, a large market for Indian "
        "exports.", None, KEYED("cac")),
    _ix("stoxx50", "Euro Stoxx 50", "Europe", "^STOXX50E", "Fifty large companies across the euro area: a read on the euro area economy, which "
        "buys Indian engineering goods, chemicals, clothing and IT services.", None),
    _ix("nikkei", "Nikkei 225", "Asia and Pacific", "^N225", "Japan's market opens before India's, so its morning move is part of the Asian "
        "picture the Nifty opens into.", "fpi-flows", FRED_IX("nikkei")),
    _ix("hangseng", "Hang Seng", "Asia and Pacific", "^HSI", "Chinese and Hong Kong companies listed in Hong Kong; China competes with India for "
        "the money of funds that invest across emerging markets.", "fpi-flows", KEYED("hangseng")),
    _ix("shanghai", "Shanghai Composite", "Asia and Pacific", "000001.SS", "Mainland China's market; China's demand sets world prices of the steel "
        "and metals that Indian producers make and that Indian builders and makers use.", "china-steel", KEYED("shanghai")),
    _ix("kospi", "KOSPI", "Asia and Pacific", "^KS11", "Korea's market, heavy in chipmakers; it moves with the world electronics cycle that "
        "India's electronics makers are part of.", "ai-capex"),
    _ix("taiex", "Taiwan Weighted", "Asia and Pacific", "^TWII", "Taiwan's market, led by chip foundries: a read on world spending on chips and AI "
        "data centres.", "ai-capex"),
    _ix("asx200", "ASX 200", "Asia and Pacific", "^AXJO", "Australia's market, heavy in miners of the iron ore and coal that Indian steel and "
        "power companies import.", "base-metals"),
    _ix("sti", "Straits Times", "Asia and Pacific", "^STI", "Singapore's market; Singapore is a regional hub for money that moves into Indian "
        "shares and bonds.", "fpi-flows"),
    # ---------------------------------------------------------------------------------------------------- US futures
    _t("esf", "S&P 500 futures", "futures", "US index futures", "pts", ((Y, "esf", "E-mini S&P 500 futures, front month (CME)"),),
       "Traded almost round the clock, so they show how US shares are moving during India's own trading hours.", "fpi-flows"),
    _t("nqf", "Nasdaq 100 futures", "futures", "US index futures", "pts", ((Y, "nqf", "E-mini Nasdaq 100 futures, front month (CME)"),),
       "A live read on US technology shares, which Indian IT companies are often compared with.", "it-peers"),
    _t("ymf", "Dow futures", "futures", "US index futures", "pts", ((Y, "ymf", "E-mini Dow futures, front month (CBOT)"),),
       "Traded almost round the clock; part of the picture of US markets while India trades.", "fpi-flows"),
    # ---------------------------------------------------------------------------------------------------- funds and ADRs
    _t("inda", "India fund (INDA)", "funds", "India in New York", "US$", ((Y, "inda", "iShares MSCI India ETF"),),
       "Indian shares as US investors trade them, in dollars, while India's market is shut; an input of FinLit's overnight India signal.", "fpi-flows"),
    _t("epi", "India earnings fund (EPI)", "funds", "India in New York", "US$", ((Y, "epi", "WisdomTree India Earnings Fund"),),
       "Indian companies weighted by their earnings, traded in New York after India's close.", "fpi-flows"),
    _t("smin", "India small-cap fund (SMIN)", "funds", "India in New York", "US$", ((Y, "smin", "iShares MSCI India Small-Cap ETF"),),
       "Smaller Indian companies traded in New York in dollars.", "fpi-flows"),
    _t("adr_infy", "Infosys ADR", "funds", "Indian ADRs", "US$", ((Y, "adr_infy", "Infosys American depositary share (NYSE: INFY), one share each"),),
       "Infosys shares trading in New York while NSE is shut; FinLit's ADR premium compares the two prices in rupees.", "it-peers"),
    _t("adr_wit", "Wipro ADR", "funds", "Indian ADRs", "US$", ((Y, "adr_wit", "Wipro American depositary share (NYSE: WIT), one share each"),),
       "Wipro shares trading in New York while NSE is shut.", "it-peers"),
    _t("adr_hdb", "HDFC Bank ADR", "funds", "Indian ADRs", "US$", ((Y, "adr_hdb", "HDFC Bank American depositary share (NYSE: HDB), three shares each"),),
       "HDFC Bank, the largest Nifty 50 weight, as US investors trade it; each ADR stands for three Indian shares.", "fpi-flows"),
    _t("adr_ibn", "ICICI Bank ADR", "funds", "Indian ADRs", "US$", ((Y, "adr_ibn", "ICICI Bank American depositary share (NYSE: IBN), two shares each"),),
       "ICICI Bank as US investors trade it; each ADR stands for two Indian shares.", "fpi-flows"),
    _t("adr_rdy", "Dr. Reddy's ADR", "funds", "Indian ADRs", "US$", ((Y, "adr_rdy", "Dr. Reddy's American depositary share (NYSE: RDY), one share each"),),
       "An Indian drug maker that sells generics in the US, as US investors price it.", "usfda"),
    _t("spy", "S&P 500 fund (SPY)", "funds", "US funds that stand for a market", "US$", ((Y, "spy", "SPDR S&P 500 ETF Trust"),),
       "Tracks the S&P 500 in New York trading hours; its moves are the US market's moves, in dollars.", "fpi-flows"),
    _t("qqq", "Nasdaq 100 fund (QQQ)", "funds", "US funds that stand for a market", "US$", ((Y, "qqq", "Invesco QQQ Trust"),),
       "The US technology companies that are clients and peers of Indian IT service firms.", "it-peers"),
    _t("eem", "Emerging markets fund (EEM)", "funds", "US funds that stand for a market", "US$", ((Y, "eem", "iShares MSCI Emerging Markets ETF"),),
       "Holds companies across emerging markets, India included; money moving in or out of such funds reaches Indian shares through India's weight.",
       "fpi-flows"),
    _t("ewj", "Japan fund (EWJ)", "funds", "US funds that stand for a market", "US$", ((Y, "ewj", "iShares MSCI Japan ETF"),),
       "Japanese shares in dollars; part of how global funds divide money across Asia.", "fpi-flows"),
    _t("ewt", "Taiwan fund (EWT)", "funds", "US funds that stand for a market", "US$", ((Y, "ewt", "iShares MSCI Taiwan ETF"),),
       "Taiwanese shares in dollars, led by chipmakers: a read on the chip cycle.", "ai-capex"),
    _t("ewy", "Korea fund (EWY)", "funds", "US funds that stand for a market", "US$", ((Y, "ewy", "iShares MSCI South Korea ETF"),),
       "Korean shares in dollars; Korea competes with India for the money of emerging-market funds.", "fpi-flows"),
    _t("fxi", "China large-cap fund (FXI)", "funds", "US funds that stand for a market", "US$", ((Y, "fxi", "iShares China Large-Cap ETF"),),
       "Large Chinese companies in dollars; China and India often compete for the same emerging-market money.", "fpi-flows"),
    _t("xle", "US energy fund (XLE)", "funds", "US funds that stand for a market", "US$", ((Y, "xle", "Energy Select Sector SPDR Fund"),),
       "US oil and gas companies; they move with crude oil, India's largest import.", "crude-oil"),
    _t("soxx", "Semiconductor fund (SOXX)", "funds", "US funds that stand for a market", "US$", ((Y, "soxx", "iShares Semiconductor ETF"),),
       "US-listed chip companies: a read on world spending on chips and AI data centres, which reaches Indian IT and electronics firms.", "ai-capex"),
    # ---------------------------------------------------------------------------------------------------- currencies
    _t("usdinr", "Rupee per US dollar", "fx", "The rupee", "₹", ((Y, "usdinr", "USD/INR, delayed"), ("fbil-ref-rate", "usdinr", "FBIL reference rate, 13:30 IST"),
                                                              ("fred-csv", "usdinr", "FRED copy of the Federal Reserve's noon rate")),
       "A weaker rupee raises the rupee cost of oil and other imports and lifts the rupee value of export earnings.", "rupee"),
    _t("dxy_ice", "US dollar index (ICE, DXY)", "fx", "The dollar", "index", ((Y, "dxy_ice", "ICE US Dollar Index futures-linked index (DXY): six major currencies"),),
       "The dollar against six major currencies; a firmer dollar has often come with foreign money leaving emerging markets, India included.",
       "broad-dollar"),
    _t("dxy", "Fed broad dollar index (H.10)", "fx", "The dollar", "index", (("fed-h10", "dxy", "Federal Reserve broad dollar index (H.10), Jan 2006 = 100"),
                                                                       ("fred-csv", "dxy", "FRED copy of the Fed's broad dollar index")),
       "The dollar against the currencies of all major US trade partners, India's rupee among them; FinLit's dollar gauge reads it.", "broad-dollar"),
    _t("eurusd", "Euro (US$ per €)", "fx", "Major currencies", "US$", ((Y, "eurusd", "EUR/USD, delayed"), *[(s, "eurusd", n) for s, n in H10]),
       "Indian exporters to Europe earn in euros; their rupee value moves with the euro against the dollar and the rupee.", "rupee"),
    _t("gbpusd", "Pound (US$ per £)", "fx", "Major currencies", "US$", ((Y, "gbpusd", "GBP/USD, delayed"),),
       "The UK is a large market for Indian IT services, medicines and clothing, billed partly in pounds.", "rupee"),
    _t("usdjpy", "Yen per US dollar", "fx", "Major currencies", "¥", ((Y, "usdjpy", "USD/JPY, delayed"), *[(s, "usdjpy", n) for s, n in H10]),
       "Low yen interest rates have funded borrowing that flows into higher-yielding markets, so sharp yen moves can ripple through emerging markets.",
       "fpi-flows"),
    _t("usdcny", "Yuan per US dollar", "fx", "Major currencies", "¥", ((Y, "usdcny", "USD/CNY, delayed"), *[(s, "usdcny", n) for s, n in H10]),
       "A weaker yuan makes Chinese goods cheaper against Indian ones, at home and in export markets.", "china-steel"),
    # ---------------------------------------------------------------------------------------------------- rates
    _t("us2y", "US 2-year yield", "rates", "United States", "%", [(s, "us2y", n) for s, n in RATES],
       "Moves with what markets expect from the Federal Reserve; the gap with Indian rates is one thing foreign bond investors compare.", "us-fed"),
    _t("us10y", "US 10-year yield", "rates", "United States", "%", [(s, "us10y", n) for s, n in RATES],
       "Higher US 10-year yields have tended to draw foreign money out of Indian bonds and shares, and to weigh on the rupee.", "us-yields"),
    _t("fedfunds", "Fed funds rate (effective)", "rates", "United States", "%",
       (("nyfed-effr", "fedfunds", "New York Fed, effective rate"), ("fed-h15", "fedfunds", "Federal Reserve (H.15)"), ("fred-csv", "fedfunds", "FRED copy")),
       "The overnight rate the Federal Reserve steers; the RBI's own rate decisions are often read against it.", "us-fed"),
    _t("in10y", "India 10-year yield", "rates", "India", "%", (("ccil-yields", "in10y", "central government bond of the 9 to 10 year bucket (CCIL)"),),
       "India's benchmark government bond yield; it sets the base for loan and bond rates across the economy.", "rbi-policy"),
    _t("ecb_dfr", "ECB deposit rate", "rates", "Central banks abroad", "%", (("ecb-policy-rates", "ecb_dfr", "deposit facility rate"),),
       "With the Bank of England and Bank of Japan rates, it sets how far US rates lead in FinLit's dollar gauge.", "broad-dollar"),
    _t("boe_bank_rate", "Bank of England Bank Rate", "rates", "Central banks abroad", "%", (("boe-bank-rate", "boe_bank_rate", "Bank Rate"),),
       "The UK's policy rate; one of the three rates in FinLit's dollar gauge.", "broad-dollar"),
    _t("boj_call", "Bank of Japan overnight rate", "rates", "Central banks abroad", "%",
       (("boj-api", "boj_call", "uncollateralised overnight call rate, daily average"),),
       "Japan's low rates have funded borrowing that flows into other markets; one of the three rates in FinLit's dollar gauge.", "broad-dollar"),
    # ---------------------------------------------------------------------------------------------------- commodities
    _t("brent", "Brent crude", "commodities", "Energy", "US$/bbl", ((Y, "brent_f", "ICE Brent futures, front month"), ("eia-spot-hist", "brent", "EIA spot price"),
                                                                  ("fred-csv", "brent", "FRED copy of the EIA spot price")),
       "India imports most of its crude oil, so a higher Brent price raises the import bill and the costs of fuel retailers, paint, tyre and "
       "airline companies.", "crude-oil"),
    _t("wti", "WTI crude", "commodities", "Energy", "US$/bbl", ((Y, "wti_f", "NYMEX WTI futures, front month"), ("eia-spot-hist", "wti", "EIA spot price"),
                                                              ("fred-csv", "wti", "FRED copy of the EIA spot price")),
       "US crude; it moves with Brent and prices the US crude that Indian refiners import.", "crude-oil"),
    _t("natgas", "Natural gas (Henry Hub)", "commodities", "Energy", "US$/mmBtu", ((Y, "natgas_f", "NYMEX Henry Hub futures, front month"),),
       "Part of India's LNG is priced off world gas prices, which reach city gas, fertiliser and power companies.", "gas-lng"),
    _t("gold", "Gold", "commodities", "Metals", "US$/oz", ((Y, "gold_f", "COMEX gold futures, front month"), ("twelvedata-free", "gold", "spot price, daily close"),
                                                         ("eodhd-free", "gold", "spot price, daily close")),
       "India is one of the world's largest gold buyers; the price reaches jewellers, gold-loan companies and the import bill.", "gold"),
    _t("silver", "Silver", "commodities", "Metals", "US$/oz", ((Y, "silver_f", "COMEX silver futures, front month"),),
       "Bought as jewellery and coins in India and used in solar panels and electronics.", None),
    _t("copper", "Copper", "commodities", "Metals", "US$/lb", ((Y, "copper_f", "COMEX copper futures, front month"),),
       "A read on world industrial demand; it sets input costs for Indian cable, wire and electrical makers and the selling price of copper producers.",
       "base-metals"),
    _t("palm_oil", "Palm oil", "commodities", "Monthly prices (World Bank)", "US$/mt", (("worldbank-pinksheet", "pk_palm_oil", "monthly average (Pink Sheet)"),),
       "India is the largest importer of palm oil; its price reaches edible oil and packaged food companies and food inflation.", "palm-oil"),
    _t("soybean_oil", "Soybean oil", "commodities", "Monthly prices (World Bank)", "US$/mt",
       (("worldbank-pinksheet", "pk_soybean_oil", "monthly average (Pink Sheet)"),),
       "Another edible oil India imports in large amounts, priced beside palm oil.", "palm-oil"),
    _t("coal", "Coal (Australia)", "commodities", "Monthly prices (World Bank)", "US$/mt", (("worldbank-pinksheet", "pk_coal_au", "monthly average (Pink Sheet)"),),
       "Indian steel mills and some power plants import coal; its price reaches their fuel and input costs.", None),
    _t("urea", "Urea", "commodities", "Monthly prices (World Bank)", "US$/mt", (("worldbank-pinksheet", "pk_urea", "monthly average (Pink Sheet)"),),
       "India imports urea for its farms; the government's fertiliser subsidy pays most of the gap between cost and the price farmers pay.", None),
    _t("dap", "DAP fertiliser", "commodities", "Monthly prices (World Bank)", "US$/mt", (("worldbank-pinksheet", "pk_dap", "monthly average (Pink Sheet)"),),
       "India imports much of its DAP; its price reaches fertiliser makers' costs and the subsidy bill.", None),
    # ---------------------------------------------------------------------------------------------------- crypto
    _t("btc", "Bitcoin", "crypto", "Crypto", "US$", (("coinbase-ticker", "btc", "BTC-USD on Coinbase Exchange"), (Y, "btc", "BTC-USD, daily close (UTC)")),
       "Trades round the clock; its moves are often read as a gauge of appetite for risk across world markets.", None),
    _t("eth", "Ether", "crypto", "Crypto", "US$", (("coinbase-ticker", "eth", "ETH-USD on Coinbase Exchange"), (Y, "eth", "ETH-USD, daily close (UTC)")),
       "Trades round the clock; Indian crypto exchanges price it off the world dollar price at the rupee rate.", "rupee"),
    # ---------------------------------------------------------------------------------------------------- volatility
    _t("usvix", "US VIX", "volatility", "Volatility", "index", ((Y, "usvix", "Cboe Volatility Index (^VIX), delayed"), ("cboe-vix-csv", "usvix", "official daily close")),
       "The expected 30-day swing in the S&P 500 from its option prices; India VIX has often risen when it jumps.", "geopolitical-shock"),
)
BY_KEY = {t["key"]: t for t in TILES}
GIFT = _t("giftnifty", "GIFT Nifty", "india", "India before the open", "pts",
          (("nseix-live", "giftnifty", "Nifty 50 futures at NSE IX, nearest month"), ("nseix-bhavcopy", "giftnifty", "Nifty 50 futures at NSE IX, daily settlement")),
          "Nifty 50 futures traded in GIFT City in two sessions around NSE's hours; before 09:15 IST their price is a market-implied level for the "
          "Nifty, not a forecast of its open.", "fpi-flows")
PROXIES = ("inda", "epi", "smin", "adr_hdb", "adr_ibn", "adr_infy", "adr_wit", "adr_rdy")
INDIA_GAUGES = ("overnight_india", "adr_premium")


FUTURES = {"esf", "nqf", "ymf", "giftnifty", "brent_f", "wti_f", "natgas_f", "gold_f", "silver_f", "copper_f"}
TAB_CLASS = {"indices": "index", "futures": "future", "fx": "currency", "rates": "rate", "commodities": "commodity", "crypto": "crypto",
             "volatility": "volatility index", "india": "future", "em": "index"}


def shown_class(t: Dict[str, Any], sym: Optional[str]) -> str:
    """What the tile's figure is, as the screen prints it: index, future, fund, ADR, currency, rate, commodity, crypto or volatility index."""
    if sym in FUTURES:
        return "future"
    if sym and sym.startswith("adr_"):
        return "ADR"
    if t["tab"] == "funds":
        return "fund"
    if t["tab"] == "indices" and sym and sym.startswith("ftse_"):
        return "fund"
    return TAB_CLASS.get(t["tab"], "index")


def all_tiles() -> Tuple[Dict[str, Any], ...]:
    return (*TILES, GIFT)


def symbols_of(sid: str) -> List[str]:
    """The store symbols the screen reads from one source."""
    return sorted({sym for t in all_tiles() for s, sym, _n in t["chain"] if s == sid})


# ------------------------------------------------------------------------------------------------------------------ the job
_LIVE = """
INSERT INTO world_quotes_live (symbol, source, price, prev, prev_date, at, state, extra, fetched_at) VALUES ($1, $2, $3, $4, $5, $6, $7, $8::jsonb, $9)
ON CONFLICT (symbol, source) DO UPDATE SET price = EXCLUDED.price, prev = EXCLUDED.prev, prev_date = EXCLUDED.prev_date, at = EXCLUDED.at,
    state = EXCLUDED.state, extra = EXCLUDED.extra, fetched_at = EXCLUDED.fetched_at
"""


def _due(meta: Dict[str, Any], feed: str, now: datetime) -> bool:
    try:
        return now - datetime.fromisoformat(meta["fetched"][feed]) >= timedelta(minutes=DUE_MIN[feed])
    except (KeyError, TypeError, ValueError):
        return True


def _daily_rows(sym: str, sid: str, cls: str, pts: Mapping[date, float], since: date) -> List[Tuple]:
    out, prev = [], None
    for d in sorted(pts):
        if d >= since:
            out.append((sym, d, float(pts[d]), prev, sid, cls))
        prev = float(pts[d])
    return out


def _live_row(sym: str, sid: str, q: F.Quote, now: datetime) -> Tuple:
    return (sym, sid, q.price, q.prev, q.prev_date, q.at, q.state, json.dumps(q.extra, default=str), now)


async def _enabled(conn) -> Dict[str, bool]:
    try:
        return {r["id"]: r["enabled"] for r in await conn.fetch("SELECT id, enabled FROM world_sources")}
    except Exception:   # the register table is a convenience here: every source counts as on
        return {}


async def _health(conn, sid: str, now: datetime, newest: Optional[datetime], n: int, why: Optional[str]) -> None:
    """The source's health on its register row (Console > World sources), as the resolver and the world-gauges job record it."""
    try:
        if n and newest is not None:
            await conn.execute("UPDATE world_sources SET last_success_at = $2, last_attempt_at = $2, newest_item_at = $3, items_last = $4, fail_count = 0, "
                               "retry_at = NULL WHERE id = $1", sid, now, newest, n)
        elif why:
            await conn.execute("UPDATE world_sources SET last_error_at = $2, last_attempt_at = $2, last_error = $3, fail_count = fail_count + 1 WHERE id = $1",
                               sid, now, why[:300])
    except Exception:    # the register's health is a convenience for the Console
        log.warning("world screen: the health of %s was not recorded", sid, exc_info=True)


async def refresh(store, client: Optional[httpx.AsyncClient] = None, now: Optional[datetime] = None, max_minutes: float = DEADLINE_MIN,
                  gap_s: float = 1.0) -> Dict[str, Any]:
    """The world-screen job. ok: every feed asked answered; partial: a feed did not answer or a source is paused (each reason kept, what is
    stored stays and keeps showing); failed: nothing could be read and nothing is stored."""
    from ..macro import get_meta, set_meta
    t0 = time.monotonic()
    now = now or datetime.now(timezone.utc)
    today = now.date()
    async with store.pool.acquire() as conn:
        meta = (await get_meta(conn, META)) or {}
        on = await _enabled(conn)
        held_gift = {r["date"] for r in await conn.fetch(
            "SELECT date FROM world_quotes_daily WHERE symbol = 'giftnifty' AND source = 'nseix-bhavcopy' AND date >= $1", today - timedelta(days=10))}
    meta.setdefault("fetched", {})
    whys: Dict[str, str] = {}
    due = [f for f in DUE_MIN if _due(meta, f, now)]
    for f in list(due):
        if on.get(FEED_OF[f]) is False:
            due.remove(f)
            whys[f] = M.paused(FEED_OF[f])
    if "bhavcopy" in due:           # a settlement is asked only when a recent trading day is missing from the store
        wd = [today - timedelta(days=i) for i in range(1, 4) if (today - timedelta(days=i)).weekday() < 5]
        if wd and wd[0] in held_gift:
            due.remove("bhavcopy")
    own = client is None
    client = client or httpx.AsyncClient(timeout=httpx.Timeout(15.0), follow_redirects=True, headers={"User-Agent": F.UA})
    http = Http(client=client, redis=getattr(store, "redis", None), gap_s=gap_s, per_run=20)
    tasks: Dict[str, Any] = {}
    if "yahoo" in due:
        tasks["yahoo"] = F.yahoo(http, [y for y, _c in YAHOO.values()], now)
    if "nseix" in due:
        tasks["nseix"] = F.gift(http, now)
    if "bhavcopy" in due:
        tasks["bhavcopy"] = F.gift_settlement(http, held_gift)
    if "cboe" in due:
        tasks["cboe"] = F.cboe_vix(http)
    if "ccil" in due:
        tasks["ccil"] = F.ccil_10y(http)
    if "coinbase" in due:
        tasks["coinbase"] = F.coinbase(http, COINBASE.values(), now)
    if "worldbank" in due:
        tasks["worldbank"] = F.world_bank(http, EM.keys(), {k: v[0] for k, v in EM_INDICATORS.items()})
    got: Dict[str, Any] = {}
    try:
        if tasks:
            done = await asyncio.wait_for(asyncio.gather(*tasks.values(), return_exceptions=True), timeout=max_minutes * 60)
            got = dict(zip(tasks, done))
    except asyncio.TimeoutError:
        whys["deadline"] = f"the reads stopped at their deadline ({max_minutes:g} minutes); what came is kept and the rest is asked next run"
    finally:
        if own:
            await client.aclose()

    live: List[Tuple] = []
    daily: List[Tuple] = []
    since = today - timedelta(days=HISTORY_D)
    em_meta: Optional[Dict[str, Any]] = None
    stored: Dict[str, int] = {}
    newest: Dict[str, datetime] = {}      # feed -> the time of its newest figure, for the register's health
    for f, r in got.items():
        why: Optional[str] = None
        if isinstance(r, BaseException):
            whys[f] = f"{type(r).__name__}: {r}"[:300]
            continue
        if f == "yahoo":
            quotes, why = r
            for sym, (ysym, cls) in YAHOO.items():
                q = quotes.get(ysym)
                if q:
                    live.append(_live_row(sym, Y, q, now))
                    daily += _daily_rows(sym, Y, cls, q.closes, since)
                    newest[f] = max(newest.get(f, q.at), q.at)
            stored[f] = len(quotes)
        elif f == "nseix":
            q, why = r
            if q:
                live.append(_live_row("giftnifty", "nseix-live", q, now))
                stored[f], newest[f] = 1, q.at
        elif f == "bhavcopy":
            days, why = r
            for d, q in days:
                daily += _daily_rows("giftnifty", "nseix-bhavcopy", "index", {d: q.price}, since)
                newest[f] = max(newest.get(f, q.at), q.at)
            stored[f] = len(days)
        elif f in ("cboe", "ccil"):
            if f == "cboe":
                pts, why = r
            else:
                row, why = r
                pts = {row[0]: row[1]} if row else {}
            sym, sid, cls = ("usvix", "cboe-vix-csv", "index") if f == "cboe" else ("in10y", "ccil-yields", "rate")
            daily += _daily_rows(sym, sid, cls, pts, since)
            stored[f] = len(pts)
            if pts:
                d = max(pts)
                newest[f] = datetime(d.year, d.month, d.day, tzinfo=timezone.utc)
        elif f == "coinbase":
            quotes, why = r
            for sym, pair in COINBASE.items():
                if pair in quotes:
                    live.append(_live_row(sym, "coinbase-ticker", quotes[pair], now))
                    newest[f] = now
            stored[f] = len(quotes)
        elif f == "worldbank":
            countries, failed = r
            why = ("World Bank: no answer for " + ", ".join(failed)) if failed else None
            if countries:
                em_meta = {"countries": countries, "at": now.isoformat(timespec="minutes")}
                stored[f], newest[f] = len(countries), now
        if why:
            whys[f] = why
    # Each feed asked is not asked again until it is due; one that gave nothing is asked again within half an hour (sooner when it is due sooner).
    for f in got:
        if stored.get(f) or f not in whys:
            meta["fetched"][f] = now.isoformat(timespec="seconds")
        else:
            back = max(0, DUE_MIN[f] - 30)
            meta["fetched"][f] = (now - timedelta(minutes=back)).isoformat(timespec="seconds")
    kept = {f: w for f, w in (meta.get("why") or {}).items() if f in DUE_MIN and f not in tasks and f not in whys and on.get(FEED_OF[f]) is not False}
    async with store.pool.acquire() as conn:
        if live:
            await conn.executemany(_LIVE, live)
        if daily:
            await conn.executemany(M._UPSERT, daily)
        if em_meta:
            await set_meta(conn, EM_META, em_meta)
        for f in got:
            await _health(conn, FEED_OF[f], now, newest.get(f), stored.get(f) or 0, whys.get(f))
        meta["why"] = {**kept, **whys}
        meta["ran"] = now.isoformat(timespec="seconds")
        await set_meta(conn, META, meta)
    try:
        from .screen_api import forget
        await forget(store)
    except Exception:   # the cache is a convenience: it expires by itself within minutes
        log.warning("world screen: the cache could not be cleared", exc_info=True)
    out = {"asked": list(tasks), "stored": stored, "live": len(live), "daily": len(daily), "why": whys,
           "seconds": round(time.monotonic() - t0, 1)}
    if tasks and not live and not daily and not em_meta:
        out["status"] = "failed"
        out["error"] = "nothing could be read: " + ("; ".join(whys.values()) or "no answer")
    else:
        out["status"] = "partial" if whys else "ok"
    return out


# ------------------------------------------------------------------------------------------------------------------ reading
Pts = List[Tuple[date, float]]


def _on_or_before(points: Pts, day: date) -> Optional[Tuple[date, float]]:
    best = None
    for d, v in points:
        if d <= day:
            best = (d, v)
        else:
            break
    return best


def change(last: Optional[float], ref: Optional[float], unit: str) -> Optional[float]:
    """A move: percentage points for a yield or rate, per cent for everything else; None without both figures."""
    if last is None or ref is None or not ref:
        return None
    return round(last - ref, 3) if unit == "%" else round((last / ref - 1) * 100, 2)


def moves(points: Pts, last_d: date, last: float, unit: str) -> Dict[str, Any]:
    """The 1-week and 1-month moves of `last` (on `last_d`) against the closes on or before 7 and 30 days earlier, and the month's line."""
    w = _on_or_before(points, last_d - timedelta(days=7))
    m = _on_or_before(points, last_d - timedelta(days=30))
    line = [(d.isoformat(), round(v, 6)) for d, v in points if last_d - timedelta(days=31) <= d < last_d] + [(last_d.isoformat(), round(last, 6))]
    return {"w1": change(last, w[1] if w else None, unit), "m1": change(last, m[1] if m else None, unit), "line": line if len(line) >= 2 else []}


def _stale_days(sid: str, reg_row: Mapping[str, Any]) -> int:
    return STALE_OF.get(sid) or M.STALE_OF.get(sid) or M.STALE_D.get(reg_row.get("delay") or "", M.STALE_DEFAULT_D)


def _head(t: Dict[str, Any]) -> Dict[str, Any]:
    return {"key": t["key"], "label": t["label"], "tab": t["tab"], "group": t["group"], "unit": t["unit"], "india": t["india"],
            "driver": t["driver"], "driverUrl": f"/world/drivers/{t['driver']}" if t["driver"] else None}


def serve(t: Dict[str, Any], live: Mapping[Tuple[str, str], Mapping[str, Any]], daily: Mapping[str, Mapping[str, Pts]], reg: Mapping[str, Mapping[str, Any]],
          now: datetime, why_of: Mapping[str, str], env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
    """One tile: the first source of its chain that FinLit has not paused and that has a fresh live price or a recent enough daily close; its
    value, the change from the close before, the 1-week and 1-month moves, the source, delay, as-of time or day and class; or a dash and the reason.
    A blank tile whose sources all fail still carries the newest figure FinLit holds that is too old to show as current (`last`: the value, its day,
    its source and its age in days), which the page prints greyed beside the reason; it is never used as the tile's value."""
    env = os.environ if env is None else env
    out = _head(t)
    reasons: List[str] = []
    last_held: Optional[Dict[str, Any]] = None
    for sid, sym, note in t["chain"]:
        r = reg.get(sid)
        if not r or r.get("status") == "retired":
            continue
        if not r.get("enabled", True):
            reasons.append(M.paused(r.get("name") or sid))
            continue
        pts = list(daily.get(sym, {}).get(sid, []))
        lv = live.get((sym, sid))
        unit = t["unitOf"].get(sym, t["unit"])
        short = SHORT.get(sid, r.get("name") or sid)
        base = {"source": short, "sourceId": sid, "sourceName": r.get("name"), "sourceUrl": r.get("homepage"), "attribution": r.get("attribution"),
                "instrument": note, "unit": unit, "why": None, "class": shown_class(t, sym)}
        if lv is not None and now - lv["fetched_at"] <= timedelta(minutes=LIVE_MAX_MIN):
            at: datetime = lv["at"]
            day = at.astimezone(ZoneInfo((lv.get("extra") or {}).get("tz") or "UTC")).date()
            prev = lv["prev"]
            hist = [p for p in pts if p[0] < day]
            if prev is None and hist:
                prev = hist[-1][1]
            if not hist:                # the history of the tile's next source with stored closes (named), for the week and month
                for s2, sym2, _n2 in t["chain"]:
                    h2 = [p for p in daily.get(sym2, {}).get(s2, []) if p[0] < day]
                    if h2 and s2 != sid:
                        hist = h2
                        out["historySource"] = SHORT.get(s2, s2)
                        break
            out.update(base, value=lv["price"], prev=prev, d1=change(lv["price"], prev, unit), asOf=at.isoformat(timespec="minutes"),
                       asOfKind="time", state=lv["state"], delay=LIVE_DELAY.get(sid) or M.DELAY.get(r.get("delay") or "", "Delayed"),
                       extra=lv.get("extra") or {}, **moves(hist, day, lv["price"], unit))
            if sid == "coinbase-ticker":
                out["d1Label"] = "24 h"
            return out
        if pts:
            last_d, last = pts[-1]
            limit = _stale_days(sid, r)
            if (now.date() - last_d).days > limit:
                reasons.append(M.stale(short, last_d, limit))
                if last_held is None or last_d > date.fromisoformat(last_held["asOf"]):
                    last_held = {"value": last, "asOf": last_d.isoformat(), "source": short, "unit": unit, "ageDays": (now.date() - last_d).days}
                continue
            prev = pts[-2][1] if len(pts) > 1 else None
            monthly = r.get("delay") == "monthly"
            out.update(base, value=last, prev=prev, d1=change(last, prev, unit), asOf=last_d.isoformat(), asOfKind="month" if monthly else "day",
                       state="closed", delay=M.DELAY_OF.get(sid) or M.DELAY.get(r.get("delay") or "", "End of day"), extra={},
                       **moves(pts[:-1], last_d, last, unit))
            if monthly:          # a monthly average: its change is from the month before and from the same month a year before
                y = _on_or_before(pts, last_d - timedelta(days=365))
                out.update(d1Label="1 month", w1=None, m1=None, y1=change(last, y[1] if y else None, unit),
                           line=[(d.isoformat(), round(v, 6)) for d, v in pts[-13:]] if len(pts) >= 2 else [])
            return out
        if why_of.get(sid):
            reasons.append(f"{short}: {why_of[sid]}")
        elif r.get("key_env") and not (env.get(r["key_env"]) or "").strip():
            reasons.append(M.no_key([short]))
    out.update(value=None, prev=None, d1=None, w1=None, m1=None, line=[], source=None, sourceId=None, delay=None, asOf=None, state=None,
               instrument=t["chain"][0][2] if t["chain"] else None, **{"class": shown_class(t, t["chain"][0][1] if t["chain"] else None)},
               why=reasons[0] if reasons else no_data(t), last=last_held)
    return out


JOB_OF = {**{s: "the world-markets job reads it every hour" for s in ("fred-csv", "fed-h15", "fed-h10", "treasury-yield-curve", "nyfed-effr",
                                                                    "eia-spot-hist", "fbil-ref-rate", "twelvedata-free", "eodhd-free")},
          **{s: "the world-gauges job reads it" for s in ("ecb-policy-rates", "boe-bank-rate", "boj-api", "worldbank-pinksheet")}}


def no_data(t: Dict[str, Any]) -> str:
    """Why a tile with nothing stored is blank, naming the job that fills its first source."""
    first = t["chain"][0][0] if t["chain"] else ""
    return "No figure stored yet; " + JOB_OF.get(first, "the world-screen job reads it every few minutes") + "."



async def load_live(conn, symbols: Iterable[str]) -> Dict[Tuple[str, str], Dict[str, Any]]:
    rows = await conn.fetch("SELECT symbol, source, price, prev, prev_date, at, state, extra, fetched_at FROM world_quotes_live WHERE symbol = ANY($1::text[])",
                            list(symbols))
    out = {}
    for r in rows:
        d = dict(r)
        d["extra"] = d["extra"] if isinstance(d["extra"], dict) else json.loads(d["extra"] or "{}")
        out[(r["symbol"], r["source"])] = d
    return out


def nifty_session(now: datetime) -> date:
    """The last completed NSE session: the only Nifty 50 close GIFT Nifty is compared with (task #660, W4: on the evening of 28 Dec 2026 the gap was
    still worked out from the close of 24 Dec, because any close up to five days old was taken)."""
    from ..jobs.schedule import expected_session
    from ..sector_job import trading_day_on_or_before
    return trading_day_on_or_before(expected_session(now))




def gift_block(g: Dict[str, Any], proxies: List[Dict[str, Any]], gauge: Optional[Dict[str, Any]], nifty: Optional[Tuple[date, float]],
               now: datetime, session: Optional[date] = None) -> Dict[str, Any]:
    """GIFT Nifty with the stale rule (D59): a last trade more than GIFT_STALE_MIN old (or only a settlement) shows the overnight India proxies
    beside it, the gauge and each instrument's move; the gap is worked out against the Nifty 50's close of the last
    completed session only (`session`, by default nifty_session), and never from a GIFT settlement older than that close (else the reason, `vsNiftyWhy`)."""
    out = dict(g)
    age = None
    if g.get("asOfKind") == "time" and g.get("asOf"):
        age = int((now - datetime.fromisoformat(g["asOf"])).total_seconds() // 60)
    out["ageMin"] = age
    out["sessions"] = F.GIFT_SESSIONS
    out["status"] = (g.get("extra") or {}).get("status") or None
    out["stale"] = g.get("value") is None or age is None or age > GIFT_STALE_MIN
    if out["stale"]:
        out["proxy"] = {"label": "Overnight India proxies",
                        "line": ("GIFT Nifty's last trade is more than 15 minutes old, or NSE IX is shut, so the India funds and Indian ADRs in New York "
                                 "and FinLit's overnight India signal are shown beside it. They describe what these prices did; they are not a forecast of "
                                 "the Nifty's open."),
                        "gauge": gauge, "rows": [{k: p.get(k) for k in ("key", "label", "value", "unit", "d1", "state", "asOf", "asOfKind", "source", "delay", "why")}
                                                 for p in proxies]}
    want = session or nifty_session(now)
    if g.get("value") is not None and (not nifty or nifty[0] < want):
        out["vsNiftyWhy"] = (f"The Nifty 50's close of {want.day} {want:%b %Y} is not in FinLit's store yet"
                             + (f" (the last one held is of {nifty[0].day} {nifty[0]:%b %Y})" if nifty else "") + ", so no gap is worked out.")
    elif g.get("value") is not None and nifty and g.get("asOfKind") == "day" and str(g.get("asOf") or "")[:10] < nifty[0].isoformat():
        d = date.fromisoformat(str(g["asOf"])[:10])
        out["vsNiftyWhy"] = (f"GIFT Nifty's price here is the settlement of {d.day} {d:%b %Y}, older than the Nifty 50's close of {nifty[0].day} "
                             f"{nifty[0]:%b %Y}, so no gap is worked out.")
    elif g.get("value") is not None and nifty:
        out["vsNifty"] = {"niftyClose": nifty[1], "niftyDate": nifty[0].isoformat(), "gap": round(g["value"] - nifty[1], 2),
                          "gapPct": round((g["value"] / nifty[1] - 1) * 100, 2),
                          "note": ("The gap between GIFT Nifty and the Nifty 50's last close. A futures price includes the cost of "
                                   "carrying the position to expiry, so the two differ even on a quiet day.")}
    return out


def adr_block(gauge_row: Optional[Mapping[str, Any]], tiles: Mapping[str, Dict[str, Any]], credit: str, stale: Optional[str] = None) -> Dict[str, Any]:
    """Each Indian ADR beside its NSE close, in rupees, from the inputs FinLit's ADR premium gauge stored for its latest day (Part 26). When the gauge
    itself calls that day too old (`stale`, its reason), the table gives the same reason instead of rows, so the two never disagree."""
    if not gauge_row:
        return {"rows": [], "why": "No ADR premium is stored yet; the world-gauges job works it out every hour while New York trades.", "credit": credit}
    if stale:
        return {"rows": [], "why": stale, "date": gauge_row["date"].isoformat(), "credit": credit}
    inp = gauge_row["inputs"] if isinstance(gauge_row["inputs"], dict) else json.loads(gauge_row["inputs"])
    rate = ((inp.get("rupee") or {}).get("rate"))
    rows = []
    sym_of = {v[0]: k for k, v in G.ADRS.items()}
    adr_of = {"INFY": "INFY", "WIPRO": "WIT", "HDFCBANK": "HDB", "ICICIBANK": "IBN", "DRREDDY": "RDY"}
    for a in inp.get("adrs") or []:
        p, n, ratio = a.get("adrClose"), a.get("nseClose"), a.get("ratio")
        rupees = round(p * rate / ratio, 2) if p and rate and ratio else None
        key = sym_of.get(a.get("nse") or "")
        rows.append({"adr": a.get("adr") or adr_of.get(a.get("nse") or ""), "nse": a.get("nse"), "ratio": ratio, "adrClose": p, "nseClose": n,
                     "nseDate": a.get("nseDate"), "rupees": rupees, "premium": round((rupees / n - 1) * 100, 2) if rupees and n else None,
                     "label": (tiles.get(key) or {}).get("label") if key else None})
    return {"date": gauge_row["date"].isoformat(), "rupee": rate, "rows": rows, "credit": credit, "why": None,
            "note": "The ADR's price in rupees per Indian share: ADR price × rupees per US$ ÷ the Indian shares one ADR stands for, against the latest NSE close."}


EM_INDEX_FIELDS = ("key", "value", "d1", "w1", "m1", "unit", "state", "asOf", "asOfKind", "source", "delay", "instrument", "why")


def em_block(kept: Optional[Mapping[str, Any]], tiles: Mapping[str, Dict[str, Any]], reg: Mapping[str, Mapping[str, Any]]) -> Dict[str, Any]:
    countries = (kept or {}).get("countries") or {}
    rows = []
    for iso, (name, ysym, iname) in EM.items():
        figs = countries.get(iso) or {}
        ix = tiles.get(f"em_{iso.lower()}") if ysym else None
        row: Dict[str, Any] = {"iso3": iso, "name": name, "indexName": iname,
                               "index": {k: ix.get(k) for k in EM_INDEX_FIELDS} if ix else None}
        if not ysym:
            row["indexWhy"] = "No free source for this index is read yet."
        for key in EM_INDICATORS:
            pair = figs.get(key)
            if pair:
                row[key] = {"year": pair[0][0], "value": pair[0][1], "prev": pair[1][1] if len(pair) > 1 else None,
                            "prevYear": pair[1][0] if len(pair) > 1 else None}
        rows.append(row)
    wb = reg.get("worldbank-wdi") or {}
    return {"rows": rows, "indicators": {k: {"label": v[1], "unit": v[2]} for k, v in EM_INDICATORS.items()}, "at": (kept or {}).get("at"),
            "line": EM_LINE, "credit": wb.get("attribution") or "Source: World Bank, World Development Indicators (CC BY 4.0).",
            "why": None if countries else "The World Bank figures are read once a week; the first read has not run yet."}


def em_tile(iso: str) -> Dict[str, Any]:
    name, ysym, iname = EM[iso]
    return _t(f"em_{iso.lower()}", iname, "em", name, "pts", ((Y, f"em_{iso.lower()}", f"index level ({ysym})"),), EM_LINE, "fpi-flows")


async def board(conn, reg: Dict[str, Dict[str, Any]], now: datetime, env: Optional[Mapping[str, str]] = None,
                nifty_close: Optional[Tuple[date, float]] = None) -> Dict[str, Any]:
    """The whole screen, read from the store: tiles by tab, GIFT Nifty with its proxies, the ADR table, FinLit's gauges and the emerging-markets
    table, with the sources in use and when the job last ran. `nifty_close`: the last session's close as the Dashboard shows it, when
    the caller holds it; it stands before the index store's, which is filled later in the evening."""
    from ..macro import get_meta
    meta = (await get_meta(conn, META)) or {}
    why_of = {FEED_OF[k]: v for k, v in (meta.get("why") or {}).items() if k in FEED_OF}
    em_tiles = [em_tile(iso) for iso, v in EM.items() if v[1]]
    syms = {sym for t in (*all_tiles(), *em_tiles) for _s, sym, _n in t["chain"]}
    daily = await M.load(conn, syms, now.date() - timedelta(days=90))
    monthly = {sym for t in TILES for s, sym, _n in t["chain"] if (reg.get(s) or {}).get("delay") == "monthly"}
    daily.update(await M.load(conn, monthly, now.date() - timedelta(days=400)))      # a monthly price: its year
    live = await load_live(conn, syms)
    tiles = [serve(t, live, daily, reg, now, why_of, env) for t in TILES]
    by_key = {t["key"]: t for t in tiles}
    gb = await G.board(conn, reg, now)
    gauges = gb["gauges"]
    gauge_by = {g["id"]: g for g in gauges}
    nifty_pts = await G.index_closes(conn, now.date() - timedelta(days=10))
    nifty = max(nifty_pts.items()) if nifty_pts else None
    if nifty_close and (nifty is None or nifty_close[0] >= nifty[0]):
        nifty = nifty_close
    gift = gift_block(serve(GIFT, live, daily, reg, now, why_of, env), [by_key[k] for k in PROXIES], gauge_by.get("overnight_india"), nifty, now)
    adr_row = await conn.fetchrow("SELECT date, inputs FROM world_gauges WHERE gauge = 'adr_premium' AND version = $1 ORDER BY date DESC LIMIT 1",
                                  G.BY_ID["adr_premium"].version)
    em_tiles_out = {t["key"]: serve(t, live, daily, reg, now, why_of, env) for t in em_tiles}
    kept_em = await get_meta(conn, EM_META)
    shown = [t for t in tiles if t["value"] is not None]
    srcs: Dict[str, str] = {}
    for t in [*tiles, gift]:
        if t.get("sourceId") and t["sourceId"] not in srcs:
            srcs[t["sourceId"]] = t.get("attribution") or t.get("sourceName") or t["sourceId"]
    return {"tabs": [{"id": i, "label": label, "line": line} for i, label, line in TABS], "tiles": tiles, "gift": gift,
            "adrs": adr_block(adr_row, by_key, (gauge_by.get("adr_premium") or {}).get("credit") or "Computed by FinLit",
                              stale=(gauge_by.get("adr_premium") or {}).get("why") if (gauge_by.get("adr_premium") or {}).get("value") is None else None),
            "gauges": gauges, "gaugesPlanned": gb.get("planned") or [], "em": em_block(kept_em, em_tiles_out, reg),
            "summary": {"tiles": len(tiles), "shown": len(shown), "dashes": len(tiles) - len(shown),
                        "open": sum(1 for t in tiles if t.get("state") == "open")},
            "credits": list(srcs.values()), "disclaimer": DISCLAIMER, "ran": meta.get("ran"), "builtAt": now.isoformat(timespec="seconds"),
            "asOfIst": now.astimezone(IST).strftime("%H:%M")}
