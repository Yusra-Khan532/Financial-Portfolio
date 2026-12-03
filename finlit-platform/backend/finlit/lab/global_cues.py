"""Trading Lab > Global cues (docs/GLOBAL-MARKETS.md, step 1; founder, 26 Nov 2026: "the global market actually affects the Indian market").

One screen of what moved outside India that Indian markets react to, from sources whose terms let FinLit show the numbers:

  * International ETFs on NSE (Dhan quotes, the same feed as every price on the site): Nasdaq 100, NYSE FANG+, S&P 500 Top 50, Nasdaq Quality 50,
    Hang Seng, Hang Seng Tech. Shown as the ETF's own price in rupees, never as the index (index levels are licensed by their owners).
  * India VIX (Dhan).
  * The daily series, each from its official publisher's own free, key-less file (US government publications, public domain; the New York
    Fed's reference rates under its terms of use, with the notice it asks for), FRED's public download only as the fallback for a series whose
    publisher did not answer (docs/TRADING-LAB.md, "Global cues"):
      US 10-year and 2-year Treasury yields: the Federal Reserve Board's H.15 data download (federalreserve.gov), the US Treasury's own
        yearly par yield curve file (home.treasury.gov) only when the Board did not give them;
      the effective Fed funds rate (EFFR): the New York Fed's markets API (markets.newyorkfed.org);
      the broad US dollar index and EUR, JPY and CNY against the dollar: the Federal Reserve Board's H.10 data download (federalreserve.gov);
      WTI and Brent crude spot prices: the U.S. EIA's daily history pages (eia.gov/dnav/pet/hist).
    Each tile names the source of its latest download (macro_meta "glob.sources"); the stored series keys (macro_points "glob.<FRED id>")
    stay the FRED ids of the same series, so the history and the page carry on whichever publisher answered (FRED's DGS10 and DGS2 are
    themselves copies of H.15's Treasury constant maturities, which are the Treasury's par yields).
  * USD/INR: the FBIL reference rate the macro job already stores.

  * From Yahoo Finance's public chart endpoint (founder, 26 Nov 2026: the Lab is internal and invite-only, so all data is used; see
    docs/GLOBAL-MARKETS.md): world indices (US, Europe, Asia, emerging), US index futures, the US VIX, gold, silver and copper. Read when the
    page asks, about 20 small calls together, kept for five minutes for everyone.

Facts only: "US 10-year yield up 0.08 points", never what it means for a share. The daily series are loaded by the `global-cues` job
(command refresh-global-cues) after the US close and again in the evening; the ETF quotes are read when the page asks, one shared Dhan call
kept for a minute.
"""
from __future__ import annotations

import asyncio
import csv
import io
import logging
import math
import re
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any

import httpx
import orjson
from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from ..auth.service import Ctx
from ..dhan import IST, to_quote
from .access import lab_ctx

log = logging.getLogger("finlit.lab.global")
router = APIRouter()

FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv"
FRED_PAGE = "https://fred.stlouisfed.org/series/"
H15, H10, EIA = "Federal Reserve (H.15)", "Federal Reserve (H.10)", "U.S. EIA"     # the original publisher as FRED names it
# key -> (FRED id, label, unit, group, what, original publisher as FRED names it). Every id was checked on FRED for a copyright note: none has one.
FRED: dict[str, tuple[str, str, str, str, str, str]] = {
    "us10y": ("DGS10", "US 10-year Treasury yield", "%", "rates", "The yield on US government bonds due in 10 years; the main US long-term rate.", H15),
    "us2y": ("DGS2", "US 2-year Treasury yield", "%", "rates", "The yield on US government bonds due in 2 years; it follows expectations for the Fed's rate.", H15),
    "fedfunds": ("DFF", "Fed funds rate (effective)", "%", "rates", "The overnight rate US banks lend to each other at; the Federal Reserve's policy rate in practice.", H15),
    "dxy": ("DTWEXBGS", "US dollar index (broad)", "index", "fx", "The dollar against the currencies of the United States' main trading partners (Federal Reserve's broad index, Jan 2006 = 100).", H10),
    "eurusd": ("DEXUSEU", "Euro", "US$ per €", "fx", "US dollars for one euro (noon buying rate in New York).", H10),
    "usdjpy": ("DEXJPUS", "Japanese yen", "¥ per US$", "fx", "Yen for one US dollar (noon buying rate in New York).", H10),
    "usdcny": ("DEXCHUS", "Chinese yuan", "¥ per US$", "fx", "Yuan for one US dollar (noon buying rate in New York).", H10),
    "wti": ("DCOILWTICO", "WTI crude", "US$/bbl", "oil", "US crude oil, West Texas Intermediate, spot price at Cushing, Oklahoma, US dollars a barrel.", EIA),
    "brent": ("DCOILBRENTEU", "Brent crude", "US$/bbl", "oil", "Europe Brent crude, spot price, US dollars a barrel: the benchmark for most of India's oil imports.", EIA),
}

