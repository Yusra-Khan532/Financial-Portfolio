"""The readers of the world markets screen (Global Desk Part 7, docs/WORLD.md, task #588): parsed here, fetched by the world-screen job
(world/screen.py) through the adapters' paced client (world/adapters/http.py: one request at a time per host, at least a second apart, FinLit's
own product/version User-Agent, adapters/http.UA; NSE IX gets series.UA_PLAIN), and kept in the world data store under the register id of the source that gave them.

  * Yahoo Finance's chart data (yahoo-chart), many symbols an answer (its spark list, 20 symbols at most a call): world indices, US index futures,
    US and India funds, the Indian ADRs, currencies, commodity futures, bitcoin and ether, the US VIX. Each symbol gives its latest price with its
    time and trading period, and its daily closes for about three months; a day is stored only once its session is over.
  * NSE IX (nseix-live, nseix-bhavcopy): GIFT Nifty, the Nifty 50 futures traded in GIFT City, from NSE IX's own market watch (the nearest
    contract's last price, change and last trade time) and its open or closed line; after the close, the day's settlement from its futures
    bhavcopy. Ported by hand from the Trading Lab branch lab-global-nonus (`gift_cue`, `parse_nseix`, lab/global_cues.py of 27 Nov 2026). Its
    second source there, NSE's own market status, is not ported: nseindia.com refuses FinLit's server addresses (docs/JOBS.md 4c).
  * Cboe (cboe-vix-csv): the VIX's daily history CSV, the official close.
  * CCIL (ccil-yields): the tenor-wise indicative yields page; India's 10-year government bond is the central government security of the 9 to 10
    year bucket.
  * Coinbase Exchange (coinbase-ticker): bitcoin's and ether's last trade and the price 24 hours before (its public 24-hour stats).
  * The World Bank's open data (worldbank-wdi): India beside sixteen other emerging economies (growth, inflation, current account, trade, GDP per
    person, reserves), ported by hand from the Trading Lab branch lab-global-em (`latest_two`, lab/em.py of 27 Nov 2026).
A source that does not answer gives its reason and nothing else; what the store holds stays. Nothing is filled in or guessed.
"""
from __future__ import annotations

import csv
import io
import logging
import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from typing import Any, Dict, Iterable, List, Optional, Tuple
from zoneinfo import ZoneInfo

import orjson

from .adapters.base import NoAnswer
from .adapters.http import Http
from .series import UA, UA_PLAIN   # noqa: F401  (FinLit's one product/version User-Agent; UA_PLAIN for NSE IX, whose firewall drops an address)

log = logging.getLogger("finlit.world.screen_feeds")

IST = ZoneInfo("Asia/Kolkata")
OPEN_STALE_MIN = 60          # inside its trading hours, a price older than this means the market is not trading (a holiday)


def _num(v: Any) -> Optional[float]:
    if isinstance(v, bool):
        return None
    try:
        x = float(str(v).replace(",", "")) if isinstance(v, str) else float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


@dataclass
class Quote:
    """One symbol's latest price and its recent daily closes, as one source gave them."""
    price: float
    at: datetime                         # the time of the price, as the source stamps it (UTC)
    prev: Optional[float] = None         # the close it is compared with: the session before the price's session
    prev_date: Optional[date] = None
    state: str = "unknown"               # open, closed or unknown, at the time of the read
    closes: Dict[date, float] = field(default_factory=dict)   # completed sessions only
    extra: Dict[str, Any] = field(default_factory=dict)


# ------------------------------------------------------------------------------------------------ Yahoo Finance (spark: many symbols a call)
YAHOO_SPARK = "https://query1.finance.yahoo.com/v7/finance/spark"
YAHOO_SPARK_2 = "https://query2.finance.yahoo.com/v7/finance/spark"   # Yahoo's second host, asked for a part the first answers 429 to
SPARK_MAX = 20


