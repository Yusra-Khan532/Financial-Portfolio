"""Trading Lab > Global cues (docs/GLOBAL-MARKETS.md, step 1; founder, 26 Nov 2026: "the global market actually affects the Indian market").

One screen of what moved outside India that Indian markets react to, from sources whose terms let FinLit show the numbers:

  * International ETFs on NSE (Dhan quotes, the same feed as every price on the site): Nasdaq 100, NYSE FANG+, S&P 500 Top 50, Nasdaq Quality 50,
    Hang Seng, Hang Seng Tech. Shown as the ETF's own price in rupees, never as the index (index levels are licensed by their owners).
  * India VIX (Dhan).
  * The daily series (US 10-year and 2-year yields, the effective Fed funds rate, the broad dollar index, EUR, JPY and CNY against the dollar,
    WTI and Brent crude), each from its official publisher's own free file, FRED only as the fallback: the fetchers and parsers live in
    world/series.py since Global Desk Part 1 (7 Dec 2026), shared with the public pages' world data store (world/markets.py), and are imported
    here under the names they always had. Each tile names the source of its latest download (macro_meta "glob.sources"); the stored series
    keys (macro_points "glob.<FRED id>") stay the FRED ids of the same series, so the history and the page carry on whichever publisher
    answered (FRED's DGS10 and DGS2 are themselves copies of H.15's Treasury constant maturities, which are the Treasury's par yields).
  * USD/INR: the FBIL reference rate the macro job already stores.

  * From Yahoo Finance's public chart endpoint (founder, 26 Nov 2026: the Lab is internal and invite-only, so all data is used; see
    docs/GLOBAL-MARKETS.md): world indices (US, Europe, Asia, emerging), US index futures, the US VIX, gold, silver and copper. Read when the
    page asks, about 20 small calls together, kept for five minutes for everyone.

Facts only: "US 10-year yield up 0.08 points", never what it means for a share. The daily series are loaded by the `global-cues` job
(command refresh-global-cues) after the US close and again in the evening; the ETF quotes are read when the page asks, one shared Dhan call
kept for a minute.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone

import httpx
from .. import jsonx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from ..auth.service import Ctx
from ..dhan import IST, to_quote
from .access import lab_ctx
# The official series and their fetchers (moved to world/series.py, Part 1); every name is kept here so the Lab, its job and its tests read as before.
from ..world.series import (BACKUP, DEADLINE_MIN, EIA, EIA_HIST, FRB_DDP, FRB_PACKAGES, FRB_PAGES, FRB_RETRY_S, FRB_TRIES, FRED, FRED_CSV,  # noqa: F401
                            FRED_PAGE, H10, H15, NYFED_EFFR, NYFED_NOTICE, NYFED_PAGE, OWN, PUBLISHER, REQUEST_S, SERIES, SOURCES_META, TSY_CSV,
                            TSY_PAGE, UA, BadAnswer, Deadline, Unanswered, _source_of, collect, frb_url, parse_csv, parse_eia, parse_frb, parse_nyfed,
                            parse_treasury, refresh)

log = logging.getLogger("finlit.lab.global")
router = APIRouter()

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
            body = jsonx.loads(raw)
            return body["items"], body["missing"]
    except Exception:
        pass
    async with httpx.AsyncClient(timeout=15, follow_redirects=True, headers={"User-Agent": "FinLit (finlitventures.com) market data"}) as c:
        items, missing = await yahoo_cues(c)
    try:
        await redis.set(YAHOO_KEY, jsonx.dumps({"items": items, "missing": missing}), ex=YAHOO_TTL if items else 60)
    except Exception:
        pass
    return items, missing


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
            body = jsonx.loads(raw)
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
        await redis.set(LIVE_KEY, jsonx.dumps({"items": items, "note": note}), ex=LIVE_TTL if items else 15)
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
    return Response(content=jsonx.dumps(body), media_type="application/json", headers={"Cache-Control": "no-store"})