# ---- the official publishers (all free and key-less; checked from a cloud machine on 28 Nov 2026: each answered in under a second)
UA = "FinLit (finlitventures.com) market data"
REQUEST_S = 15.0        # one request, connect to last byte; a publisher that does not answer in time is not asked again this run
DEADLINE_MIN = 2.0      # the whole run (worker --max-minutes; the job's limit is 5 minutes, tests/test_jobs_limits.py wants 3 of room)
# The US Treasury's par yield curve, one CSV a year. Since early Dec 2026 its old download (daily-treasury-rates.csv/<year>/all?type=
# daily_treasury_yield_curve) and its XML feed (pages/xml?data=daily_treasury_yield_curve) answer HTTP 404, and its TextView page fills its
# table with JavaScript from these yearly files (listed in its public manifest, /api/rates/manifest.json; checked 3 Dec 2026). Same columns
# as before ("Date","1 Mo",...,"2 Yr",...,"10 Yr"); the same numbers as H.15 on every day both have (296 days checked on 3 Dec 2026).
TSY_CSV = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/par-yield-curve-rates-{year}.csv"
TSY_PAGE = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve&field_tdr_date_value={year}"
NYFED_EFFR = "https://markets.newyorkfed.org/api/rates/unsecured/effr/search.json"
NYFED_PAGE = "https://www.newyorkfed.org/markets/reference-rates/effr"
# The New York Fed's terms of use ask for this notice wherever its reference rate data is shown (newyorkfed.org/privacy/termsofuse, "Reference Rates").
NYFED_NOTICE = ("The Effective Federal Funds Rate (EFFR) is subject to the Terms of Use posted at newyorkfed.org. The New York Fed is not responsible "
                "for publication of the EFFR by FinLit, does not sanction or endorse any particular republication, and has no liability for your use.")
FRB_DDP = "https://www.federalreserve.gov/datadownload/Output.aspx"
FRB_PAGES = {"H10": "https://www.federalreserve.gov/releases/h10/current/", "H15": "https://www.federalreserve.gov/releases/h15/"}
# The Board's preformatted packages: name -> (release, package id), from the Data Download Program's "Choose a package" page of each release
# (H.10 on 28 Nov 2026: "Daily Indexes", "Daily rates"; H.15 on 3 Dec 2026: "Treasury Constant Maturities", the daily package, business days).
# The Board says on both pages (notice of 12 Nov 2026) that it removes the preformatted packages on 31 Mar 2027 and the Data Download pages on
# 1 Jul 2027; from then the yields come from the Treasury's file and the H.10 series from FRED (the fallbacks below) until a new Board file is
# wired in.
FRB_PACKAGES: dict[str, tuple[str, str]] = {"h10_indexes": ("H10", "122e3bcb627e8e53f1bf72a1a09cfb81"),
                                            "h10_rates": ("H10", "60f32914ab61dfab590e0e470153e3ae"),
                                            "h15_tcm": ("H15", "bf17364827e38702b42a58cf8eaa3f78")}
# A date range the Board has not been asked for lately comes back as an empty page (200, text/html, 0 bytes) for a few seconds while its file
# is built, then as the CSV (seen 28 Nov 2026: empty, empty, then the file 7 s after the first ask; H.15 on 3 Dec 2026 the same). Asked again
# up to FRB_TRIES times.
FRB_TRIES, FRB_RETRY_S = 8, 3.0
EIA_HIST = "https://www.eia.gov/dnav/pet/hist/{code}d.htm"
# key -> (publisher, the publisher's own column or series name, the request it comes in)
OWN: dict[str, tuple[str, str, str]] = {
    "us10y": ("frb_h15", "RIFLGFCY10_N.B", "h15_tcm"), "us2y": ("frb_h15", "RIFLGFCY02_N.B", "h15_tcm"),
    "fedfunds": ("nyfed", "EFFR", "effr"),
    "dxy": ("frb_h10", "JRXWTFB_N.B", "h10_indexes"), "eurusd": ("frb_h10", "RXI$US_N.B.EU", "h10_rates"),
    "usdjpy": ("frb_h10", "RXI_N.B.JA", "h10_rates"), "usdcny": ("frb_h10", "RXI_N.B.CH", "h10_rates"),
    "wti": ("eia", "RWTC", "RWTC"), "brent": ("eia", "RBRTE", "RBRTE"),
}
# A second official publisher for a series, asked only when the first did not give it (then FRED, last): the Treasury publishes the same yields.
BACKUP: dict[str, tuple[str, str, str]] = {"us10y": ("treasury", "10 Yr", "par yield curve"), "us2y": ("treasury", "2 Yr", "par yield curve")}
PUBLISHER = {"frb_h15": "Federal Reserve Board (H.15)", "frb_h10": "Federal Reserve Board (H.10)", "treasury": "U.S. Treasury (daily par yield curve)",
             "nyfed": "Federal Reserve Bank of New York (EFFR)", "eia": "U.S. EIA", "fred": "FRED"}