def _zone(name: Any) -> ZoneInfo:
    try:
        return ZoneInfo(str(name))
    except Exception:   # an unknown zone name: UTC, so a day is never moved by more than the zone's offset
        return ZoneInfo("UTC")


def parse_spark_one(r: Dict[str, Any], now: datetime) -> Optional[Quote]:
    """One symbol of a spark answer (range 3mo, interval 1d): the latest price at its time, the close of the session before, whether the market is
    trading now (inside its regular hours and a price under an hour old), and the closes of the sessions that are over. None without a price."""
    try:
        x = r["response"][0]
        m = x["meta"]
    except (KeyError, IndexError, TypeError):
        return None
    price, t = _num(m.get("regularMarketPrice")), m.get("regularMarketTime")
    if price is None or price <= 0 or not isinstance(t, (int, float)):
        return None
    zone = _zone(m.get("exchangeTimezoneName") or "UTC")
    at = datetime.fromtimestamp(int(t), timezone.utc)
    reg = ((m.get("currentTradingPeriod") or {}).get("regular") or {})
    start = datetime.fromtimestamp(int(reg["start"]), timezone.utc) if isinstance(reg.get("start"), (int, float)) else None
    end = datetime.fromtimestamp(int(reg["end"]), timezone.utc) if isinstance(reg.get("end"), (int, float)) else None
    inside = start is not None and end is not None and start <= now < end
    state = "open" if inside and now - at <= timedelta(minutes=OPEN_STALE_MIN) else ("closed" if start is not None else "unknown")
    q = (((x.get("indicators") or {}).get("quote") or [{}])[0].get("close")) or []
    bars: List[Tuple[date, float]] = []
    for ts, c in zip(x.get("timestamp") or [], q):
        v = _num(c)
        if v is None or v <= 0 or not isinstance(ts, (int, float)):
            continue
        bars.append((datetime.fromtimestamp(int(ts), timezone.utc).astimezone(zone).date(), round(v, 6)))
    day = at.astimezone(zone).date()
    period_day = start.astimezone(zone).date() if start else None

    def over(d: date) -> bool:
        """A session is over once a later one has a price, or the trading period now running is a later day's, or its own period has ended."""
        return d < day or (period_day is not None and (d < period_day or (d == period_day and end is not None and now >= end)))
    closes = {d: v for d, v in bars if over(d)}
    if over(day):
        closes[day] = round(price, 6)           # the price of a finished session is its close
    before = [(d, v) for d, v in bars if d < day]
    prev, prev_d = (before[-1][1], before[-1][0]) if before else (None, None)
    return Quote(round(price, 6), at, prev, prev_d, state, closes,
                 {"tz": str(zone.key), "currency": m.get("currency"), "type": m.get("instrumentType"), "name": m.get("shortName")})


def parse_spark(body: Any, now: datetime) -> Dict[str, Quote]:
    """A spark answer as {Yahoo symbol: Quote}; a symbol without a price is left out."""
    out: Dict[str, Quote] = {}
    try:
        results = body["spark"]["result"] or []
    except (KeyError, TypeError):
        return out
    for r in results:
        sym = (r or {}).get("symbol")
        q = parse_spark_one(r, now) if sym else None
        if q:
            out[sym] = q
    return out


async def yahoo(http: Http, symbols: Iterable[str], now: datetime) -> Tuple[Dict[str, Quote], Optional[str]]:
    """Every symbol, SPARK_MAX to a call; ({symbol: Quote}, why some did not come or None)."""
    syms = list(dict.fromkeys(symbols))
    got: Dict[str, Quote] = {}
    whys: List[str] = []
    for i in range(0, len(syms), SPARK_MAX):
        part = syms[i:i + SPARK_MAX]
        params = {"symbols": ",".join(part), "range": "3mo", "interval": "1d"}
        try:
            try:
                a = await http.get(YAHOO_SPARK, params=params, conditional=False)
            except NoAnswer as e:
                if e.status != 429:
                    raise
                a = await http.get(YAHOO_SPARK_2, params=params, conditional=False)
            got.update(parse_spark(orjson.loads(a.text), now))
        except NoAnswer as e:
            whys.append(f"{len(part)} symbols: {e}")
        except orjson.JSONDecodeError:
            whys.append(f"{len(part)} symbols: answered something that is not JSON")
    missing = [s for s in syms if s not in got]
    if missing and not whys:
        whys.append("no price for " + ", ".join(missing[:8]) + (f" and {len(missing) - 8} more" if len(missing) > 8 else ""))
    return got, ("Yahoo Finance: " + "; ".join(whys)) if whys else None


