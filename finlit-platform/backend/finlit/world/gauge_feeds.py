"""The inputs of FinLit's computed gauges (Global Desk Part 26, docs/WORLD.md): fetched by the world-gauges job, parsed here, and kept in the
world data store (world_quotes_daily, migration 183; classes "stock" and "count" from migration 191) under the register id of the source that
gave them, so every gauge figure can be traced to its source and worked out again (world/gauges.py).

Each feed is a register row (world/register_data.py), key-less and free, read at a modest pace through the adapters' client (world/adapters/http.py:
one request at a time per host, at least a second apart, FinLit's named User-Agent):
  * Yahoo Finance chart (yahoo-chart): the India funds INDA, EPI and SMIN and the Indian ADRs INFY, WIT, HDB, IBN and RDY (daily bars: each
    US session's open and close), and the rupee per US dollar (INR=X, 30-minute bars) to price them in rupees at the session's open and close;
  * the ECB Data Portal (ecb-policy-rates): the deposit facility rate; the Bank of England's database (boe-bank-rate): Bank Rate; the Bank of
    Japan's time-series API (boj-api): the uncollateralised overnight call rate, daily average;
  * IMF PortWatch (imf-portwatch): daily ship transits through the Strait of Hormuz, Bab el-Mandeb, the Suez Canal and the Malacca Strait;
  * Drewry (drewry-wci): the weekly World Container Index headline (US$ per 40ft container) from its public page;
  * the World Bank Pink Sheet (worldbank-pinksheet): the monthly average prices of the India import basket's goods (dated the 1st of the month).
A feed that does not answer gives its reason and nothing else; what the store already holds stays. Nothing is filled in or guessed.
"""
from __future__ import annotations

import asyncio
import csv
import io
import logging
import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from .. import jsonx
from .adapters.base import NoAnswer
from .adapters.http import Http
from .series import UA   # noqa: F401  (the world data jobs' one User-Agent, product/version first: FRED and others drop requests without it)

log = logging.getLogger("finlit.world.gauge_feeds")

NY = ZoneInfo("America/New_York")
SESSION_MIN = 390                                                   # a regular US session: 09:30 to 16:00 New York time

# ------------------------------------------------------------------------------------------------ Yahoo: the India funds and ADRs abroad
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
FX_SYMBOL = "INR=X"
# store symbol -> (Yahoo symbol, class, what it is)
ABROAD: Dict[str, Tuple[str, str, str]] = {
    "inda": ("INDA", "fund", "iShares MSCI India ETF"),
    "epi": ("EPI", "fund", "WisdomTree India Earnings Fund"),
    "smin": ("SMIN", "fund", "iShares MSCI India Small-Cap ETF"),
    "adr_infy": ("INFY", "stock", "Infosys ADR"),
    "adr_wit": ("WIT", "stock", "Wipro ADR"),
    "adr_hdb": ("HDB", "stock", "HDFC Bank ADR"),
    "adr_ibn": ("IBN", "stock", "ICICI Bank ADR"),
    "adr_rdy": ("RDY", "stock", "Dr. Reddy's ADR"),
}


@dataclass
class Bar:
    day: date            # the session's date in New York
    start: datetime      # the session's open (UTC)
    open: float
    close: float         # the session's close, or the latest price while it trades
    complete: bool       # False while the session is still trading
    at: datetime         # the time of `close`


def _num(v: Any) -> Optional[float]:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    x = float(v)
    return x if math.isfinite(x) and x > 0 else None