SOURCES_META = "glob.sources"
SERIES = {k: "glob." + v[0].lower() for k, v in FRED.items()}   # "glob." not "g_": an underscore is a LIKE wildcard
# International ETFs listed on NSE: symbol -> (label, what it holds, fallback Dhan id from the instrument file of 26 Nov 2026)
ETFS: dict[str, tuple[str, str, str]] = {
    "MON100": ("Nasdaq 100 ETF", "Holds the 100 largest non-financial companies on the US Nasdaq exchange (Motilal Oswal).", "22739"),
    "MAFANG": ("NYSE FANG+ ETF", "Holds ten large US technology and internet companies (Mirae Asset).", "3507"),
    "MASPTOP50": ("S&P 500 Top 50 ETF", "Holds the 50 largest companies of the US S&P 500 (Mirae Asset).", "5782"),
    "MONQ50": ("Nasdaq Quality 50 ETF", "Holds 50 Nasdaq-listed US companies chosen by profitability and balance sheet (Motilal Oswal).", "7422"),
    "HNGSNGBEES": ("Hang Seng ETF", "Holds the companies of Hong Kong's Hang Seng index (Nippon India).", "18284"),
    "MAHKTECH": ("Hang Seng Tech ETF", "Holds the 30 largest technology companies listed in Hong Kong (Mirae Asset).", "7074"),
}
VIX_ID = "21"
LIVE_KEY, LIVE_TTL = "lab:global:live", 60
# Yahoo symbol -> (key, label, group, unit, what)
YAHOO: dict[str, tuple[str, str, str, str, str]] = {
    "^GSPC": ("sp500", "S&P 500", "us", "pts", "The 500 largest US companies, weighted by size."),
    "^IXIC": ("nasdaq", "Nasdaq Composite", "us", "pts", "Every share on the Nasdaq exchange; heavy in technology."),
    "^DJI": ("dow", "Dow Jones", "us", "pts", "30 large US companies, weighted by share price."),
    "^RUT": ("russell2000", "Russell 2000", "us", "pts", "2,000 smaller US companies."),
    "^VIX": ("usvix", "US VIX", "us", "index", "The expected 30-day move of the S&P 500, from its option prices: the US counterpart of India VIX."),
    "ES=F": ("esf", "S&P 500 futures", "futures", "pts", "The S&P 500 futures contract, which trades almost round the clock: how the US is set to open."),
    "NQ=F": ("nqf", "Nasdaq 100 futures", "futures", "pts", "The Nasdaq 100 futures contract, trading almost round the clock."),
    "YM=F": ("ymf", "Dow futures", "futures", "pts", "The Dow Jones futures contract, trading almost round the clock."),
    "^FTSE": ("ftse", "FTSE 100", "europe", "pts", "The 100 largest companies listed in London."),
    "^GDAXI": ("dax", "DAX", "europe", "pts", "The 40 largest German companies."),
    "^FCHI": ("cac", "CAC 40", "europe", "pts", "The 40 largest French companies."),
    "^STOXX50E": ("stoxx50", "Euro Stoxx 50", "europe", "pts", "50 large companies across the euro area."),
    "^N225": ("nikkei", "Nikkei 225", "asia", "pts", "225 large Japanese companies."),
    "^HSI": ("hangseng", "Hang Seng", "asia", "pts", "The largest companies listed in Hong Kong."),
    "000001.SS": ("shanghai", "Shanghai Composite", "asia", "pts", "Every share on the Shanghai exchange."),
    "^KS11": ("kospi", "KOSPI", "asia", "pts", "Every share on Korea's main market."),
    "^TWII": ("taiex", "Taiwan Weighted", "asia", "pts", "Every share on the Taiwan exchange; heavy in chipmakers."),
    "^AXJO": ("asx200", "ASX 200", "asia", "pts", "The 200 largest Australian companies."),
    "^STI": ("sti", "Straits Times", "asia", "pts", "30 large Singapore companies."),
    "^BVSP": ("bovespa", "Bovespa (Brazil)", "em", "pts", "The main index of Brazil's stock exchange."),
    "^MXX": ("ipc", "IPC (Mexico)", "em", "pts", "The main index of Mexico's stock exchange."),
    "^JKSE": ("jakarta", "Jakarta Composite", "em", "pts", "Every share on the Indonesia stock exchange."),
    "EEM": ("eem", "Emerging markets ETF (EEM)", "em", "US$", "A US fund holding large companies across emerging markets, India included; a common gauge of emerging-market shares."),
    "GC=F": ("gold", "Gold", "metals", "US$/oz", "Gold futures (COMEX), US dollars an ounce."),
    "SI=F": ("silver", "Silver", "metals", "US$/oz", "Silver futures (COMEX), US dollars an ounce."),
    "HG=F": ("copper", "Copper", "metals", "US$/lb", "Copper futures (COMEX), US dollars a pound: a gauge of industrial demand."),
    "NG=F": ("natgas", "Natural gas", "metals", "US$/mmBtu", "US natural gas futures (Henry Hub), US dollars per mmBtu."),
}
YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/"
YAHOO_KEY, YAHOO_TTL = "lab:global:yahoo", 300
GROUPS = [("etf", "Global markets on NSE"), ("futures", "US futures (round the clock)"), ("us", "United States"), ("europe", "Europe"),
          ("asia", "Asia and Pacific"), ("em", "Emerging markets"), ("rates", "US interest rates"), ("fx", "Dollar and currencies"),
          ("oil", "Crude oil"), ("metals", "Metals and gas"), ("india", "India")]
SPARK_DAYS = 120