# ------------------------------------------------------------------------------------------------ GIFT Nifty (NSE IX)
NSEIX_WATCH = "https://www.nseix.com/api/streamer-market-watch/"
NSEIX_STATUS = "https://www.nseix.com/api/derivatives-market-status"
NSEIX_REPORTS = "https://www.nseix.com/api/daily-reports"
NSEIX_HOSTS = ("www.nseix.com",)
GIFT_SESSIONS = "06:30 to 15:40 and 16:35 to 02:45 IST"
_MON3 = {m: i + 1 for i, m in enumerate(("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"))}


def _ist(stamp: Optional[str]) -> Optional[datetime]:
    """"07-Dec-2026 11:40:44" (NSE IX writes IST) as a UTC datetime."""
    for fmt in ("%d-%b-%Y %H:%M:%S", "%d-%b-%Y %H:%M"):
        try:
            return datetime.strptime((stamp or "").strip(), fmt).replace(tzinfo=IST).astimezone(timezone.utc)
        except ValueError:
            continue
    return None


def _dmy(s: str) -> Optional[date]:
    """"29-Dec-2026" or "29-DEC-2026" as a date."""
    parts = (s or "").strip().split("-")
    if len(parts) != 3 or parts[1].upper() not in _MON3 or not parts[0].isdigit() or not parts[2].isdigit():
        return None
    try:
        return date(int(parts[2]), _MON3[parts[1].upper()], int(parts[0]))
    except ValueError:
        return None


def gift_cue(near: Dict[str, Any], expiry: date) -> Optional[Quote]:
    """One GIFT Nifty contract of NSE IX's market watch ({LASTPRICE, CHANGE, PERCHANGE, CLOSE, HIGH, LOW, LTT ...}) as a quote against its previous
    close; None without a price or a trade time. Ported from lab-global-nonus (lab/global_cues.py `gift_cue`)."""
    price = _num(near.get("LASTPRICE"))
    at = _ist(near.get("LTT"))
    if price is None or price <= 0 or at is None:
        return None
    prev = _num(near.get("CLOSE"))
    ch = _num(near.get("CHANGE"))
    if prev is None and ch is not None:
        prev = round(price - ch, 2)
    return Quote(price, at, prev, None, "unknown", {}, {
        "tz": "Asia/Kolkata", "contract": f"NIFTY {expiry.day:02d}-{expiry:%b}-{expiry.year} futures", "expiry": expiry.isoformat(),
        "change": ch, "changePct": _num(near.get("PERCHANGE")), "high": _num(near.get("HIGH")), "low": _num(near.get("LOW")),
        "open": _num(near.get("OPEN")), "volume": _num(near.get("VOLUME"))})


def parse_nseix(body: Any, now: datetime) -> Optional[Quote]:
    """NSE IX's market watch: the Nifty index futures; the nearest expiry not yet past is the one shown (Lab's `parse_nseix`)."""
    rows: List[Tuple[date, Dict[str, Any]]] = []
    for tok in (body or {}).get("MBP_data_Market_Watch") or [] if isinstance(body, dict) else []:
        for x in (tok or {}).get("token_data") or []:
            if (x.get("SYMBOL") or "").upper() == "NIFTY" and (x.get("INSTRUMENTTYPE") or "").upper() == "FUTIDX":
                d = _dmy(x.get("EXPIRYDATE") or "")
                if d:
                    rows.append((d, x))
    today = now.astimezone(IST).date()
    rows = [r for r in rows if r[0] >= today]
    if not rows:
        return None
    exp, near = min(rows, key=lambda r: r[0])
    return gift_cue(near, exp)