def parse_daily(body: Any, now: datetime) -> Dict[date, Bar]:
    """A Yahoo chart answer (interval 1d) as one bar a US session. The bar's time is the session's open; a session still trading at `now` is
    marked incomplete, its close being the latest price (regularMarketPrice at regularMarketTime). A bar without both prices is left out."""
    try:
        r = body["chart"]["result"][0]
        q = r["indicators"]["quote"][0]
        ts = r["timestamp"]
    except (KeyError, IndexError, TypeError):
        return {}
    meta = r.get("meta") or {}
    out: Dict[date, Bar] = {}
    for i, t in enumerate(ts or []):
        try:
            o, c = _num(q["open"][i]), _num(q["close"][i])
            start = datetime.fromtimestamp(int(t), timezone.utc)
        except (KeyError, IndexError, TypeError, ValueError, OverflowError):
            continue
        if o is None or c is None:
            continue
        end = start + timedelta(minutes=SESSION_MIN)
        complete = now >= end
        at = end
        if not complete:
            price, mt = _num(meta.get("regularMarketPrice")), meta.get("regularMarketTime")
            if price is not None and isinstance(mt, int) and mt >= t:
                c, at = price, datetime.fromtimestamp(mt, timezone.utc)
            else:
                at = min(now, end)
        out[start.astimezone(NY).date()] = Bar(start.astimezone(NY).date(), start, o, c, complete, at)
    return out


def parse_intraday(body: Any) -> List[Tuple[datetime, Optional[float], Optional[float]]]:
    """A Yahoo chart answer with intraday bars (INR=X, 30 minutes) as [(bar start UTC, open, close)], oldest first; empty bars kept as None."""
    try:
        r = body["chart"]["result"][0]
        q = r["indicators"]["quote"][0]
        ts = r["timestamp"]
    except (KeyError, IndexError, TypeError):
        return []
    out = []
    for i, t in enumerate(ts or []):
        try:
            out.append((datetime.fromtimestamp(int(t), timezone.utc), _num(q["open"][i]), _num(q["close"][i])))
        except (KeyError, IndexError, TypeError, ValueError, OverflowError):
            continue
    return sorted(out, key=lambda b: b[0])


def fx_at_open(bars: List[Tuple[datetime, Optional[float], Optional[float]]], t: datetime) -> Optional[Tuple[float, datetime]]:
    """The rupee rate at a session's open: the open of the 30-minute bar starting then, else the last close before it (within 3 hours)."""
    for s, o, _c in bars:
        if s == t and o is not None:
            return o, s
    before = [(c, s + timedelta(minutes=30)) for s, _o, c in bars if c is not None and s < t and t - s <= timedelta(hours=3)]
    return before[-1] if before else None


def fx_at_close(bars: List[Tuple[datetime, Optional[float], Optional[float]]], t: datetime) -> Optional[Tuple[float, datetime]]:
    """The rupee rate at a session's close (or its latest price): the close of the last 30-minute bar starting before `t`, within 3 hours."""
    before = [(c, min(t, s + timedelta(minutes=30))) for s, _o, c in bars if c is not None and s < t and t - s <= timedelta(hours=3)]
    return before[-1] if before else None


# ------------------------------------------------------------------------------------------------ central-bank rates abroad
ECB_DFR = "https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV"
BOE_IADB = "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp"
BOJ_API = "https://www.stat-search.boj.or.jp/api/v1/getDataCode"
_MON = {m: i + 1 for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"))}


def parse_ecb(text: str) -> Dict[date, float]:
    """The ECB Data Portal's csvdata answer: TIME_PERIOD and OBS_VALUE columns, one row a day."""
    out: Dict[date, float] = {}
    rows = csv.DictReader(io.StringIO(text))
    for r in rows:
        try:
            v = float(r.get("OBS_VALUE") or "")
            out[date.fromisoformat((r.get("TIME_PERIOD") or "").strip())] = v
        except ValueError:
            continue
    return out


def parse_boe(text: str) -> Dict[date, float]:
    """The Bank of England database's CSV (DATE,IUDBEDR; dates like "02 Nov 2026")."""
    out: Dict[date, float] = {}
    for row in csv.reader(io.StringIO(text)):
        if len(row) < 2:
            continue
        parts = row[0].strip().split(" ")
        if len(parts) != 3 or parts[1] not in _MON:
            continue
        try:
            out[date(int(parts[2]), _MON[parts[1]], int(parts[0]))] = float(row[1])
        except ValueError:
            continue
    return out


def parse_boj(body: Any) -> Dict[date, float]:
    """The Bank of Japan API's JSON (RESULTSET[0].VALUES: SURVEY_DATES as yyyymmdd and VALUES, null on a day with no trading)."""
    try:
        v = body["RESULTSET"][0]["VALUES"]
        days, vals = v["SURVEY_DATES"], v["VALUES"]
    except (KeyError, IndexError, TypeError):
        return {}
    out: Dict[date, float] = {}
    for d, x in zip(days or [], vals or []):
        if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x):
            s = str(d)
            try:
                out[date(int(s[:4]), int(s[4:6]), int(s[6:8]))] = float(x)
            except ValueError:
                continue
    return out