def parse_chart(symbol: str, body: dict) -> dict | None:
    """One Yahoo chart answer (range 6mo, interval 1d) as a cue: the latest price, the previous session's close, the day's range, the 52-week
    range and a line of daily closes. None when the answer has no price."""
    try:
        r = body["chart"]["result"][0]
        m = r["meta"]
    except (KeyError, IndexError, TypeError):
        return None
    price = m.get("regularMarketPrice")
    if not isinstance(price, (int, float)) or price <= 0:
        return None
    tz = m.get("exchangeTimezoneName") or "UTC"
    try:
        from zoneinfo import ZoneInfo
        zone = ZoneInfo(tz)
    except Exception:
        zone = timezone.utc
    closes = (((r.get("indicators") or {}).get("quote") or [{}])[0].get("close")) or []
    pts = [(datetime.fromtimestamp(t, zone).date(), round(c, 4)) for t, c in zip(r.get("timestamp") or [], closes) if isinstance(c, (int, float))]
    at = datetime.fromtimestamp(m["regularMarketTime"], zone) if m.get("regularMarketTime") else None
    prior = [c for d, c in pts if at is None or d < at.date()]
    prev = prior[-1] if prior else None
    key, label, group, unit, what = YAHOO[symbol]
    ch = None if prev is None else round(price - prev, 4)
    return {"key": key, "symbol": symbol, "label": label, "unit": unit, "group": group, "what": what, "source": "Yahoo Finance",
            "sourceUrl": "https://finance.yahoo.com/quote/" + symbol, "value": round(price, 4), "prev": prev, "change": ch,
            "changePct": None if not prev else round(ch / prev * 100, 2), "date": at.date().isoformat() if at else None,
            "asOf": at.isoformat(timespec="minutes") if at else None, "dayLow": m.get("regularMarketDayLow"), "dayHigh": m.get("regularMarketDayHigh"),
            "yearLow": m.get("fiftyTwoWeekLow"), "yearHigh": m.get("fiftyTwoWeekHigh"),
            "spark": [[d.isoformat(), c] for d, c in pts[-SPARK_DAYS:]]}


async def yahoo_cues(client: httpx.AsyncClient) -> tuple[list[dict], list[str]]:
    """Every Yahoo symbol, five at a time; a symbol that does not answer is listed by name and left out, never filled in."""
    import asyncio
    sem = asyncio.Semaphore(5)

    async def one(sym: str) -> tuple[str, dict | None]:
        async with sem:
            try:
                r = await client.get(YAHOO_URL + sym, params={"range": "6mo", "interval": "1d"})
                return sym, parse_chart(sym, r.json()) if r.status_code == 200 else None
            except (httpx.HTTPError, ValueError):
                return sym, None
    got = await asyncio.gather(*(one(s) for s in YAHOO))
    return [c for _s, c in got if c], [YAHOO[s][1] for s, c in got if c is None]


async def _yahoo(app) -> tuple[list[dict], list[str]]:
    redis = app.state.store.redis
    try:
        raw = await redis.get(YAHOO_KEY)
        if raw:
            body = orjson.loads(raw)
            return body["items"], body["missing"]
    except Exception:
        pass
    async with httpx.AsyncClient(timeout=15, follow_redirects=True, headers={"User-Agent": "FinLit (finlitventures.com) market data"}) as c:
        items, missing = await yahoo_cues(c)
    try:
        await redis.set(YAHOO_KEY, orjson.dumps({"items": items, "missing": missing}), ex=YAHOO_TTL if items else 60)
    except Exception:
        pass
    return items, missing


def parse_csv(text: str) -> dict[date, float]:
    """FRED's csv (observation_date,ID): a blank day is '.' or empty, skipped and never filled in."""
    pts: dict[date, float] = {}
    for line in text.splitlines()[1:]:
        d, _, v = line.partition(",")
        try:
            pts[date.fromisoformat(d.strip())] = round(float(v), 4)
        except ValueError:
            continue
    return pts


def _num(v: str) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return round(x, 4) if math.isfinite(x) else None


def parse_treasury(text: str) -> dict[str, dict[date, float]]:
    """The Treasury's daily par yield curve CSV (Date,"1 Mo",...,"2 Yr",...,"10 Yr",...; dates MM/DD/YYYY, newest first) as {column: points}.
    A blank cell is a day the Treasury did not publish that maturity: skipped, never filled in. The columns are read by their names, since the
    Treasury adds maturities now and then (1.5 Month in 2025)."""
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or rows[0][:1] != ["Date"]:
        return {}
    cols = [c.strip() for c in rows[0]]
    out: dict[str, dict[date, float]] = {c: {} for c in cols[1:]}
    for row in rows[1:]:
        try:
            mm, dd, yy = row[0].strip().split("/")
            d = date(int(yy), int(mm), int(dd))
        except (ValueError, IndexError):
            continue
        for c, v in zip(cols[1:], row[1:]):
            x = _num(v)
            if x is not None:
                out[c][d] = x
    return out


def parse_nyfed(body: Any) -> dict[date, float]:
    """The New York Fed's /api/rates/unsecured/effr answer ({"refRates": [{"effectiveDate", "type": "EFFR", "percentRate"}, ...]}): one rate a
    business day (it publishes none for weekends and US holidays, so none is stored for them)."""
    pts: dict[date, float] = {}
    for r in (body or {}).get("refRates") or [] if isinstance(body, dict) else []:
        if not isinstance(r, dict) or r.get("type") != "EFFR":
            continue
        try:
            d = date.fromisoformat(str(r.get("effectiveDate")))
        except ValueError:
            continue
        x = _num(r.get("percentRate"))
        if x is not None:
            pts[d] = x
    return pts