def parse_nseix_status(body: Any) -> Tuple[str, str]:
    """NSE IX's market status line ("Session 1 Normal Market Open - As on Dec 07, 2026 11:40") as (open | closed | unknown, the line)."""
    line = str((body or {}).get("marketstatus") or "").strip() if isinstance(body, dict) else ""
    low = line.lower()
    if " open" in f" {low}" and "closed" not in low:
        return "open", line
    if "close" in low:
        return "closed", line
    return "unknown", line


def bhavcopy_links(body: Any) -> List[Tuple[date, str]]:
    """The futures bhavcopy files listed by NSE IX's daily reports ("G_T_Bhavcopy_FO_041226.CSV"), newest first, as (trading day, address)."""
    out: Dict[date, str] = {}

    def walk(v: Any) -> None:
        if isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, str) and v.startswith("https://www.nseix.com/api/content/daily_report/G_T_Bhavcopy_FO_") and v.upper().endswith(".CSV"):
            stem = v.rsplit("_", 1)[-1][:6]
            if stem.isdigit():
                try:
                    out[date(2000 + int(stem[4:6]), int(stem[2:4]), int(stem[0:2]))] = v
                except ValueError:
                    pass
    walk(body)
    return sorted(out.items(), reverse=True)


def parse_bhavcopy(text: str, day: date) -> Optional[Quote]:
    """The day's GIFT Nifty settlement from NSE IX's futures bhavcopy: the nearest Nifty contract not expired on that day (CONTRACT_D
    "FUTIDXNIFTY29-DEC-2026"), its settlement price and the previous settlement. None when the file has no such row."""
    best: Optional[Tuple[date, float, Optional[float]]] = None
    for row in csv.DictReader(io.StringIO(text or "")):
        c = (row.get("CONTRACT_D") or "").strip().upper()
        if not c.startswith("FUTIDXNIFTY"):
            continue
        rest = c[len("FUTIDXNIFTY"):]
        if not rest[:1].isdigit():                 # FUTIDXNIFTYIT, FUTIDXNIFTYFPI, FUTIDXNIFTYNXT50 are other indices
            continue
        exp = _dmy(rest)
        settle = _num(row.get("SETTLEMENT"))
        if exp is None or exp < day or settle is None or settle <= 0:
            continue
        if best is None or exp < best[0]:
            best = (exp, settle, _num(row.get("PREVIOUS_S")))
    if best is None:
        return None
    exp, settle, prev = best
    at = datetime(day.year, day.month, day.day, 23, 59, tzinfo=IST).astimezone(timezone.utc)
    return Quote(settle, at, prev, None, "closed", {day: settle},
                 {"tz": "Asia/Kolkata", "contract": f"NIFTY {exp.day:02d}-{exp:%b}-{exp.year} futures", "expiry": exp.isoformat()})


# ------------------------------------------------------------------------------------------------ Cboe VIX, CCIL, Coinbase, World Bank
CBOE_VIX = "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"
CCIL_YIELDS = "https://www.ccilindia.com/web/ccil/tenorwise-indicative-yields"
COINBASE_STATS = "https://api.exchange.coinbase.com/products/{pair}/stats"
WORLD_BANK = "https://api.worldbank.org/v2/country/{codes}/indicator/{ind}"