# ------------------------------------------------------------------------------------------------ shipping
PORTWATCH = "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Chokepoints_Data/FeatureServer/0/query"
# store symbol -> (PortWatch id, the lane's name)
LANES: Dict[str, Tuple[str, str]] = {
    "pw_hormuz": ("chokepoint6", "Strait of Hormuz"),
    "pw_bab_el_mandeb": ("chokepoint4", "Bab el-Mandeb Strait"),
    "pw_suez": ("chokepoint1", "Suez Canal"),
    "pw_malacca": ("chokepoint5", "Malacca Strait"),
}
DREWRY = "https://www.drewry.co.uk/supply-chain-advisors/supply-chain-expertise/world-container-index-assessed-by-drewry"
_WCI_VALUE = re.compile(r"World Container Index \(WCI\) [a-z ]{2,40}\d{0,3}%? ?[a-z ]{0,10}\$([0-9]{1,2},[0-9]{3}|[0-9]{3,5}) per 40ft")
_WCI_DATE = re.compile(r"World Container Index - ([0-9]{1,2}) ([A-Z][a-z]{2})")


def parse_portwatch(body: Any) -> Dict[str, Dict[date, float]]:
    """PortWatch's ArcGIS answer as {store symbol: {date: ships through the lane that day}}."""
    by_id = {v[0]: k for k, v in LANES.items()}
    out: Dict[str, Dict[date, float]] = {}
    for f in (body or {}).get("features") or [] if isinstance(body, dict) else []:
        a = (f or {}).get("attributes") or {}
        sym = by_id.get(a.get("portid"))
        n = a.get("n_total")
        if not sym or isinstance(n, bool) or not isinstance(n, (int, float)) or n < 0:
            continue
        try:
            out.setdefault(sym, {})[date.fromisoformat(str(a.get("date"))[:10])] = float(n)
        except ValueError:
            continue
    return out


def parse_wci(html: str, today: date) -> Optional[Tuple[date, float]]:
    """Drewry's page: the headline "World Container Index (WCI) rose 7% to $4,308 per 40ft container" and its date "World Container Index -
    03 Dec" (the year is the latest one that does not put the date after today). None when either is missing."""
    v, d = _WCI_VALUE.search(html), _WCI_DATE.search(html)
    if not v or not d or d.group(2) not in _MON:
        return None
    try:
        when = date(today.year, _MON[d.group(2)], int(d.group(1)))
    except ValueError:
        return None
    if when > today:
        when = date(today.year - 1, when.month, when.day)
    return when, float(v.group(1).replace(",", ""))


# ------------------------------------------------------------------------------------------------ the World Bank Pink Sheet
WB_PAGE = "https://www.worldbank.org/en/research/commodity-markets"
WB_FALLBACK = "https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx"
WB_LINK = re.compile(r"https://thedocs\.worldbank\.org/[^\"'\s<>]*CMO-Historical-Data-Monthly\.xlsx")
# store symbol -> (the workbook's column heading, text its unit row must contain)
PINK: Dict[str, Tuple[str, str]] = {
    "pk_brent": ("Crude oil, Brent", "bbl"), "pk_gold": ("Gold", "troy oz"), "pk_coal_au": ("Coal, Australian", "mt"),
    "pk_palm_oil": ("Palm oil", "mt"), "pk_soybean_oil": ("Soybean oil", "mt"), "pk_sunflower_oil": ("Sunflower oil", "mt"),
    "pk_urea": ("Urea", "mt"), "pk_dap": ("DAP", "mt"), "pk_potash": ("Potassium chloride **", "mt"),
}
_YM = re.compile(r"^(\d{4})M(\d{2})$")