def parse_frb(text: str) -> dict[str, dict[date, float]]:
    """A Federal Reserve Board Data Download CSV (a few label rows, then "Time Period" and the series names, then one row a day) as
    {series name: points}. "ND" (no data: a holiday) is skipped, never filled in."""
    rows = list(csv.reader(io.StringIO(text)))
    head = next((i for i, r in enumerate(rows) if r[:1] == ["Time Period"]), None)
    if head is None:
        return {}
    names = [c.strip() for c in rows[head][1:]]
    out: dict[str, dict[date, float]] = {n: {} for n in names}
    for row in rows[head + 1:]:
        try:
            d = date.fromisoformat(row[0].strip())
        except (ValueError, IndexError):
            continue
        for n, v in zip(names, row[1:]):
            x = _num(v)
            if x is not None:
                out[n][d] = x
    return out


_EIA_ROW = re.compile(r"<td class='B6'>(?:&nbsp;)*\s*(\d{4}) ([A-Z][a-z]{2})-\s?(\d{1,2}) to [^<]*</td>(.*?)</tr>", re.DOTALL)
_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
_EIA_CELL = re.compile(r"<td class='B3'>([^<]*)</td>")
_EIA_RELEASE = re.compile(r"Release Date:\s*(\d{1,2})/(\d{1,2})/(\d{4})")


def parse_eia(text: str) -> tuple[dict[date, float], date | None]:
    """An EIA daily spot price history page (eia.gov/dnav/pet/hist/<code>d.htm): one row a week, "2026 Nov-23 to Nov-27" then the Monday to
    Friday prices; a blank cell is a day with no price (a holiday), skipped. The week's year is its Monday's ("2025 Dec-29 to Jan- 2" runs into
    January 2026). Also the page's own release date, which EIA asks to be named with the data."""
    pts: dict[date, float] = {}
    for m in _EIA_ROW.finditer(text):
        try:
            monday = date(int(m.group(1)), _MONTHS.index(m.group(2)) + 1, int(m.group(3)))
        except ValueError:
            continue
        for i, v in enumerate(_EIA_CELL.findall(m.group(4))[:5]):
            x = _num(v.strip())
            if x is not None:
                pts[monday + timedelta(days=i)] = x
    r = _EIA_RELEASE.search(text)
    released = None
    if r:
        try:
            released = date(int(r.group(3)), int(r.group(1)), int(r.group(2)))
        except ValueError:
            released = None
    return pts, released


class Unanswered(Exception):
    """The publisher did not answer (time-out, no connection): the rest of its series are not asked this run."""


class BadAnswer(Exception):
    """The publisher answered, but not with the file expected (an HTTP error, a page instead of data): only that request's series fail."""


class Deadline(Unanswered):
    """The run's own deadline was reached: nothing more is asked, what came is saved."""


class _Clock:
    def __init__(self, seconds: float, request_s: float):
        self.end, self.request_s = time.monotonic() + seconds, request_s

    def left(self) -> float:
        return self.end - time.monotonic()


async def _get(client: httpx.AsyncClient, clock: _Clock, url: str, params: dict | None = None) -> httpx.Response:
    left = clock.left()
    if left < 1:
        raise Deadline("not asked: the run's deadline was reached")
    wait = min(clock.request_s, left)
    try:
        r = await asyncio.wait_for(client.get(url, params=params), timeout=wait)
    except (asyncio.TimeoutError, httpx.TimeoutException):
        raise Unanswered(f"no answer within {wait:.0f} s" if wait >= 1 else f"no answer within {wait:.1f} s") from None
    except httpx.HTTPError as e:
        raise Unanswered(f"no connection ({type(e).__name__})") from None
    if r.status_code != 200:
        raise BadAnswer(f"answered HTTP {r.status_code}")
    return r


Points = dict[date, float]
Request_ = tuple[list[str], Any]      # (the series one request brings, an async function returning {key: points})


async def _run_source(name: str, requests: list[Request_]) -> tuple[dict[str, Points], dict[str, str]]:
    """One publisher's requests, one after another. Once it does not answer, its remaining requests are not sent (each would only wait out its
    own time-out). Returns what came, and a plain reason for each series that did not come in full."""
    got: dict[str, Points] = {}
    why: dict[str, str] = {}
    down: str | None = None
    for keys, fetch in requests:
        if down:
            for k in keys:
                why.setdefault(k, f"{name}: {down}")
            continue
        try:
            res = await fetch()
        except Unanswered as e:
            down = str(e) if isinstance(e, Deadline) else f"not asked, it did not answer an earlier request ({e})"
            for k in keys:
                why.setdefault(k, f"{name}: {e}")
            continue
        except BadAnswer as e:
            for k in keys:
                why.setdefault(k, f"{name}: {e}")
            continue
        for k in keys:
            pts = res.get(k) or {}
            if pts:
                got.setdefault(k, {}).update(pts)
            else:
                why.setdefault(k, f"{name}: no values in its answer for the days asked")
    return got, why


def _within(pts: Points, start: date, today: date) -> Points:
    return {d: v for d, v in pts.items() if start <= d <= today}