def parse_cboe(text: str) -> Dict[date, float]:
    """Cboe's VIX history (DATE,OPEN,HIGH,LOW,CLOSE; dates as MM/DD/YYYY): the daily closes."""
    out: Dict[date, float] = {}
    for row in csv.DictReader(io.StringIO(text or "")):
        parts = (row.get("DATE") or "").strip().split("/")
        v = _num(row.get("CLOSE"))
        if len(parts) != 3 or v is None or v <= 0:
            continue
        try:
            out[date(int(parts[2]), int(parts[0]), int(parts[1]))] = round(v, 4)
        except ValueError:
            continue
    return out


class _Cells(HTMLParser):
    """The rows of the first table with id dtTable, each a list of its cell texts."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: List[List[str]] = []
        self._in, self._row, self._cell, self._done = False, None, None, False

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag == "table" and not self._done and dict(attrs).get("id") == "dtTable":
            self._in = True
        elif self._in and tag == "tr":
            self._row = []
        elif self._in and tag in ("td", "th") and self._row is not None:
            self._cell = ""

    def handle_endtag(self, tag: str) -> None:
        if not self._in:
            return
        if tag in ("td", "th") and self._row is not None and self._cell is not None:
            self._row.append(" ".join(self._cell.split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None
        elif tag == "table":
            self._in, self._done = False, True

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell += data


def parse_ccil(html: str) -> Optional[Tuple[date, float, str]]:
    """CCIL's tenor-wise indicative yields: India's 10-year government bond as (date, yield %, security), the central government security
    ("6.94% GS 2036") of the 9Y-10Y bucket; None when the table has no such row. State bonds (SGS) and Treasury bills are other rows."""
    p = _Cells()
    p.feed(html or "")
    for r in p.rows:
        if len(r) < 4 or r[1].upper().replace(" ", "") != "9Y-10Y":
            continue
        sec = r[2]
        words = sec.upper().split()
        if "GS" not in words or "SGS" in words:
            continue
        v = _num(r[3])
        try:
            d = date.fromisoformat(r[0][:10])
        except ValueError:
            continue
        if v is not None and 0 < v < 30:
            return d, round(v, 4), sec
    return None


def parse_coinbase(body: Any) -> Optional[Tuple[float, float]]:
    """Coinbase's 24-hour stats ({open, high, low, last, volume}) as (last trade, price 24 hours before)."""
    if not isinstance(body, dict):
        return None
    last, opened = _num(body.get("last")), _num(body.get("open"))
    if last is None or last <= 0 or opened is None or opened <= 0:
        return None
    return last, opened


def latest_two(rows: Any) -> Dict[str, List[List[float]]]:
    """World Bank rows of one indicator -> {iso3: [[year, value], [year before, value]]}, the latest year with a value first (lab-global-em)."""
    by: Dict[str, List[Tuple[int, float]]] = {}
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        iso, v = r.get("countryiso3code"), _num(r.get("value"))
        if iso and v is not None:
            try:
                by.setdefault(iso, []).append((int(r["date"]), v))
            except (KeyError, ValueError, TypeError):
                continue
    return {iso: [[y, round(v, 4)] for y, v in sorted(vals, reverse=True)[:2]] for iso, vals in by.items()}


# ------------------------------------------------------------------------------------------------ fetching
async def gift(http: Http, now: datetime) -> Tuple[Optional[Quote], Optional[str]]:
    """GIFT Nifty's nearest contract and NSE IX's open or closed line (two small answers)."""
    hdr = {"User-Agent": UA_PLAIN, "Accept": "application/json"}
    try:
        q = parse_nseix(orjson.loads((await http.get(NSEIX_WATCH, conditional=False, headers=hdr)).text), now)
    except NoAnswer as e:
        return None, f"NSE IX market watch: {e}"
    except orjson.JSONDecodeError:
        return None, "NSE IX market watch: answered something that is not JSON"
    if q is None:
        return None, "NSE IX market watch: no Nifty futures contract in the answer"
    try:
        state, line = parse_nseix_status(orjson.loads((await http.get(NSEIX_STATUS, conditional=False, headers=hdr)).text))
    except (NoAnswer, orjson.JSONDecodeError):
        state, line = "unknown", ""
    q.state, q.extra["status"] = state, line
    return q, None