def parse_pink(content: bytes) -> Tuple[Dict[str, Dict[date, float]], str, List[str]]:
    """({store symbol: {first day of the month: monthly average}}, the workbook's "Updated on ..." line, the columns not found as expected). A
    column whose heading or unit is not the expected one is left out and named (its price is never taken from a column that might be something
    else); blank and placeholder cells are skipped."""
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        rows = list(wb["Monthly Prices"].iter_rows(values_only=True))
    finally:
        wb.close()
    head = next((i for i, r in enumerate(rows[:15]) if r and any(isinstance(x, str) and x.strip() == "Crude oil, Brent" for x in r)), None)
    if head is None:
        return {}, "", list(PINK)
    updated = next((str(r[0]).strip() for r in rows[:head] if r and isinstance(r[0], str) and r[0].strip().lower().startswith("updated on")), "")
    cols: Dict[str, int] = {}
    bad: List[str] = []
    for key, (name, unit) in PINK.items():
        idx = next((j for j, x in enumerate(rows[head]) if isinstance(x, str) and x.strip() == name.strip()), None)
        if idx is None or head + 1 >= len(rows) or unit not in str(rows[head + 1][idx] or "").lower():
            bad.append(key)
        else:
            cols[key] = idx
    out: Dict[str, Dict[date, float]] = {k: {} for k in cols}
    for r in rows[head + 2:]:
        m = _YM.match(str((r or [None])[0] or "").strip())
        if not m or not 1 <= int(m.group(2)) <= 12 or int(m.group(1)) < 2015:
            continue
        d = date(int(m.group(1)), int(m.group(2)), 1)
        for key, j in cols.items():
            v = r[j] if j < len(r) else None
            if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
                out[key][d] = round(float(v), 4)
    return out, updated, bad


# ------------------------------------------------------------------------------------------------ fetching
@dataclass
class Got:
    """What one feed gave: store rows {symbol: {date: value}} with their register id and class, extra readings (the US sessions), or why not."""
    source: str
    rows: Dict[str, Dict[date, float]] = field(default_factory=dict)
    cls: Dict[str, str] = field(default_factory=dict)
    extra: Dict[str, Any] = field(default_factory=dict)
    why: Optional[str] = None


async def _json(http: Http, url: str, params: Dict[str, str]) -> Any:
    a = await http.get(url, params=params, conditional=False)
    try:
        return jsonx.loads(a.text)
    except jsonx.JSONDecodeError:
        raise NoAnswer("answered something that is not JSON") from None


async def yahoo(http: Http, now: datetime, days: int = 31) -> Got:
    """The India funds and ADRs (daily bars, about a month) and the rupee (30-minute bars, the same month)."""
    g = Got("yahoo-chart")
    rng = "1mo" if days <= 31 else "3mo"
    bars: Dict[str, Dict[date, Bar]] = {}
    missing: List[str] = []
    for sym, (ysym, cls, _name) in ABROAD.items():
        try:
            got = parse_daily(await _json(http, YAHOO.format(symbol=ysym), {"range": rng, "interval": "1d"}), now)
        except NoAnswer as e:
            got, reason = {}, str(e)
        else:
            reason = "returned no prices"
        if not got:
            missing.append(f"{ysym} {reason}")
            continue
        bars[sym] = got
        g.cls[sym] = cls
        g.rows[sym] = {d: b.close for d, b in got.items() if b.complete}
    try:
        fx = parse_intraday(await _json(http, YAHOO.format(symbol=FX_SYMBOL), {"range": rng, "interval": "30m"}))
    except NoAnswer as e:
        fx = []
        missing.append(f"the rupee rate {e}")
    g.extra = {"bars": bars, "fx": fx}
    if missing:
        g.why = "Yahoo Finance: " + "; ".join(missing)
    return g