def _publisher_requests(client: httpx.AsyncClient, clock: _Clock, starts: dict[str, date], today: date, released: dict[str, date],
                        table: dict[str, tuple[str, str, str]] | None = None, only: set[str] | None = None) -> dict[str, list[Request_]]:
    """Every publisher's requests for the series `table` (OWN, or BACKUP for the second round) gives it, newest first (so a run cut short
    still has the latest days); `only`: just these series."""
    table = OWN if table is None else table
    mine = {k: v for k, v in table.items() if only is None or k in only}
    out: dict[str, list[Request_]] = {}

    tsy = [k for k, (p, *_r) in mine.items() if p == "treasury"]
    if tsy:
        start = min(starts[k] for k in tsy)
        for year in range(today.year, start.year - 1, -1):
            async def fetch(year=year):
                r = await _get(client, clock, TSY_CSV.format(year=year))
                cols = parse_treasury(r.text)
                if not cols:
                    raise BadAnswer("answered, but not with the yield curve CSV")
                return {k: _within(cols.get(mine[k][1], {}), starts[k], today) for k in tsy}
            out.setdefault("treasury", []).append((tsy, fetch))

    if "fedfunds" in mine:
        async def effr():
            r = await _get(client, clock, NYFED_EFFR, {"startDate": starts["fedfunds"].isoformat(), "endDate": today.isoformat()})
            try:
                body = r.json()
            except ValueError:
                raise BadAnswer("answered, but not with JSON") from None
            return {"fedfunds": _within(parse_nyfed(body), starts["fedfunds"], today)}
        out["nyfed"] = [(["fedfunds"], effr)]

    for package, (release, _id) in FRB_PACKAGES.items():
        keys = [k for k, (p, _c, req) in mine.items() if p.startswith("frb_") and req == package]
        if not keys:
            continue
        first = min(starts[k] for k in keys)

        async def fetch(package=package, release=release, keys=keys, first=first):
            for attempt in range(FRB_TRIES):     # a new date range comes back as an empty page while the Board builds the file (28 Nov 2026)
                r = await _get(client, clock, frb_url(package, first, today))
                if r.text.strip() or attempt == FRB_TRIES - 1:
                    break
                await asyncio.sleep(max(0.0, min(FRB_RETRY_S, clock.left() - 1)))
            if not r.text.strip():
                raise BadAnswer(f"answered with an empty file {FRB_TRIES} times")
            cols = parse_frb(r.text)
            if not cols:
                raise BadAnswer(f"answered, but not with the {release[0]}.{release[1:]} CSV")
            return {k: _within(cols.get(mine[k][1], {}), starts[k], today) for k in keys}
        out.setdefault("frb_" + release.lower(), []).append((keys, fetch))

    for key in [k for k in ("brent", "wti") if k in mine]:
        async def fetch(key=key):
            r = await _get(client, clock, EIA_HIST.format(code=mine[key][1]))
            pts, rel = parse_eia(r.text)
            if not pts:
                raise BadAnswer("answered, but not with the spot price table")
            if rel:
                released[key] = rel
            return {key: _within(pts, starts[key], today)}
        out.setdefault("eia", []).append(([key], fetch))
    return out


def frb_url(package: str, first: date, last: date) -> str:
    """The Board's package URL (its release and package id from FRB_PACKAGES), written out by hand: its server needs the dates' slashes as
    they are (an encoded %2F gives an empty file)."""
    release, series = FRB_PACKAGES[package]
    return (f"{FRB_DDP}?rel={release}&series={series}&lastobs=&from={first.strftime('%m/%d/%Y')}&to={last.strftime('%m/%d/%Y')}"
            "&filetype=csv&label=include&layout=seriescolumn&type=package")


def _fred_requests(client: httpx.AsyncClient, clock: _Clock, keys: list[str], starts: dict[str, date], today: date) -> list[Request_]:
    reqs: list[Request_] = []
    for key in keys:
        async def fetch(key=key):
            r = await _get(client, clock, FRED_CSV, {"id": FRED[key][0], "cosd": starts[key].isoformat()})
            return {key: _within(parse_csv(r.text), starts[key], today)}
        reqs.append(([key], fetch))
    return reqs


def _source_of(key: str, via: str, year: int, released: date | None = None) -> dict:
    """What the page names as the series' source: its publisher and the page a reader can check, or FRED's copy of the same series."""
    if via == "fred":
        return {"source": f"{FRED[key][5]} via FRED", "sourceUrl": FRED_PAGE + FRED[key][0], "via": "fred"}
    url = {"treasury": TSY_PAGE.format(year=year), "nyfed": NYFED_PAGE, "frb_h10": FRB_PAGES["H10"], "frb_h15": FRB_PAGES["H15"],
           "eia": EIA_HIST.format(code=OWN[key][1])}[via]
    label = PUBLISHER[via] + (f", release of {released.day} {released.strftime('%b %Y')}" if released else "")
    return {"source": label, "sourceUrl": url, "via": via}


async def _round(plan: dict[str, list[Request_]], today: date, released: dict[str, date], pts: dict[str, Points], src: dict[str, dict],
                 why: dict[str, str], partial: dict[str, str]) -> None:
    """One round of publishers, all at once (each one's own requests one after another). A series that comes is taken with its source (and
    the reason an earlier round did not give it); one that does not keeps every reason so far."""
    names = list(plan)
    results = await asyncio.gather(*(_run_source(PUBLISHER[n], plan[n]) for n in names))
    for n, (got, reasons) in zip(names, results):
        for k, p in got.items():
            pts[k], src[k] = p, _source_of(k, n, today.year, released.get(k))
            if k in why:
                src[k]["fallbackBecause"] = why.pop(k)
            if k in reasons:
                partial[k] = reasons[k]
        for k, r in reasons.items():
            if k not in got:
                why[k] = "; ".join(x for x in (why.get(k), r) if x)