async def gift_settlement(http: Http, have: Iterable[date]) -> Tuple[List[Tuple[date, Quote]], Optional[str]]:
    """The settlements of the bhavcopy days listed by NSE IX that the store does not hold yet (at most two files a run)."""
    hdr = {"User-Agent": UA_PLAIN}
    try:
        links = bhavcopy_links(orjson.loads((await http.get(NSEIX_REPORTS, conditional=False, headers={**hdr, "Accept": "application/json"})).text))
    except NoAnswer as e:
        return [], f"NSE IX daily reports: {e}"
    except orjson.JSONDecodeError:
        return [], "NSE IX daily reports: answered something that is not JSON"
    held = set(have)
    out: List[Tuple[date, Quote]] = []
    for d, url in [x for x in links if x[0] not in held][:2]:
        try:
            q = parse_bhavcopy((await http.get(url, conditional=False, headers=hdr)).text, d)
        except NoAnswer as e:
            return out, f"NSE IX bhavcopy of {d.isoformat()}: {e}"
        if q:
            out.append((d, q))
    return out, None


async def cboe_vix(http: Http) -> Tuple[Dict[date, float], Optional[str]]:
    try:
        pts = parse_cboe((await http.get(CBOE_VIX, conditional=False)).text)
    except NoAnswer as e:
        return {}, f"Cboe: {e}"
    return pts, None if pts else "Cboe: the VIX history had no closes"


async def ccil_10y(http: Http, relay: bool = True) -> Tuple[Optional[Tuple[date, float, str]], Optional[str]]:
    try:
        got = parse_ccil((await http.get(CCIL_YIELDS, relay=relay, conditional=False)).text)
    except NoAnswer as e:
        return None, f"CCIL: {e}"
    return got, None if got else "CCIL: the page did not list the 10-year government bond in the form FinLit reads"


async def coinbase(http: Http, pairs: Iterable[str], now: datetime) -> Tuple[Dict[str, Quote], Optional[str]]:
    out: Dict[str, Quote] = {}
    whys: List[str] = []
    for pair in pairs:
        try:
            got = parse_coinbase(orjson.loads((await http.get(COINBASE_STATS.format(pair=pair), conditional=False)).text))
        except NoAnswer as e:
            whys.append(f"{pair} {e}")
            continue
        except orjson.JSONDecodeError:
            whys.append(f"{pair} answered something that is not JSON")
            continue
        if not got:
            whys.append(f"{pair} gave no price")
            continue
        out[pair] = Quote(round(got[0], 6), now, round(got[1], 6), None, "open", {}, {"window": "24 hours"})
    return out, ("Coinbase: " + "; ".join(whys)) if whys else None


async def world_bank(http: Http, codes: Iterable[str], indicators: Dict[str, str]) -> Tuple[Dict[str, Dict[str, Any]], List[str]]:
    """One call per figure for every country (the last six years): ({iso3: {figure: [[year, value], [year before, value]]}}, figures that failed)."""
    out: Dict[str, Dict[str, Any]] = {}
    failed: List[str] = []
    joined = ";".join(codes)
    silent = False
    for key, ind in indicators.items():
        if silent:                       # the API did not answer at all: the rest is asked next time, not waited for now
            failed.append(key)
            continue
        try:
            body = orjson.loads((await http.get(WORLD_BANK.format(codes=joined, ind=ind), params={"format": "json", "mrv": "6", "per_page": "500"},
                                                conditional=False)).text)
            rows = body[1] if isinstance(body, list) and len(body) > 1 else None
        except NoAnswer as e:
            rows, silent = None, e.status is None
        except orjson.JSONDecodeError:
            rows = None
        if not rows:
            failed.append(key)
            continue
        for iso, pair in latest_two(rows).items():
            out.setdefault(iso, {})[key] = pair
    return out, failed