async def rates_abroad(http: Http, today: date, days: int = 430, skip: Optional[set] = None) -> List[Got]:
    """The ECB's deposit facility rate, the Bank of England's Bank Rate and the Bank of Japan's overnight call rate, about 14 months back."""
    since = today - timedelta(days=days)
    out: List[Got] = []
    jobs = (
        ("ecb-policy-rates", "ecb_dfr", lambda: http.get(ECB_DFR, params={"format": "csvdata", "startPeriod": since.isoformat()}, conditional=False), "text", parse_ecb),
        ("boe-bank-rate", "boe_bank_rate", lambda: http.get(BOE_IADB, params={"csv.x": "yes", "Datefrom": since.strftime("%d/%b/%Y"), "Dateto": "now",
                                                                           "SeriesCodes": "IUDBEDR", "CSVF": "TN", "UsingCodes": "Y"}, conditional=False), "text", parse_boe),
        ("boj-api", "boj_call", lambda: _json(http, BOJ_API, {"format": "json", "lang": "en", "db": "FM01", "code": "STRDCLUCON",
                                                             "startDate": since.strftime("%Y%m")}), "json", parse_boj),
    )
    for sid, sym, ask, kind, parse in jobs:
        g = Got(sid)
        if sid in (skip or set()):
            g.why = "FinLit has paused this source in the Console."
            out.append(g)
            continue
        try:
            ans = await ask()
            pts = parse(ans.text if kind == "text" else ans)
        except NoAnswer as e:
            g.why = str(e)
        else:
            if pts:
                g.rows, g.cls = {sym: pts}, {sym: "rate"}
            else:
                g.why = "answered with no rates"
        out.append(g)
    return out


async def portwatch(http: Http, since: date) -> Got:
    g = Got("imf-portwatch")
    ids = ",".join(f"'{v[0]}'" for v in LANES.values())
    params = {"where": f"portid IN ({ids}) AND date >= DATE '{since.isoformat()}'", "outFields": "date,portid,n_total",
              "orderByFields": "ObjectId", "resultRecordCount": "8000", "f": "json"}
    try:
        got = parse_portwatch(await _json(http, PORTWATCH, params))
    except NoAnswer as e:
        g.why = str(e)
        return g
    if not got:
        g.why = "answered with no transits"
    g.rows, g.cls = got, {k: "count" for k in got}
    return g


async def drewry(http: Http, today: date) -> Got:
    g = Got("drewry-wci")
    try:
        found = parse_wci((await http.get(DREWRY, conditional=False)).text, today)
    except NoAnswer as e:
        g.why = str(e)
        return g
    if not found:
        g.why = "the page did not carry the index headline in the form FinLit reads"
        return g
    g.rows, g.cls = {"wci": {found[0]: found[1]}}, {"wci": "index"}
    return g


async def pink_sheet(http: Http) -> Got:
    """The workbook linked from the World Bank's page (the last known address when the page does not link one)."""
    g = Got("worldbank-pinksheet")
    link = WB_FALLBACK
    try:
        page = await http.get(WB_PAGE, conditional=False)
        m = WB_LINK.search(page.text)
        link = m.group(0) if m else WB_FALLBACK
    except NoAnswer:
        pass
    try:
        r = await http.client.get(link)
    except Exception as e:       # a transport error: the reason is kept, the stored months stay
        g.why = f"the workbook could not be downloaded ({type(e).__name__})"
        return g
    if r.status_code != 200:
        g.why = f"the workbook answered HTTP {r.status_code}"
        return g
    try:
        rows, updated, bad = await asyncio.to_thread(parse_pink, r.content)
    except Exception as e:       # a workbook that is not a workbook: said, never guessed
        g.why = f"the workbook could not be read ({type(e).__name__})"
        return g
    g.rows, g.cls = {k: v for k, v in rows.items() if v}, {k: "commodity" for k in rows}
    g.extra = {"updated": updated}
    if bad:
        g.why = "the workbook's columns were not as expected for " + ", ".join(PINK[k][0].rstrip(" *") for k in bad)
    return g