async def collect(client: httpx.AsyncClient, starts: dict[str, date], today: date, max_minutes: float = DEADLINE_MIN,
                  request_s: float = REQUEST_S) -> tuple[dict[str, Points], dict[str, dict], dict[str, str], dict[str, str]]:
    """Ask every publisher at once, then the second publisher (BACKUP) for each series its first did not give, then FRED for what is still
    missing. Returns (points by series, source by series, failure reason by series, a note by series that came only in part). Nothing is
    filled in."""
    clock = _Clock(max_minutes * 60, request_s)
    released: dict[str, date] = {}
    pts: dict[str, Points] = {}
    src: dict[str, dict] = {}
    why: dict[str, str] = {}
    partial: dict[str, str] = {}
    await _round(_publisher_requests(client, clock, starts, today, released), today, released, pts, src, why, partial)
    second = {k for k in BACKUP if k not in pts}
    if second:
        await _round(_publisher_requests(client, clock, starts, today, released, BACKUP, second), today, released, pts, src, why, partial)
    left = [k for k in FRED if k not in pts]
    if left:
        await _round({"fred": _fred_requests(client, clock, left, starts, today)}, today, released, pts, src, why, partial)
    return pts, src, why, partial


async def refresh(store, client: httpx.AsyncClient | None = None, today: date | None = None, max_minutes: float = DEADLINE_MIN,
                  request_s: float = REQUEST_S) -> dict:
    """The `global-cues` job (refresh-global-cues --max-minutes 2): each series from its publisher (the yields from the Treasury when the
    Board did not give them; FRED only as the last fallback), about 14 months when a series has less than a year stored, else the last 45
    days; saved in macro_points under the same keys as always. Every request has `request_s` seconds and the whole run `max_minutes`, so it
    ends inside its 5-minute limit whatever does not answer. A run that saved some series is "ok" and lists the others with the reason; one
    that saved none is "failed". Nothing is ever filled in or guessed."""
    from ..macro import get_meta, save_points, set_meta
    t0 = time.monotonic()
    today = today or date.today()
    starts: dict[str, date] = {}
    async with store.pool.acquire() as conn:
        for key in FRED:
            row = await conn.fetchrow("SELECT count(*) AS n, min(d) AS first FROM macro_points WHERE series = $1", SERIES[key])
            full = row and row["n"] and row["first"] and row["first"] <= today - timedelta(days=365)
            starts[key] = today - timedelta(days=45 if full else 430)
    own = client is None
    client = client or httpx.AsyncClient(timeout=httpx.Timeout(request_s), follow_redirects=True, headers={"User-Agent": UA})
    try:
        pts, src, why, partial = await collect(client, starts, today, max_minutes, request_s)
    finally:
        if own:
            await client.aclose()
    out: dict[str, Any] = {"series": {}, "from": {}, "latest": {}, "failed": {}, "partial": partial}
    async with store.pool.acquire() as conn:
        for key in FRED:
            if key not in pts:
                out["failed"][key] = f"{FRED[key][1]}: {why.get(key) or 'no source answered'}"
                continue
            out["series"][key] = await save_points(conn, SERIES[key], pts[key])
            out["from"][key] = src[key]["source"]
            out["latest"][key] = max(pts[key]).isoformat()
        if src:
            meta = (await get_meta(conn, SOURCES_META)) or {}
            meta.update({k: {**v, "at": today.isoformat(), "latest": out["latest"][k]} for k, v in src.items()})
            await set_meta(conn, SOURCES_META, meta)
    out["seconds"] = round(time.monotonic() - t0, 1)
    out["status"] = "ok" if out["series"] else "failed"
    if not out["series"]:
        out["error"] = "no publisher and not FRED answered for any series: " + "; ".join(out["failed"].values())
    for k, reason in out["failed"].items():
        log.warning("global cues: %s not refreshed (%s)", k, reason)
    return out


def cue(key: str, label: str, unit: str, group: str, what: str, source: str, url: str, pts: dict[date, float], bp: bool = False) -> dict | None:
    """The latest value with its previous one and the change; `bp`: the change of a rate in points (0.08), else also in per cent."""
    if not pts:
        return None
    days = sorted(pts)
    last, prev = days[-1], (days[-2] if len(days) > 1 else None)
    v, p = pts[last], (pts[prev] if prev else None)
    ch = None if p is None else round(v - p, 4)
    year = [pts[d] for d in days if d > last - timedelta(days=365)]
    return {"key": key, "label": label, "unit": unit, "group": group, "what": what, "source": source, "sourceUrl": url,
            "date": last.isoformat(), "value": v, "prev": p, "prevDate": prev.isoformat() if prev else None,
            "change": ch, "changePct": None if bp or not p else round(ch / p * 100, 2),
            "yearLow": min(year), "yearHigh": max(year),
            "spark": [[d.isoformat(), pts[d]] for d in days if d > last - timedelta(days=SPARK_DAYS)]}


async def daily_cues(conn) -> list[dict]:
    from ..macro import get_meta, load_points
    got = await load_points(conn, "glob.")
    meta = (await get_meta(conn, SOURCES_META)) or {}     # no row yet (before the first run of this version): the stored series are FRED's copy
    out = []
    for key, (fid, label, unit, group, what, source) in FRED.items():
        m = meta.get(key) or {}
        c = cue(key, label, unit, group, what, m.get("source") or f"{source} via FRED", m.get("sourceUrl") or FRED_PAGE + fid,
                got.get(SERIES[key], {}), bp=unit == "%")
        if c:
            if m.get("via") == "nyfed":
                c["notice"] = NYFED_NOTICE
            out.append(c)
    a, b = got.get(SERIES["us10y"], {}), got.get(SERIES["us2y"], {})
    spread = {d: round(a[d] - b[d], 4) for d in a if d in b}
    names = list(dict.fromkeys((meta.get(k) or {}).get("source") or f"{H15} via FRED" for k in ("us10y", "us2y")))
    c = cue("spread", "US 10-year minus 2-year", "% points", "rates",
            "The 10-year yield less the 2-year yield. Below zero, short-term US rates are higher than long-term ones (an inverted curve).",
            "Worked out from " + " and ".join(names), (meta.get("us10y") or {}).get("sourceUrl") or FRED_PAGE + "T10Y2Y", spread, bp=True)
    if c:
        out.append(c)
    fx = (await load_points(conn, "usdinr_d")).get("usdinr_d", {})
    c = cue("usdinr", "Rupee per US dollar", "₹ per US$", "india", "The FBIL reference rate: rupees for one US dollar, set each working day.",
            "RBI / FBIL", "https://www.fbil.org.in", fx)
    if c:
        out.append(c)
    return out


async def _etf_ids(conn) -> dict[str, str]:
    rows = await conn.fetch("SELECT symbol, security_id FROM dhan_instruments WHERE exch = 'NSE' AND symbol = ANY($1::text[])", list(ETFS))
    got = {r["symbol"]: r["security_id"] for r in rows}
    return {s: got.get(s, fallback) for s, (_l, _w, fallback) in ETFS.items()}


def live_cues(data: dict[str, dict[str, dict]], ids: dict[str, str]) -> list[dict]:
    """The ETFs and India VIX from one /marketfeed/quote answer: {segment: {security id: raw}}."""
    out = []
    eq = data.get("NSE_EQ") or {}
    for sym, (label, what, _f) in ETFS.items():
        q = to_quote(eq.get(ids[sym]) or eq.get(int(ids[sym])) or {}) if ids.get(sym) else {}
        if not q:
            continue
        out.append({"key": sym.lower(), "symbol": sym, "label": label, "unit": "₹", "group": "etf", "what": what + " Traded on NSE in rupees, so it moves with its market and the rupee, and can trade above or below the value of what it holds.",
                    "source": "NSE via Dhan", "sourceUrl": f"https://www.nseindia.com/get-quotes/equity?symbol={sym}",
                    "value": q["price"], "prev": q.get("previousClose"), "change": q.get("change"), "changePct": q.get("changePct"),
                    "dayLow": q.get("low"), "dayHigh": q.get("high"), "asOf": q.get("asOf"), "live": True})
    vix = to_quote((data.get("IDX_I") or {}).get(VIX_ID) or (data.get("IDX_I") or {}).get(int(VIX_ID)) or {})
    if vix:
        out.append({"key": "indiavix", "label": "India VIX", "unit": "index", "group": "india", "live": True,
                    "what": "NSE's measure of how much the Nifty 50 is expected to move over the next 30 days, worked out from Nifty option prices.",
                    "source": "NSE via Dhan", "sourceUrl": "https://www.nseindia.com/reports-indices-historical-vix",
                    "value": vix["price"], "prev": vix.get("previousClose"), "change": vix.get("change"), "changePct": vix.get("changePct"), "asOf": vix.get("asOf")})
    return out


async def _live(app, conn) -> tuple[list[dict], str | None]:
    redis = app.state.store.redis
    try:
        raw = await redis.get(LIVE_KEY)
        if raw:
            body = orjson.loads(raw)
            return body["items"], body.get("note")
    except Exception:
        pass
    from ..options import _ask
    ids = await _etf_ids(conn)
    note = None
    try:
        data = await _ask(app, "/marketfeed/quote", {"NSE_EQ": [int(v) for v in ids.values()], "IDX_I": [int(VIX_ID)]}) or {}
        items = live_cues(data, ids)
    except Exception as e:                  # Dhan not configured or not answering: the daily cues still show
        log.info("global cues: quotes unavailable (%s)", type(e).__name__)
        items, note = [], "Live ETF prices could not be read right now; they come back by themselves."
    try:
        await redis.set(LIVE_KEY, orjson.dumps({"items": items, "note": note}), ex=LIVE_TTL if items else 15)
    except Exception:
        pass
    return items, note


@router.get("/api/lab/global")
async def global_cues(request: Request, _ctx: Ctx = Depends(lab_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        daily = await daily_cues(conn)
        live, note = await _live(request.app, conn)
    world, missing = await _yahoo(request.app)
    # the FRED Brent and WTI stay (daily official prices); the rest of the world comes from Yahoo
    items = live + world + daily
    body = {"groups": [{"key": k, "name": n, "items": [i for i in items if i["group"] == k]} for k, n in GROUPS],
            "asOf": datetime.now(timezone.utc).astimezone(IST).isoformat(timespec="seconds"), "notes": [note] if note else []}
    if not daily:
        body["notes"].append("The daily global series load after the US close each day; none is stored yet.")
    if missing:
        body["notes"].append("Not answering right now: " + ", ".join(missing) + ". They come back by themselves.")
    body["groups"] = [g for g in body["groups"] if g["items"]]
    return Response(content=orjson.dumps(body), media_type="application/json", headers={"Cache-Control": "no-store"})
